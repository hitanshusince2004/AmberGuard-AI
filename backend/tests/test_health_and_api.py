"""Integration tests for FastAPI health, document upload, extraction APIs, and FastMCP server."""

import asyncio
from pathlib import Path

from fastapi.testclient import TestClient

from app.mcp.server import mcp

REPO_ROOT = Path(__file__).resolve().parents[2]
SYNTHETIC_DIR = REPO_ROOT / "data" / "synthetic" / "dc_switchgear_pkg"


def test_health_endpoint_ok_and_no_secret_leak(client: TestClient) -> None:
    for path in ("/health", "/api/v1/health"):
        resp = client.get(path)
        assert resp.status_code == 200
        body = resp.json()
        assert body["status"] == "ok"
        assert body["service"] == "amberguard-ai"
        assert body["checks"]["database"] == "ok"
        assert body["checks"]["upload_storage"] == "ok"
        serialized = str(body).lower()
        assert "api_key" not in serialized
        assert "secret" not in serialized


def test_upload_list_inspect_and_verify_pdf_flow(client: TestClient) -> None:
    pdf_path = SYNTHETIC_DIR / "vendors" / "meridian_switchgear" / "quotation.pdf"
    up_resp = client.post(
        "/api/v1/documents/upload",
        data={
            "project_id": "dc-ph2-swg-2026",
            "document_type": "VENDOR_QUOTATION",
            "vendor_id": "VND-TEST-01",
        },
        files={"file": ("quotation.pdf", pdf_path.read_bytes(), "application/pdf")},
    )
    assert up_resp.status_code == 201
    up_data = up_resp.json()
    doc_id = up_data["document"]["document_id"]
    assert up_data["extraction_preview"]["page_count"] >= 3
    assert up_data["extraction_preview"]["total_tables"] >= 2

    list_resp = client.get("/api/v1/documents", params={"project_id": "dc-ph2-swg-2026"})
    assert list_resp.status_code == 200
    assert list_resp.json()["count"] == 1

    meta_resp = client.get(f"/api/v1/documents/{doc_id}")
    assert meta_resp.status_code == 200
    assert meta_resp.json()["sha256"] == up_data["document"]["sha256"]

    ext_resp = client.get(f"/api/v1/documents/{doc_id}/extracted")
    assert ext_resp.status_code == 200
    ext_json = ext_resp.json()
    assert ext_json["untrusted_data"] is True
    assert ext_json["page_count"] == up_data["extraction_preview"]["page_count"]

    verify_ok = client.post(
        "/api/v1/evidence/verify",
        json={
            "document_id": doc_id,
            "expected_numeric_or_key": "2,845,000.00",
            "citation": {
                "citation_id": "api-cit-1",
                "document_id": doc_id,
                "document_name": "quotation.pdf",
                "page_number": 1,
                "quoted_text": "$2,845,000.00",
            },
        },
    )
    assert verify_ok.status_code == 200
    assert verify_ok.json()["verified"] is True

    verify_fake = client.post(
        "/api/v1/evidence/verify",
        json={
            "document_id": doc_id,
            "citation": {
                "citation_id": "api-cit-fake",
                "document_id": doc_id,
                "document_name": "quotation.pdf",
                "page_number": 1,
                "quoted_text": "$1,111,111.11 fabricated discount",
            },
        },
    )
    assert verify_fake.status_code == 200
    assert verify_fake.json()["verified"] is False
    assert verify_fake.json()["outcome"] == "UNVERIFIED_MISSING_QUOTE"


def test_upload_xlsx_schedule_flow(client: TestClient) -> None:
    xlsx_path = SYNTHETIC_DIR / "schedule" / "master_project_schedule.xlsx"
    up_resp = client.post(
        "/api/v1/documents/upload",
        data={
            "project_id": "dc-ph2-swg-2026",
            "document_type": "PROJECT_SCHEDULE",
        },
        files={
            "file": (
                "master_project_schedule.xlsx",
                xlsx_path.read_bytes(),
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
    )
    assert up_resp.status_code == 201
    sheets = up_resp.json()["extraction_preview"]["spreadsheet_sheets"]
    assert "Baseline_Tasks" in sheets
    assert "Dependencies" in sheets


def test_fastmcp_foundation_tools_registered() -> None:
    tools = asyncio.run(mcp.list_tools())
    tool_names = {t.name for t in tools}
    assert {"health_check", "list_project_documents", "verify_document_citation"}.issubset(
        tool_names
    )
