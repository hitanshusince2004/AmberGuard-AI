"""PDF and spreadsheet extraction artifact schemas with page numbers and bounding boxes."""

from typing import Any, Literal, Optional

from pydantic import BaseModel, Field

from app.schemas.common import BoundingBox


class ExtractedSpan(BaseModel):
    """Searchable PDF text span anchored to exact page number and bounding box."""

    span_id: str
    page_number: int = Field(ge=1)
    text: str
    bbox: BoundingBox
    font_name: Optional[str] = None
    font_size: Optional[float] = None
    block_no: int = Field(ge=0)
    line_no: int = Field(ge=0)


class ExtractedTableCell(BaseModel):
    """Individual cell inside a table extracted by pdfplumber."""

    row_index: int = Field(ge=0)
    col_index: int = Field(ge=0)
    text: str
    bbox: Optional[BoundingBox] = None


class ExtractedTable(BaseModel):
    """Structured table extracted from a PDF page with bounding boxes."""

    table_id: str
    page_number: int = Field(ge=1)
    bbox: BoundingBox
    headers: list[str] = Field(default_factory=list)
    rows: list[list[str]] = Field(default_factory=list)
    cells: list[ExtractedTableCell] = Field(default_factory=list)


class ExtractedPage(BaseModel):
    """Per-page extracted text, spans, and structured tables."""

    page_number: int = Field(ge=1)
    width: float = Field(gt=0.0)
    height: float = Field(gt=0.0)
    full_text: str
    is_searchable: bool
    span_count: int = Field(ge=0)
    table_count: int = Field(ge=0)
    spans: list[ExtractedSpan] = Field(default_factory=list)
    tables: list[ExtractedTable] = Field(default_factory=list)


class SpreadsheetSheetPreview(BaseModel):
    """Read-only extracted worksheet summary from an XLSX file."""

    sheet_name: str
    row_count: int = Field(ge=0)
    col_count: int = Field(ge=0)
    headers: list[str] = Field(default_factory=list)
    rows: list[list[Any]] = Field(default_factory=list)


class ExtractedDocument(BaseModel):
    """Complete extracted artifact saved for downstream verification and agents."""

    document_id: str
    filename: str
    sha256: str = Field(min_length=64, max_length=64)
    page_count: int = Field(ge=0)
    searchable_pages: int = Field(ge=0)
    untrusted_data: Literal[True] = True
    extraction_engine: str
    security_warnings: list[str] = Field(default_factory=list)
    pages: list[ExtractedPage] = Field(default_factory=list)
    spreadsheet_sheets: list[SpreadsheetSheetPreview] = Field(default_factory=list)
