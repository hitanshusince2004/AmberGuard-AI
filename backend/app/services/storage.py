"""Document storage, SQLite metadata persistence, and extraction orchestration."""

from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
from typing import Optional
import uuid

from app.core.config import Settings
from app.core.database import get_db_connection
from app.core.security import (
    SAFE_ID_PATTERN,
    detect_prompt_injection_patterns,
    resolve_within_directory,
    sanitize_filename,
    strip_prompt_injection_directives,
    validate_file_bytes,
    validate_file_extension,
    validate_safe_identifier,
)
from app.schemas.bid_intelligence import BidIntelligenceReport
from app.schemas.common import DocumentType, EvidenceCitation
from app.schemas.decision import (
    AuditLogEntry,
    HumanReviewDecisionRecord,
    ProcurementDecisionReport,
    WorkflowExecutionReport,
)
from app.schemas.extraction import ExtractedDocument
from app.schemas.project import (
    DocumentRecord,
    DocumentUploadResponse,
    ExtractionPreview,
    ProjectCreate,
    ProjectRecord,
)
from app.schemas.schedule_risk import ScheduleRiskReport
from app.schemas.technical_compliance import TechnicalComplianceReport
from app.services.pdf_extractor import (
    extract_pdf_document,
    extract_tabular_or_json_document,
    extract_xlsx_document,
)


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def ensure_project(
    settings: Settings, project: ProjectCreate
) -> ProjectRecord:
    """Get or create a procurement project safely in SQLite."""
    safe_project_id = validate_safe_identifier(project.project_id, "project_id")
    db_path = settings.resolved_sqlite_path
    now_iso = _utc_now_iso()

    with get_db_connection(db_path) as conn:
        existing = conn.execute(
            "SELECT * FROM projects WHERE project_id = ?;", (safe_project_id,)
        ).fetchone()
        if existing:
            return ProjectRecord(
                project_id=existing["project_id"],
                name=existing["name"],
                package_code=existing["package_code"],
                description=existing["description"],
                currency=existing["currency"],
                created_at=datetime.fromisoformat(existing["created_at"]),
            )

        conn.execute(
            """
            INSERT INTO projects (project_id, name, package_code, description, currency, created_at)
            VALUES (?, ?, ?, ?, ?, ?);
            """,
            (
                safe_project_id,
                project.name,
                project.package_code,
                project.description,
                project.currency,
                now_iso,
            ),
        )
        return ProjectRecord(
            project_id=safe_project_id,
            name=project.name,
            package_code=project.package_code,
            description=project.description,
            currency=project.currency,
            created_at=datetime.fromisoformat(now_iso),
        )


def _ensure_project_row(settings: Settings, project_id: str) -> str:
    safe_project_id = validate_safe_identifier(project_id, "project_id")
    with get_db_connection(settings.resolved_sqlite_path) as conn:
        row = conn.execute(
            "SELECT project_id FROM projects WHERE project_id = ?;",
            (safe_project_id,),
        ).fetchone()
        if not row:
            conn.execute(
                """
                INSERT INTO projects (project_id, name, package_code, description, currency, created_at)
                VALUES (?, ?, ?, ?, ?, ?);
                """,
                (
                    safe_project_id,
                    f"Project {safe_project_id}",
                    safe_project_id.upper(),
                    "Auto-registered project from Phase 1 document upload.",
                    "USD",
                    _utc_now_iso(),
                ),
            )
    return safe_project_id


def _normalize_company_key(name: str) -> str:
    cleaned = re.sub(
        r"\b(corp|corporation|llc|inc|ltd|limited|co|company|gmbh|plc)\b",
        "",
        name.lower(),
    )
    return re.sub(r"[^a-z0-9]", "", cleaned)


def _extract_vendor_identity_from_extracted(
    extracted: ExtractedDocument,
) -> tuple[Optional[str], Optional[str]]:
    """Extract (vendor_id, vendor_name) deterministically from PDF pages or spreadsheet sheets."""
    text_chunks: list[str] = [p.full_text for p in extracted.pages[:2]]
    for sheet in extracted.spreadsheet_sheets[:2]:
        rows = [sheet.headers, *sheet.rows[:25]] if sheet.headers else list(sheet.rows[:25])
        for r in rows:
            text_chunks.append(" | ".join(str(c) for c in r if c is not None))
    combined = strip_prompt_injection_directives("\n".join(text_chunks))

    vendor_name: Optional[str] = None
    m_name = re.search(
        r"(?:Vendor(?:\s+Name)?|Supplier(?:\s+Name)?|Bidder|Submitted\s+By|Prepared\s+By|Company)\s*[:|\-]\s*([^\n(|]+)",
        combined,
        re.IGNORECASE,
    )
    if m_name:
        candidate = " ".join(m_name.group(1).split()).strip(" -|:")
        candidate = re.sub(
            r"\s*\((?:Vendor\s+ID|ID)\s*:[^)]*\)\s*$", "", candidate, flags=re.IGNORECASE
        ).strip()
        if len(candidate) >= 2:
            vendor_name = candidate

    extracted_vid: Optional[str] = None
    m_vid = re.search(
        r"Vendor\s+ID\s*[:\-]\s*([A-Za-z0-9][A-Za-z0-9_-]{1,63})",
        combined,
        re.IGNORECASE,
    )
    if m_vid:
        extracted_vid = m_vid.group(1).strip()
    else:
        m_paren = re.search(
            r"(?:Vendor|Supplier|Bidder)\s*[:\-][^\n(]*\(([A-Za-z0-9][A-Za-z0-9_-]{1,31})\)",
            combined,
            re.IGNORECASE,
        )
        if m_paren:
            extracted_vid = m_paren.group(1).strip()

    if extracted_vid and not SAFE_ID_PATTERN.fullmatch(extracted_vid):
        extracted_vid = None

    return extracted_vid, vendor_name


def _resolve_vendor_metadata(
    *,
    settings: Settings,
    project_id: str,
    doc_type: DocumentType,
    doc_id: str,
    extracted: ExtractedDocument,
    explicit_vendor_id: Optional[str],
) -> tuple[Optional[str], Optional[str]]:
    """Resolve stable vendor_id and vendor_name across vendor quotations and technical submittals."""
    extracted_vid, vendor_name = _extract_vendor_identity_from_extracted(extracted)
    if explicit_vendor_id:
        return explicit_vendor_id, vendor_name

    if doc_type not in {DocumentType.VENDOR_QUOTATION, DocumentType.TECHNICAL_SUBMITTAL}:
        return None, None

    if extracted_vid:
        return extracted_vid, vendor_name

    if vendor_name:
        target_key = _normalize_company_key(vendor_name)
        with get_db_connection(settings.resolved_sqlite_path) as conn:
            rows = conn.execute(
                """
                SELECT vendor_id, vendor_name FROM documents
                WHERE project_id = ? AND vendor_id IS NOT NULL AND vendor_name IS NOT NULL;
                """,
                (project_id,),
            ).fetchall()
            for r in rows:
                if _normalize_company_key(r["vendor_name"]) == target_key:
                    return r["vendor_id"], vendor_name

        slug = re.sub(r"[^A-Z0-9]+", "-", vendor_name.upper()).strip("-")[:14] or "VENDOR"
        short_hash = hashlib.sha256(target_key.encode("utf-8")).hexdigest()[:4].upper()
        derived = f"VND-{slug}-{short_hash}"
        return derived[:64], vendor_name

    return f"VND-{doc_id[-6:].upper()}", None


def ingest_uploaded_document(
    *,
    settings: Settings,
    project_id: str,
    document_type: DocumentType,
    raw_filename: str,
    content: bytes,
    mime_type: Optional[str] = None,
    vendor_id: Optional[str] = None,
) -> DocumentUploadResponse:
    """Validate, safely persist, extract, and register an uploaded procurement document."""
    safe_project_id = _ensure_project_row(settings, project_id)
    safe_vendor_id = (
        validate_safe_identifier(vendor_id, "vendor_id") if vendor_id else None
    )

    sanitized_name = sanitize_filename(raw_filename)
    extension = validate_file_extension(sanitized_name, settings.allowed_extensions_set)
    security_warnings = validate_file_bytes(
        content, extension, settings.max_upload_bytes
    )

    doc_id = f"doc_{uuid.uuid4().hex[:12]}"
    sha256 = hashlib.sha256(content).hexdigest()

    upload_root = settings.resolved_upload_dir
    project_dir = resolve_within_directory(upload_root, upload_root / safe_project_id)
    extracted_dir = resolve_within_directory(project_dir, project_dir / "extracted")
    project_dir.mkdir(parents=True, exist_ok=True)
    extracted_dir.mkdir(parents=True, exist_ok=True)

    stored_file_path = resolve_within_directory(
        project_dir, project_dir / f"{doc_id}{extension}"
    )
    stored_file_path.write_bytes(content)

    extracted_artifact_path = resolve_within_directory(
        extracted_dir, extracted_dir / f"{doc_id}.json"
    )

    if extension == ".pdf":
        extracted = extract_pdf_document(
            stored_file_path,
            document_id=doc_id,
            sha256=sha256,
            original_filename=sanitized_name,
            security_warnings=security_warnings,
        )
    elif extension == ".xlsx":
        extracted = extract_xlsx_document(
            stored_file_path,
            document_id=doc_id,
            sha256=sha256,
            original_filename=sanitized_name,
            security_warnings=security_warnings,
        )
    else:
        extracted = extract_tabular_or_json_document(
            stored_file_path,
            document_id=doc_id,
            sha256=sha256,
            extension=extension,
            original_filename=sanitized_name,
            security_warnings=security_warnings,
        )

    injection_hits: list[str] = []
    for p in extracted.pages:
        injection_hits.extend(detect_prompt_injection_patterns(p.full_text))
    for sh in extracted.spreadsheet_sheets:
        for r in [sh.headers, *sh.rows]:
            injection_hits.extend(
                detect_prompt_injection_patterns(" ".join(str(c) for c in r if c is not None))
            )
    if injection_hits:
        warning_msg = (
            f"Detected {len(injection_hits)} prompt-injection directive(s); treated strictly as untrusted data and excluded from automated extraction."
        )
        if warning_msg not in security_warnings:
            security_warnings.append(warning_msg)
        extracted = extracted.model_copy(
            update={"security_warnings": list(security_warnings)}
        )

    extracted_artifact_path.write_text(
        extracted.model_dump_json(indent=2), encoding="utf-8"
    )

    resolved_vendor_id, resolved_vendor_name = _resolve_vendor_metadata(
        settings=settings,
        project_id=safe_project_id,
        doc_type=document_type,
        doc_id=doc_id,
        extracted=extracted,
        explicit_vendor_id=safe_vendor_id,
    )

    uploaded_at_iso = _utc_now_iso()
    extraction_status = "completed"
    with get_db_connection(settings.resolved_sqlite_path) as conn:
        if document_type in {DocumentType.RFQ, DocumentType.PROJECT_SCHEDULE}:
            prev_rows = conn.execute(
                """
                SELECT document_id, document_version FROM documents
                WHERE project_id = ? AND document_type = ? AND is_active_version = 1
                ORDER BY document_version DESC;
                """,
                (safe_project_id, document_type.value),
            ).fetchall()
        elif resolved_vendor_id:
            prev_rows = conn.execute(
                """
                SELECT document_id, document_version FROM documents
                WHERE project_id = ? AND document_type = ? AND vendor_id = ? AND is_active_version = 1
                ORDER BY document_version DESC;
                """,
                (safe_project_id, document_type.value, resolved_vendor_id),
            ).fetchall()
        else:
            prev_rows = []

        doc_version = (int(prev_rows[0]["document_version"]) + 1) if prev_rows else 1
        supersedes_id = prev_rows[0]["document_id"] if prev_rows else None
        for pr in prev_rows:
            conn.execute(
                "UPDATE documents SET is_active_version = 0 WHERE document_id = ?;",
                (pr["document_id"],),
            )

        conn.execute(
            """
            INSERT INTO documents (
                document_id, project_id, vendor_id, vendor_name, document_type,
                original_filename, sanitized_filename, storage_path,
                extension, mime_type, file_size_bytes, sha256,
                document_version, is_active_version, supersedes_document_id,
                page_count, extraction_status, extracted_artifact_path,
                security_warnings_json, uploaded_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
            """,
            (
                doc_id,
                safe_project_id,
                resolved_vendor_id,
                resolved_vendor_name,
                document_type.value,
                sanitized_name,
                sanitized_name,
                str(stored_file_path),
                extension,
                mime_type,
                len(content),
                sha256,
                doc_version,
                1,
                supersedes_id,
                extracted.page_count,
                extraction_status,
                str(extracted_artifact_path),
                json.dumps(security_warnings),
                uploaded_at_iso,
            ),
        )

    record = DocumentRecord(
        document_id=doc_id,
        project_id=safe_project_id,
        vendor_id=resolved_vendor_id,
        vendor_name=resolved_vendor_name,
        document_type=document_type,
        original_filename=sanitized_name,
        sanitized_filename=sanitized_name,
        extension=extension,
        mime_type=mime_type,
        file_size_bytes=len(content),
        sha256=sha256,
        document_version=doc_version,
        is_active_version=True,
        supersedes_document_id=supersedes_id,
        page_count=extracted.page_count,
        extraction_status=extraction_status,
        security_warnings=security_warnings,
        uploaded_at=datetime.fromisoformat(uploaded_at_iso),
    )

    total_spans = sum(p.span_count for p in extracted.pages)
    total_tables = sum(p.table_count for p in extracted.pages)
    preview = ExtractionPreview(
        page_count=extracted.page_count,
        searchable_pages=extracted.searchable_pages,
        total_spans=total_spans,
        total_tables=total_tables,
        spreadsheet_sheets=[s.sheet_name for s in extracted.spreadsheet_sheets],
    )
    return DocumentUploadResponse(document=record, extraction_preview=preview)


def _row_to_document_record(row) -> DocumentRecord:
    keys = row.keys() if hasattr(row, "keys") else []
    return DocumentRecord(
        document_id=row["document_id"],
        project_id=row["project_id"],
        vendor_id=row["vendor_id"],
        vendor_name=row["vendor_name"] if "vendor_name" in keys else None,
        document_type=DocumentType(row["document_type"]),
        original_filename=row["original_filename"],
        sanitized_filename=row["sanitized_filename"],
        extension=row["extension"],
        mime_type=row["mime_type"],
        file_size_bytes=int(row["file_size_bytes"]),
        sha256=row["sha256"],
        document_version=int(row["document_version"]) if "document_version" in keys and row["document_version"] is not None else 1,
        is_active_version=bool(row["is_active_version"]) if "is_active_version" in keys and row["is_active_version"] is not None else True,
        supersedes_document_id=row["supersedes_document_id"] if "supersedes_document_id" in keys else None,
        page_count=row["page_count"],
        extraction_status=row["extraction_status"],
        security_warnings=json.loads(row["security_warnings_json"] or "[]"),
        uploaded_at=datetime.fromisoformat(row["uploaded_at"]),
    )


def _backfill_missing_vendor_metadata(settings: Settings, row) -> Optional[tuple[Optional[str], Optional[str]]]:
    """Lazily resolve missing vendor_id/vendor_name for legacy vendor documents."""
    doc_type = DocumentType(row["document_type"])
    if doc_type not in {DocumentType.VENDOR_QUOTATION, DocumentType.TECHNICAL_SUBMITTAL}:
        return None
    if row["vendor_id"] and ("vendor_name" in row.keys() and row["vendor_name"]):
        return None
    artifact_raw = row["extracted_artifact_path"]
    if not artifact_raw:
        return None
    try:
        artifact_path = resolve_within_directory(
            settings.resolved_upload_dir, Path(artifact_raw)
        )
        if not artifact_path.exists():
            return None
        extracted = ExtractedDocument.model_validate_json(
            artifact_path.read_text(encoding="utf-8")
        )
        vid, vname = _resolve_vendor_metadata(
            settings=settings,
            project_id=row["project_id"],
            doc_type=doc_type,
            doc_id=row["document_id"],
            extracted=extracted,
            explicit_vendor_id=row["vendor_id"],
        )
        return vid, vname
    except Exception:
        return None


def list_documents(
    settings: Settings,
    project_id: Optional[str] = None,
    *,
    active_only: bool = False,
) -> list[DocumentRecord]:
    """List persisted documents, optionally filtered by safe project_id and active version."""
    safe_project_id = (
        validate_safe_identifier(project_id, "project_id") if project_id else None
    )
    with get_db_connection(settings.resolved_sqlite_path) as conn:
        if safe_project_id:
            if active_only:
                rows = conn.execute(
                    "SELECT * FROM documents WHERE project_id = ? AND is_active_version = 1 ORDER BY uploaded_at DESC;",
                    (safe_project_id,),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM documents WHERE project_id = ? ORDER BY uploaded_at DESC;",
                    (safe_project_id,),
                ).fetchall()
        else:
            if active_only:
                rows = conn.execute(
                    "SELECT * FROM documents WHERE is_active_version = 1 ORDER BY uploaded_at DESC;"
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM documents ORDER BY uploaded_at DESC;"
                ).fetchall()
        records: list[DocumentRecord] = []
        for r in rows:
            rec = _row_to_document_record(r)
            if rec.vendor_id is None or rec.vendor_name is None:
                inferred = _backfill_missing_vendor_metadata(settings, r)
                if inferred and (inferred[0] or inferred[1]):
                    new_vid = rec.vendor_id or inferred[0]
                    new_vname = rec.vendor_name or inferred[1]
                    conn.execute(
                        "UPDATE documents SET vendor_id = ?, vendor_name = ? WHERE document_id = ?;",
                        (new_vid, new_vname, rec.document_id),
                    )
                    rec = rec.model_copy(
                        update={"vendor_id": new_vid, "vendor_name": new_vname}
                    )
            records.append(rec)
        return records


def get_document_record(
    settings: Settings, document_id: str
) -> Optional[DocumentRecord]:
    """Retrieve a single document record by safe ID."""
    safe_doc_id = validate_safe_identifier(document_id, "document_id")
    with get_db_connection(settings.resolved_sqlite_path) as conn:
        row = conn.execute(
            "SELECT * FROM documents WHERE document_id = ?;", (safe_doc_id,)
        ).fetchone()
        return _row_to_document_record(row) if row else None


def load_extracted_document(
    settings: Settings, document_id: str
) -> Optional[ExtractedDocument]:
    """Load extracted JSON artifact safely within upload_dir boundary."""
    safe_doc_id = validate_safe_identifier(document_id, "document_id")
    with get_db_connection(settings.resolved_sqlite_path) as conn:
        row = conn.execute(
            "SELECT extracted_artifact_path FROM documents WHERE document_id = ?;",
            (safe_doc_id,),
        ).fetchone()
        if not row or not row["extracted_artifact_path"]:
            return None
        artifact_path = resolve_within_directory(
            settings.resolved_upload_dir, Path(row["extracted_artifact_path"])
        )
        if not artifact_path.exists():
            return None
        return ExtractedDocument.model_validate_json(
            artifact_path.read_text(encoding="utf-8")
        )


def save_bid_analysis_run(
    settings: Settings, report: BidIntelligenceReport
) -> None:
    """Persist validated Bid Intelligence run in SQLite."""
    safe_project_id = _ensure_project_row(settings, report.project_id)
    with get_db_connection(settings.resolved_sqlite_path) as conn:
        conn.execute(
            """
            INSERT INTO bid_analysis_runs (
                run_id, project_id, rfq_document_id, status, result_json, created_at
            ) VALUES (?, ?, ?, ?, ?, ?);
            """,
            (
                report.run_id,
                safe_project_id,
                report.rfq_baseline.rfq_document_id if report.rfq_baseline else None,
                report.agent_result.status,
                report.model_dump_json(),
                report.generated_at.isoformat(),
            ),
        )


def get_latest_bid_analysis_run(
    settings: Settings, project_id: str
) -> Optional[BidIntelligenceReport]:
    """Fetch most recent persisted Bid Intelligence report for a project."""
    safe_project_id = validate_safe_identifier(project_id, "project_id")
    with get_db_connection(settings.resolved_sqlite_path) as conn:
        row = conn.execute(
            """
            SELECT result_json FROM bid_analysis_runs
            WHERE project_id = ?
            ORDER BY created_at DESC
            LIMIT 1;
            """,
            (safe_project_id,),
        ).fetchone()
        return (
            BidIntelligenceReport.model_validate_json(row["result_json"])
            if row
            else None
        )


def get_bid_analysis_run(
    settings: Settings, project_id: str, run_id: str
) -> Optional[BidIntelligenceReport]:
    """Fetch a specific Bid Intelligence run by project and run_id."""
    safe_project_id = validate_safe_identifier(project_id, "project_id")
    safe_run_id = validate_safe_identifier(run_id, "run_id")
    with get_db_connection(settings.resolved_sqlite_path) as conn:
        row = conn.execute(
            """
            SELECT result_json FROM bid_analysis_runs
            WHERE project_id = ? AND run_id = ?;
            """,
            (safe_project_id, safe_run_id),
        ).fetchone()
        return (
            BidIntelligenceReport.model_validate_json(row["result_json"])
            if row
            else None
        )


def save_technical_compliance_run(
    settings: Settings, report: TechnicalComplianceReport
) -> None:
    """Persist validated Technical Compliance run in SQLite."""
    safe_project_id = _ensure_project_row(settings, report.project_id)
    with get_db_connection(settings.resolved_sqlite_path) as conn:
        conn.execute(
            """
            INSERT INTO technical_compliance_runs (
                run_id, project_id, rfq_document_id, status, result_json, created_at
            ) VALUES (?, ?, ?, ?, ?, ?);
            """,
            (
                report.run_id,
                safe_project_id,
                report.rfq_document_id,
                report.agent_result.status,
                report.model_dump_json(),
                report.generated_at.isoformat(),
            ),
        )


def get_latest_technical_compliance_run(
    settings: Settings, project_id: str
) -> Optional[TechnicalComplianceReport]:
    """Fetch most recent persisted Technical Compliance report for a project."""
    safe_project_id = validate_safe_identifier(project_id, "project_id")
    with get_db_connection(settings.resolved_sqlite_path) as conn:
        row = conn.execute(
            """
            SELECT result_json FROM technical_compliance_runs
            WHERE project_id = ?
            ORDER BY created_at DESC
            LIMIT 1;
            """,
            (safe_project_id,),
        ).fetchone()
        return (
            TechnicalComplianceReport.model_validate_json(row["result_json"])
            if row
            else None
        )


def get_technical_compliance_run(
    settings: Settings, project_id: str, run_id: str
) -> Optional[TechnicalComplianceReport]:
    """Fetch a specific Technical Compliance run by project and run_id."""
    safe_project_id = validate_safe_identifier(project_id, "project_id")
    safe_run_id = validate_safe_identifier(run_id, "run_id")
    with get_db_connection(settings.resolved_sqlite_path) as conn:
        row = conn.execute(
            """
            SELECT result_json FROM technical_compliance_runs
            WHERE project_id = ? AND run_id = ?;
            """,
            (safe_project_id, safe_run_id),
        ).fetchone()
        return (
            TechnicalComplianceReport.model_validate_json(row["result_json"])
            if row
            else None
        )


def load_stored_document_path(
    settings: Settings, document_id: str
) -> Optional[Path]:
    """Return validated raw stored file path inside upload_dir."""
    safe_doc_id = validate_safe_identifier(document_id, "document_id")
    with get_db_connection(settings.resolved_sqlite_path) as conn:
        row = conn.execute(
            "SELECT storage_path FROM documents WHERE document_id = ?;",
            (safe_doc_id,),
        ).fetchone()
        if not row or not row["storage_path"]:
            return None
        resolved = resolve_within_directory(
            settings.resolved_upload_dir, Path(row["storage_path"])
        )
        return resolved if resolved.exists() else None


def save_schedule_risk_run(
    settings: Settings, report: ScheduleRiskReport
) -> None:
    """Persist validated Schedule Risk run in SQLite."""
    safe_project_id = _ensure_project_row(settings, report.project_id)
    with get_db_connection(settings.resolved_sqlite_path) as conn:
        conn.execute(
            """
            INSERT INTO schedule_risk_runs (
                run_id, project_id, schedule_document_id, status, result_json, created_at
            ) VALUES (?, ?, ?, ?, ?, ?);
            """,
            (
                report.run_id,
                safe_project_id,
                report.schedule_document_id,
                report.agent_result.status,
                report.model_dump_json(),
                report.generated_at.isoformat(),
            ),
        )


def get_latest_schedule_risk_run(
    settings: Settings, project_id: str
) -> Optional[ScheduleRiskReport]:
    """Fetch most recent persisted Schedule Risk report for a project."""
    safe_project_id = validate_safe_identifier(project_id, "project_id")
    with get_db_connection(settings.resolved_sqlite_path) as conn:
        row = conn.execute(
            """
            SELECT result_json FROM schedule_risk_runs
            WHERE project_id = ?
            ORDER BY created_at DESC
            LIMIT 1;
            """,
            (safe_project_id,),
        ).fetchone()
        return (
            ScheduleRiskReport.model_validate_json(row["result_json"])
            if row
            else None
        )


def get_schedule_risk_run(
    settings: Settings, project_id: str, run_id: str
) -> Optional[ScheduleRiskReport]:
    """Fetch a specific Schedule Risk run by project and run_id."""
    safe_project_id = validate_safe_identifier(project_id, "project_id")
    safe_run_id = validate_safe_identifier(run_id, "run_id")
    with get_db_connection(settings.resolved_sqlite_path) as conn:
        row = conn.execute(
            """
            SELECT result_json FROM schedule_risk_runs
            WHERE project_id = ? AND run_id = ?;
            """,
            (safe_project_id, safe_run_id),
        ).fetchone()
        return (
            ScheduleRiskReport.model_validate_json(row["result_json"])
            if row
            else None
        )



def compute_project_package_fingerprint(settings: Settings, project_id: str) -> str:
    """Deterministic hash over active project document versions and applied human reviews."""
    safe_project_id = validate_safe_identifier(project_id, "project_id")
    active_docs = list_documents(settings, project_id=safe_project_id, active_only=True)
    doc_items = sorted(
        (
            d.document_type.value,
            d.vendor_id or "",
            d.document_id,
            d.document_version,
            d.sha256,
        )
        for d in active_docs
    )
    reviews = list_human_review_decisions(settings, safe_project_id, applied_only=True)
    rev_items = sorted(
        (r.review_id, r.vendor_id, r.target_type, r.target_key, r.status)
        for r in reviews
    )
    payload = json.dumps({"docs": doc_items, "reviews": rev_items}, sort_keys=True)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:24]


def save_decision_run(settings: Settings, report: ProcurementDecisionReport) -> None:
    """Persist validated ProcurementDecisionReport in SQLite."""
    safe_project_id = _ensure_project_row(settings, report.project_id)
    with get_db_connection(settings.resolved_sqlite_path) as conn:
        conn.execute(
            """
            INSERT INTO decision_runs (
                run_id, project_id, status, recommended_vendor_id,
                package_fingerprint, result_json, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?);
            """,
            (
                report.run_id,
                safe_project_id,
                report.recommendation_status,
                report.recommended_vendor_id,
                report.package_fingerprint,
                report.model_dump_json(),
                report.generated_at.isoformat(),
            ),
        )


def get_latest_decision_run(
    settings: Settings, project_id: str
) -> Optional[ProcurementDecisionReport]:
    """Fetch most recent persisted ProcurementDecisionReport for a project."""
    safe_project_id = validate_safe_identifier(project_id, "project_id")
    with get_db_connection(settings.resolved_sqlite_path) as conn:
        row = conn.execute(
            """
            SELECT result_json FROM decision_runs
            WHERE project_id = ?
            ORDER BY created_at DESC
            LIMIT 1;
            """,
            (safe_project_id,),
        ).fetchone()
        return (
            ProcurementDecisionReport.model_validate_json(row["result_json"])
            if row
            else None
        )


def get_decision_run(
    settings: Settings, project_id: str, run_id: str
) -> Optional[ProcurementDecisionReport]:
    """Fetch a specific ProcurementDecisionReport run."""
    safe_project_id = validate_safe_identifier(project_id, "project_id")
    safe_run_id = validate_safe_identifier(run_id, "run_id")
    with get_db_connection(settings.resolved_sqlite_path) as conn:
        row = conn.execute(
            "SELECT result_json FROM decision_runs WHERE project_id = ? AND run_id = ?;",
            (safe_project_id, safe_run_id),
        ).fetchone()
        return (
            ProcurementDecisionReport.model_validate_json(row["result_json"])
            if row
            else None
        )


def save_workflow_run(settings: Settings, report: WorkflowExecutionReport) -> None:
    """Persist full multi-agent WorkflowExecutionReport in SQLite."""
    safe_project_id = _ensure_project_row(settings, report.project_id)
    with get_db_connection(settings.resolved_sqlite_path) as conn:
        conn.execute(
            """
            INSERT INTO workflow_runs (
                workflow_id, project_id, status, package_fingerprint,
                result_json, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(workflow_id) DO UPDATE SET
                status = excluded.status,
                package_fingerprint = excluded.package_fingerprint,
                result_json = excluded.result_json,
                updated_at = excluded.updated_at;
            """,
            (
                report.workflow_id,
                safe_project_id,
                report.status,
                report.package_fingerprint,
                report.model_dump_json(),
                report.created_at.isoformat(),
                report.updated_at.isoformat(),
            ),
        )


def get_latest_workflow_run(
    settings: Settings, project_id: str
) -> Optional[WorkflowExecutionReport]:
    """Fetch latest WorkflowExecutionReport for a project."""
    safe_project_id = validate_safe_identifier(project_id, "project_id")
    with get_db_connection(settings.resolved_sqlite_path) as conn:
        row = conn.execute(
            """
            SELECT result_json FROM workflow_runs
            WHERE project_id = ?
            ORDER BY updated_at DESC
            LIMIT 1;
            """,
            (safe_project_id,),
        ).fetchone()
        return (
            WorkflowExecutionReport.model_validate_json(row["result_json"])
            if row
            else None
        )


def get_workflow_run(
    settings: Settings, project_id: str, workflow_id: str
) -> Optional[WorkflowExecutionReport]:
    """Fetch a specific WorkflowExecutionReport by workflow_id."""
    safe_project_id = validate_safe_identifier(project_id, "project_id")
    safe_wf_id = validate_safe_identifier(workflow_id, "workflow_id")
    with get_db_connection(settings.resolved_sqlite_path) as conn:
        row = conn.execute(
            "SELECT result_json FROM workflow_runs WHERE project_id = ? AND workflow_id = ?;",
            (safe_project_id, safe_wf_id),
        ).fetchone()
        return (
            WorkflowExecutionReport.model_validate_json(row["result_json"])
            if row
            else None
        )


def save_human_review_decision(
    settings: Settings, record: HumanReviewDecisionRecord
) -> None:
    """Persist human review correction/hold/rejection audit record."""
    safe_project_id = _ensure_project_row(settings, record.project_id)
    with get_db_connection(settings.resolved_sqlite_path) as conn:
        conn.execute(
            """
            INSERT INTO human_review_decisions (
                review_id, project_id, vendor_id, target_type, target_key,
                decision_action, reviewer_name, reviewer_role,
                original_value_json, corrected_value_json, reason,
                supporting_evidence_json, status, policy_block_reason,
                recalculated_workflow_id, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
            """,
            (
                record.review_id,
                safe_project_id,
                record.vendor_id,
                record.target_type,
                record.target_key,
                record.decision_action,
                record.reviewer_name,
                record.reviewer_role,
                json.dumps(record.original_value_json),
                json.dumps(record.corrected_value_json),
                record.reason,
                json.dumps([c.model_dump(mode="json") for c in record.supporting_evidence]),
                record.status,
                record.policy_block_reason,
                record.recalculated_workflow_id,
                record.created_at.isoformat(),
            ),
        )


def update_human_review_workflow_link(
    settings: Settings, review_id: str, workflow_id: str
) -> None:
    """Attach recalculated workflow_id to a persisted human review decision."""
    with get_db_connection(settings.resolved_sqlite_path) as conn:
        conn.execute(
            "UPDATE human_review_decisions SET recalculated_workflow_id = ? WHERE review_id = ?;",
            (workflow_id, review_id),
        )


def list_human_review_decisions(
    settings: Settings, project_id: str, *, applied_only: bool = False
) -> list[HumanReviewDecisionRecord]:
    """List persisted human review decisions in chronological or latest-first order."""
    safe_project_id = validate_safe_identifier(project_id, "project_id")
    with get_db_connection(settings.resolved_sqlite_path) as conn:
        if applied_only:
            rows = conn.execute(
                """
                SELECT * FROM human_review_decisions
                WHERE project_id = ? AND status = 'APPLIED'
                ORDER BY created_at ASC;
                """,
                (safe_project_id,),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT * FROM human_review_decisions
                WHERE project_id = ?
                ORDER BY created_at DESC;
                """,
                (safe_project_id,),
            ).fetchall()

    records: list[HumanReviewDecisionRecord] = []
    for r in rows:
        ev_raw = json.loads(r["supporting_evidence_json"] or "[]")
        records.append(
            HumanReviewDecisionRecord(
                review_id=r["review_id"],
                project_id=r["project_id"],
                vendor_id=r["vendor_id"],
                target_type=r["target_type"],
                target_key=r["target_key"],
                decision_action=r["decision_action"],
                reviewer_name=r["reviewer_name"],
                reviewer_role=r["reviewer_role"],
                original_value_json=json.loads(r["original_value_json"] or "{}"),
                corrected_value_json=json.loads(r["corrected_value_json"] or "{}"),
                reason=r["reason"],
                supporting_evidence=[EvidenceCitation.model_validate(item) for item in ev_raw],
                status=r["status"],  # type: ignore[arg-type]
                policy_block_reason=r["policy_block_reason"],
                recalculated_workflow_id=r["recalculated_workflow_id"],
                created_at=datetime.fromisoformat(r["created_at"]),
            )
        )
    return records


def append_audit_log(settings: Settings, entry: AuditLogEntry) -> None:
    """Append an immutable timestamped entry to the project audit log."""
    safe_project_id = _ensure_project_row(settings, entry.project_id)
    with get_db_connection(settings.resolved_sqlite_path) as conn:
        conn.execute(
            """
            INSERT INTO audit_logs (
                log_id, project_id, workflow_id, actor, actor_type,
                action, status, details_json, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);
            """,
            (
                entry.log_id,
                safe_project_id,
                entry.workflow_id,
                entry.actor,
                entry.actor_type,
                entry.action,
                entry.status,
                json.dumps(entry.details),
                entry.created_at.isoformat(),
            ),
        )


def list_audit_logs(
    settings: Settings, project_id: str, limit: int = 100
) -> list[AuditLogEntry]:
    """Retrieve recent audit trail entries for a project."""
    safe_project_id = validate_safe_identifier(project_id, "project_id")
    with get_db_connection(settings.resolved_sqlite_path) as conn:
        rows = conn.execute(
            """
            SELECT * FROM audit_logs
            WHERE project_id = ?
            ORDER BY created_at DESC
            LIMIT ?;
            """,
            (safe_project_id, max(1, min(limit, 500))),
        ).fetchall()
    return [
        AuditLogEntry(
            log_id=r["log_id"],
            project_id=r["project_id"],
            workflow_id=r["workflow_id"],
            actor=r["actor"],
            actor_type=r["actor_type"],  # type: ignore[arg-type]
            action=r["action"],
            status=r["status"],
            details=json.loads(r["details_json"] or "{}"),
            created_at=datetime.fromisoformat(r["created_at"]),
        )
        for r in rows
    ]
