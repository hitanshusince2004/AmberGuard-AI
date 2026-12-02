"""Searchable PDF text/table extraction (PyMuPDF + pdfplumber) and safe XLSX preview."""

import csv
import json
from pathlib import Path
from typing import Any

import pymupdf
import openpyxl
import pdfplumber

from app.core.security import sanitize_untrusted_text
from app.schemas.common import BoundingBox
from app.schemas.extraction import (
    ExtractedDocument,
    ExtractedPage,
    ExtractedSpan,
    ExtractedTable,
    ExtractedTableCell,
    SpreadsheetSheetPreview,
)


def _clamp_bbox(
    x0: float,
    y0: float,
    x1: float,
    y1: float,
    page_width: float,
    page_height: float,
) -> BoundingBox:
    cx0 = max(0.0, min(float(x0), page_width))
    cy0 = max(0.0, min(float(y0), page_height))
    cx1 = max(cx0, min(float(x1), page_width))
    cy1 = max(cy0, min(float(y1), page_height))
    return BoundingBox(
        x0=round(cx0, 2),
        y0=round(cy0, 2),
        x1=round(cx1, 2),
        y1=round(cy1, 2),
        page_width=round(page_width, 2),
        page_height=round(page_height, 2),
    )


def extract_pdf_document(
    pdf_path: Path,
    document_id: str,
    sha256: str,
    original_filename: str | None = None,
    security_warnings: list[str] | None = None,
) -> ExtractedDocument:
    """Extract searchable text spans (PyMuPDF) and tables (pdfplumber) with page & bboxes."""
    pages: list[ExtractedPage] = []
    searchable_pages = 0

    with pymupdf.open(str(pdf_path)) as fitz_doc, pdfplumber.open(str(pdf_path)) as plumber_doc:
        page_count = fitz_doc.page_count
        for idx in range(page_count):
            page_num = idx + 1
            f_page = fitz_doc.load_page(idx)
            p_page = plumber_doc.pages[idx]
            page_width = float(f_page.rect.width)
            page_height = float(f_page.rect.height)

            text_dict = f_page.get_text("dict")
            spans: list[ExtractedSpan] = []
            line_texts: list[str] = []
            span_counter = 0

            for block in text_dict.get("blocks", []):
                if block.get("type", 0) != 0:
                    continue
                block_no = int(block.get("number", 0))
                for line_idx, line in enumerate(block.get("lines", [])):
                    line_parts: list[str] = []
                    for span in line.get("spans", []):
                        raw_text = span.get("text", "")
                        clean_text = sanitize_untrusted_text(raw_text)
                        if not clean_text.strip():
                            continue
                        span_counter += 1
                        bbox = _clamp_bbox(
                            *span["bbox"],
                            page_width=page_width,
                            page_height=page_height,
                        )
                        spans.append(
                            ExtractedSpan(
                                span_id=f"p{page_num}_s{span_counter}",
                                page_number=page_num,
                                text=clean_text,
                                bbox=bbox,
                                font_name=span.get("font"),
                                font_size=round(float(span["size"]), 2)
                                if span.get("size") is not None
                                else None,
                                block_no=block_no,
                                line_no=line_idx,
                            )
                        )
                        line_parts.append(clean_text)
                    joined_line = " ".join(part.strip() for part in line_parts if part.strip())
                    if joined_line:
                        line_texts.append(joined_line)

            tables: list[ExtractedTable] = []
            found_tables = p_page.find_tables()
            for t_idx, table_obj in enumerate(found_tables, start=1):
                raw_rows = table_obj.extract() or []
                cleaned_rows: list[list[str]] = []
                cells: list[ExtractedTableCell] = []

                for r_idx, row in enumerate(raw_rows):
                    row_vals: list[str] = []
                    cell_boxes = (
                        table_obj.rows[r_idx].cells
                        if r_idx < len(table_obj.rows)
                        else []
                    )
                    for c_idx, cell_val in enumerate(row):
                        cell_text = sanitize_untrusted_text(
                            "" if cell_val is None else str(cell_val)
                        )
                        cell_text = " ".join(cell_text.split())
                        row_vals.append(cell_text)

                        cell_bbox = None
                        if c_idx < len(cell_boxes) and cell_boxes[c_idx] is not None:
                            cell_bbox = _clamp_bbox(
                                *cell_boxes[c_idx],
                                page_width=page_width,
                                page_height=page_height,
                            )
                        cells.append(
                            ExtractedTableCell(
                                row_index=r_idx,
                                col_index=c_idx,
                                text=cell_text,
                                bbox=cell_bbox,
                            )
                        )
                    if any(v for v in row_vals):
                        cleaned_rows.append(row_vals)

                if not cleaned_rows:
                    continue

                headers = cleaned_rows[0]
                body_rows = cleaned_rows[1:] if len(cleaned_rows) > 1 else []
                table_bbox = _clamp_bbox(
                    *table_obj.bbox,
                    page_width=page_width,
                    page_height=page_height,
                )
                tables.append(
                    ExtractedTable(
                        table_id=f"p{page_num}_t{t_idx}",
                        page_number=page_num,
                        bbox=table_bbox,
                        headers=headers,
                        rows=body_rows,
                        cells=cells,
                    )
                )

            full_text = "\n".join(line_texts)
            is_searchable = bool(full_text.strip())
            if is_searchable:
                searchable_pages += 1

            pages.append(
                ExtractedPage(
                    page_number=page_num,
                    width=round(page_width, 2),
                    height=round(page_height, 2),
                    full_text=full_text,
                    is_searchable=is_searchable,
                    span_count=len(spans),
                    table_count=len(tables),
                    spans=spans,
                    tables=tables,
                )
            )

    return ExtractedDocument(
        document_id=document_id,
        filename=original_filename or pdf_path.name,
        sha256=sha256,
        page_count=len(pages),
        searchable_pages=searchable_pages,
        extraction_engine="pymupdf+pdfplumber",
        security_warnings=security_warnings or [],
        pages=pages,
    )


def extract_xlsx_document(
    xlsx_path: Path,
    document_id: str,
    sha256: str,
    original_filename: str | None = None,
    security_warnings: list[str] | None = None,
    max_preview_rows: int = 1000,
) -> ExtractedDocument:
    """Safely extract read-only cell values from an XLSX workbook (data_only=True)."""
    sheets: list[SpreadsheetSheetPreview] = []
    wb = openpyxl.load_workbook(str(xlsx_path), read_only=True, data_only=True)
    try:
        for sheet_name in wb.sheetnames:
            ws = wb[sheet_name]
            all_rows: list[list[Any]] = []
            max_cols = 0
            for idx, row in enumerate(ws.iter_rows(values_only=True)):
                if idx >= max_preview_rows:
                    break
                normalized_row: list[Any] = []
                for val in row:
                    if isinstance(val, str):
                        normalized_row.append(sanitize_untrusted_text(val))
                    elif val is None:
                        normalized_row.append(None)
                    elif isinstance(val, (int, float, bool)):
                        normalized_row.append(val)
                    else:
                        normalized_row.append(sanitize_untrusted_text(str(val)))
                if any(v is not None and str(v).strip() != "" for v in normalized_row):
                    max_cols = max(max_cols, len(normalized_row))
                    all_rows.append(normalized_row)

            headers = (
                ["" if v is None else str(v) for v in all_rows[0]] if all_rows else []
            )
            data_rows = all_rows[1:] if len(all_rows) > 1 else []
            sheets.append(
                SpreadsheetSheetPreview(
                    sheet_name=sanitize_untrusted_text(sheet_name),
                    row_count=len(all_rows),
                    col_count=max_cols,
                    headers=headers,
                    rows=data_rows,
                )
            )
    finally:
        wb.close()

    return ExtractedDocument(
        document_id=document_id,
        filename=original_filename or xlsx_path.name,
        sha256=sha256,
        page_count=len(sheets),
        searchable_pages=len(sheets),
        extraction_engine="openpyxl",
        security_warnings=security_warnings or [],
        spreadsheet_sheets=sheets,
    )


def extract_tabular_or_json_document(
    file_path: Path,
    document_id: str,
    sha256: str,
    extension: str,
    original_filename: str | None = None,
    security_warnings: list[str] | None = None,
) -> ExtractedDocument:
    """Safely parse UTF-8 CSV or JSON files as untrusted structured previews."""
    sheets: list[SpreadsheetSheetPreview] = []
    raw_text = sanitize_untrusted_text(file_path.read_text(encoding="utf-8"))

    if extension == ".csv":
        reader = list(csv.reader(raw_text.splitlines()))
        headers = reader[0] if reader else []
        rows = reader[1:1001] if len(reader) > 1 else []
        max_cols = max((len(r) for r in reader), default=0)
        sheets.append(
            SpreadsheetSheetPreview(
                sheet_name="csv",
                row_count=len(reader),
                col_count=max_cols,
                headers=headers,
                rows=rows,
            )
        )
    elif extension == ".json":
        parsed = json.loads(raw_text)
        preview_keys = list(parsed.keys()) if isinstance(parsed, dict) else ["items"]
        rows_preview: list[list[Any]] = []
        if isinstance(parsed, dict):
            rows_preview = [[str(k), json.dumps(v)[:500]] for k, v in list(parsed.items())[:100]]
        elif isinstance(parsed, list):
            rows_preview = [[json.dumps(item)[:500]] for item in parsed[:100]]
        sheets.append(
            SpreadsheetSheetPreview(
                sheet_name="json",
                row_count=1 if isinstance(parsed, dict) else len(parsed),
                col_count=len(preview_keys),
                headers=[str(k) for k in preview_keys[:20]],
                rows=rows_preview,
            )
        )

    return ExtractedDocument(
        document_id=document_id,
        filename=original_filename or file_path.name,
        sha256=sha256,
        page_count=1,
        searchable_pages=1,
        extraction_engine=f"python-{extension.lstrip('.')}",
        security_warnings=security_warnings or [],
        spreadsheet_sheets=sheets,
    )
