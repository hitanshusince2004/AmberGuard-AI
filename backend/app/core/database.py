"""SQLite persistence initialization and connection management."""

from contextlib import contextmanager
from pathlib import Path
import sqlite3
from typing import Iterator

SCHEMA_SQL = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS projects (
    project_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    package_code TEXT NOT NULL,
    description TEXT,
    currency TEXT NOT NULL DEFAULT 'USD',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS documents (
    document_id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL,
    vendor_id TEXT,
    vendor_name TEXT,
    document_type TEXT NOT NULL,
    original_filename TEXT NOT NULL,
    sanitized_filename TEXT NOT NULL,
    storage_path TEXT NOT NULL,
    extension TEXT NOT NULL,
    mime_type TEXT,
    file_size_bytes INTEGER NOT NULL,
    sha256 TEXT NOT NULL,
    document_version INTEGER NOT NULL DEFAULT 1,
    is_active_version INTEGER NOT NULL DEFAULT 1,
    supersedes_document_id TEXT,
    page_count INTEGER,
    extraction_status TEXT NOT NULL,
    extracted_artifact_path TEXT,
    security_warnings_json TEXT NOT NULL DEFAULT '[]',
    uploaded_at TEXT NOT NULL,
    FOREIGN KEY (project_id) REFERENCES projects (project_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_documents_project_id ON documents (project_id);
CREATE INDEX IF NOT EXISTS idx_documents_vendor_id ON documents (vendor_id);

CREATE TABLE IF NOT EXISTS bid_analysis_runs (
    run_id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL,
    rfq_document_id TEXT,
    status TEXT NOT NULL,
    result_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (project_id) REFERENCES projects (project_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_bid_runs_project_id ON bid_analysis_runs (project_id);

CREATE TABLE IF NOT EXISTS technical_compliance_runs (
    run_id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL,
    rfq_document_id TEXT,
    status TEXT NOT NULL,
    result_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (project_id) REFERENCES projects (project_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_tech_runs_project_id ON technical_compliance_runs (project_id);

CREATE TABLE IF NOT EXISTS schedule_risk_runs (
    run_id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL,
    schedule_document_id TEXT,
    status TEXT NOT NULL,
    result_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (project_id) REFERENCES projects (project_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_sched_runs_project_id ON schedule_risk_runs (project_id);

CREATE TABLE IF NOT EXISTS decision_runs (
    run_id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL,
    status TEXT NOT NULL,
    recommended_vendor_id TEXT,
    package_fingerprint TEXT NOT NULL,
    result_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (project_id) REFERENCES projects (project_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_decision_runs_project_id ON decision_runs (project_id);

CREATE TABLE IF NOT EXISTS workflow_runs (
    workflow_id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL,
    status TEXT NOT NULL,
    package_fingerprint TEXT NOT NULL,
    result_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (project_id) REFERENCES projects (project_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_workflow_runs_project_id ON workflow_runs (project_id);

CREATE TABLE IF NOT EXISTS human_review_decisions (
    review_id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL,
    vendor_id TEXT NOT NULL,
    target_type TEXT NOT NULL,
    target_key TEXT NOT NULL,
    decision_action TEXT NOT NULL,
    reviewer_name TEXT NOT NULL,
    reviewer_role TEXT NOT NULL,
    original_value_json TEXT NOT NULL DEFAULT '{}',
    corrected_value_json TEXT NOT NULL DEFAULT '{}',
    reason TEXT NOT NULL,
    supporting_evidence_json TEXT NOT NULL DEFAULT '[]',
    status TEXT NOT NULL,
    policy_block_reason TEXT,
    recalculated_workflow_id TEXT,
    created_at TEXT NOT NULL,
    FOREIGN KEY (project_id) REFERENCES projects (project_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_hr_decisions_project_id ON human_review_decisions (project_id);

CREATE TABLE IF NOT EXISTS audit_logs (
    log_id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL,
    workflow_id TEXT,
    actor TEXT NOT NULL,
    actor_type TEXT NOT NULL,
    action TEXT NOT NULL,
    status TEXT NOT NULL,
    details_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL,
    FOREIGN KEY (project_id) REFERENCES projects (project_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_audit_logs_project_id ON audit_logs (project_id);
"""


def init_database(db_path: Path) -> None:
    """Ensure SQLite database file and schema (with safe column migrations) exist."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    try:
        conn.executescript(SCHEMA_SQL)
        cols = {
            row[1]
            for row in conn.execute("PRAGMA table_info(documents);").fetchall()
        }
        if "vendor_name" not in cols:
            conn.execute("ALTER TABLE documents ADD COLUMN vendor_name TEXT;")
        if "document_version" not in cols:
            conn.execute(
                "ALTER TABLE documents ADD COLUMN document_version INTEGER NOT NULL DEFAULT 1;"
            )
        if "is_active_version" not in cols:
            conn.execute(
                "ALTER TABLE documents ADD COLUMN is_active_version INTEGER NOT NULL DEFAULT 1;"
            )
        if "supersedes_document_id" not in cols:
            conn.execute(
                "ALTER TABLE documents ADD COLUMN supersedes_document_id TEXT;"
            )
        conn.commit()
    finally:
        conn.close()


@contextmanager
def get_db_connection(db_path: Path) -> Iterator[sqlite3.Connection]:
    """Yield a configured SQLite connection with row dictionary mapping."""
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def check_database_health(db_path: Path) -> bool:
    """Run deterministic connectivity probe against SQLite."""
    try:
        with get_db_connection(db_path) as conn:
            row = conn.execute("SELECT 1 AS ok;").fetchone()
            return bool(row and row["ok"] == 1)
    except sqlite3.Error:
        return False
