"""Document upload, inspection, and evidence verification endpoints."""

from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status

from app.api.deps import get_app_settings, require_public_demo_write_access
from app.core.config import Settings
from app.core.security import SecurityValidationError
from app.schemas.common import DocumentType
from app.schemas.extraction import ExtractedDocument
from app.schemas.project import DocumentListResponse, DocumentRecord, DocumentUploadResponse
from app.schemas.verification import (
    EvidenceVerificationRequest,
    EvidenceVerificationResult,
)
from app.services.evidence_verifier import verify_citation
from app.services.storage import (
    get_document_record,
    ingest_uploaded_document,
    list_documents,
    load_extracted_document,
)

router = APIRouter(prefix="/api/v1", tags=["documents"])

READ_CHUNK_SIZE = 1024 * 1024  # 1 MiB streaming chunks


async def _read_bounded_upload(file: UploadFile, max_bytes: int) -> bytes:
    """Read uploaded file incrementally and abort immediately if size exceeds limit."""
    chunks: list[bytes] = []
    total_read = 0
    while True:
        chunk = await file.read(READ_CHUNK_SIZE)
        if not chunk:
            break
        total_read += len(chunk)
        if total_read > max_bytes:
            raise SecurityValidationError(
                f"Uploaded file exceeds maximum allowed size of {max_bytes} bytes.",
                status_code=413,
            )
        chunks.append(chunk)
    return b"".join(chunks)


@router.post(
    "/documents/upload",
    response_model=DocumentUploadResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_document(
    project_id: str = Form(..., min_length=1, max_length=64),
    document_type: DocumentType = Form(default=DocumentType.OTHER),
    vendor_id: Optional[str] = Form(default=None),
    file: UploadFile = File(...),
    settings: Settings = Depends(require_public_demo_write_access),
) -> DocumentUploadResponse:
    """Validate, store, and extract an untrusted procurement document."""
    try:
        content = await _read_bounded_upload(file, settings.max_upload_bytes)
        return ingest_uploaded_document(
            settings=settings,
            project_id=project_id,
            document_type=document_type,
            raw_filename=file.filename or "",
            content=content,
            mime_type=file.content_type,
            vendor_id=vendor_id,
        )
    except SecurityValidationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
    finally:
        await file.close()


@router.get("/documents", response_model=DocumentListResponse)
def get_documents(
    project_id: Optional[str] = Query(default=None),
    settings: Settings = Depends(get_app_settings),
) -> DocumentListResponse:
    """List uploaded documents, optionally filtered by project_id."""
    try:
        docs = list_documents(settings, project_id=project_id)
    except SecurityValidationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
    return DocumentListResponse(project_id=project_id, count=len(docs), documents=docs)


@router.get("/documents/{document_id}", response_model=DocumentRecord)
def get_document(
    document_id: str,
    settings: Settings = Depends(get_app_settings),
) -> DocumentRecord:
    """Retrieve metadata for a single uploaded document."""
    try:
        record = get_document_record(settings, document_id)
    except SecurityValidationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
    if not record:
        raise HTTPException(status_code=404, detail="Document not found.")
    return record


@router.get("/documents/{document_id}/extracted", response_model=ExtractedDocument)
def get_extracted_document(
    document_id: str,
    settings: Settings = Depends(get_app_settings),
) -> ExtractedDocument:
    """Retrieve searchable spans, bounding boxes, and extracted tables for a document."""
    try:
        extracted = load_extracted_document(settings, document_id)
    except SecurityValidationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
    if not extracted:
        raise HTTPException(status_code=404, detail="Extracted artifact not found.")
    return extracted


@router.post("/evidence/verify", response_model=EvidenceVerificationResult)
def verify_document_evidence(
    payload: EvidenceVerificationRequest,
    settings: Settings = Depends(get_app_settings),
) -> EvidenceVerificationResult:
    """Deterministically verify a source citation against an extracted document."""
    try:
        extracted = load_extracted_document(settings, payload.document_id)
    except SecurityValidationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
    if not extracted:
        raise HTTPException(status_code=404, detail="Document artifact not found.")
    return verify_citation(extracted, payload)
