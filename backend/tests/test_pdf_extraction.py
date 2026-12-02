"""Tests for searchable PDF text & table extraction with page numbers and bounding boxes."""

import hashlib
from pathlib import Path

from app.services.pdf_extractor import extract_pdf_document, extract_xlsx_document

REPO_ROOT = Path(__file__).resolve().parents[2]
SYNTHETIC_DIR = REPO_ROOT / "data" / "synthetic" / "dc_switchgear_pkg"


def test_extract_all_synthetic_pdfs_with_spans_tables_and_bboxes() -> None:
    pdf_paths = sorted(SYNTHETIC_DIR.rglob("*.pdf"))
    assert len(pdf_paths) == 7

    for pdf_path in pdf_paths:
        sha = hashlib.sha256(pdf_path.read_bytes()).hexdigest()
        extracted = extract_pdf_document(pdf_path, pdf_path.stem, sha)

        assert extracted.untrusted_data is True
        assert extracted.page_count >= 2
        assert extracted.searchable_pages == extracted.page_count

        total_spans = sum(p.span_count for p in extracted.pages)
        total_tables = sum(p.table_count for p in extracted.pages)
        assert total_spans > 10
        assert total_tables >= 1

        for page in extracted.pages:
            assert page.is_searchable is True
            for span in page.spans:
                assert span.page_number == page.page_number
                assert 0.0 <= span.bbox.x0 <= span.bbox.x1 <= page.width
                assert 0.0 <= span.bbox.y0 <= span.bbox.y1 <= page.height
            for table in page.tables:
                assert table.page_number == page.page_number
                assert len(table.headers) >= 2
                assert len(table.rows) >= 1
                assert 0.0 <= table.bbox.x0 <= table.bbox.x1 <= page.width
                assert 0.0 <= table.bbox.y0 <= table.bbox.y1 <= page.height


def test_extract_synthetic_schedule_xlsx() -> None:
    xlsx_path = SYNTHETIC_DIR / "schedule" / "master_project_schedule.xlsx"
    sha = hashlib.sha256(xlsx_path.read_bytes()).hexdigest()
    extracted = extract_xlsx_document(xlsx_path, "sched_1", sha)

    sheet_names = [s.sheet_name for s in extracted.spreadsheet_sheets]
    assert sheet_names == [
        "Project_Info",
        "Baseline_Tasks",
        "Dependencies",
        "Vendor_Lead_Time_Scenarios",
    ]
    tasks_sheet = extracted.spreadsheet_sheets[1]
    assert tasks_sheet.headers[0] == "task_id"
    assert len(tasks_sheet.rows) == 12
