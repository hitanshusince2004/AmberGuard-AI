"""Security validation and untrusted document sanitization utilities.

Mandatory engineering guarantees:
- Treat all uploaded documents as untrusted data, never executable instructions.
- Validate file types, file sizes, identifiers, and filesystem paths.
- Prevent path traversal, macro-enabled spreadsheets, and control-char spoofing.
"""

from io import BytesIO
import json
from pathlib import Path, PurePosixPath, PureWindowsPath
import re
import zipfile

import pymupdf
import openpyxl

SAFE_ID_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")
SAFE_FILENAME_CHAR_PATTERN = re.compile(r"[^A-Za-z0-9._-]")
CONTROL_CHAR_PATTERN = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
BIDI_AND_ZERO_WIDTH_PATTERN = re.compile(r"[\u200b-\u200f\u202a-\u202e\u2066-\u2069\ufeff]")

FORBIDDEN_EXTENSIONS = {
    ".xlsm",
    ".xlsb",
    ".exe",
    ".dll",
    ".bat",
    ".cmd",
    ".ps1",
    ".sh",
    ".py",
    ".js",
    ".mjs",
    ".html",
    ".htm",
    ".svg",
    ".zip",
}

PDF_SUSPICIOUS_MARKERS = (
    b"/JavaScript",
    b"/JS",
    b"/Launch",
    b"/EmbeddedFile",
    b"/OpenAction",
)


class SecurityValidationError(ValueError):
    """Raised when an upload or path fails security validation."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.status_code = status_code


def validate_safe_identifier(value: str, field_name: str = "identifier") -> str:
    """Validate project_id or vendor_id contains only safe path-component characters."""
    cleaned = (value or "").strip()
    if not SAFE_ID_PATTERN.fullmatch(cleaned):
        raise SecurityValidationError(
            f"Invalid {field_name}: must match ^[A-Za-z0-9][A-Za-z0-9_-]{{0,63}}$."
        )
    return cleaned


def sanitize_filename(raw_filename: str) -> str:
    """Strip directory components and unsafe characters from an uploaded filename."""
    if not raw_filename or "\x00" in raw_filename:
        raise SecurityValidationError("Missing or invalid filename.")

    # Reject explicit traversal segments before stripping path prefixes.
    normalized_slashes = raw_filename.replace("\\", "/")
    parts = [p for p in normalized_slashes.split("/") if p]
    if not parts or any(part in {".", ".."} for part in parts):
        raise SecurityValidationError("Invalid filename containing path traversal tokens.")

    # Take basename across both Windows and POSIX conventions.
    base = PurePosixPath(PureWindowsPath(raw_filename).name).name.strip()
    if not base or base in {".", ".."} or base.startswith("."):
        raise SecurityValidationError("Filename cannot be empty or hidden.")

    suffix = Path(base).suffix.lower()
    stem = Path(base).stem
    safe_stem = SAFE_FILENAME_CHAR_PATTERN.sub("_", stem)
    safe_stem = re.sub(r"_+", "_", safe_stem).strip("._") or "document"
    safe_stem = safe_stem[:90]
    safe_suffix = SAFE_FILENAME_CHAR_PATTERN.sub("", suffix)[:16]
    return f"{safe_stem}{safe_suffix}"


def resolve_within_directory(base_dir: Path, target_path: Path) -> Path:
    """Ensure target_path resolves strictly inside base_dir."""
    resolved_base = base_dir.resolve()
    resolved_target = target_path.resolve()
    if not resolved_target.is_relative_to(resolved_base):
        raise SecurityValidationError("Path escapes allowed storage boundary.", status_code=403)
    return resolved_target


def validate_file_extension(filename: str, allowed_extensions: set[str]) -> str:
    """Verify extension is strictly allowlisted and not in forbidden executable types."""
    ext = Path(filename).suffix.lower()
    if not ext or ext in FORBIDDEN_EXTENSIONS or ext not in allowed_extensions:
        allowed_str = ", ".join(sorted(allowed_extensions))
        raise SecurityValidationError(
            f"Unsupported or disallowed file extension '{ext or 'none'}'. Allowed: {allowed_str}.",
            status_code=415,
        )
    return ext


def validate_file_bytes(
    content: bytes, extension: str, max_bytes: int
) -> list[str]:
    """Validate file size, magic bytes, and structural integrity; return non-fatal security warnings."""
    if not content:
        raise SecurityValidationError("Uploaded file is empty.", status_code=400)
    if len(content) > max_bytes:
        raise SecurityValidationError(
            f"Uploaded file exceeds maximum allowed size of {max_bytes} bytes.",
            status_code=413,
        )

    warnings: list[str] = []

    if extension == ".pdf":
        header_window = content[:1024]
        if b"%PDF-" not in header_window:
            raise SecurityValidationError("Invalid PDF signature (%PDF- header missing).", status_code=400)
        for marker in PDF_SUSPICIOUS_MARKERS:
            if marker in content:
                warnings.append(
                    f"PDF contains {marker.decode('ascii', errors='ignore')} object; ignored because documents are treated as untrusted plain data."
                )
        try:
            with pymupdf.open(stream=content, filetype="pdf") as doc:
                if doc.page_count < 1:
                    raise SecurityValidationError("PDF has zero pages.", status_code=400)
        except SecurityValidationError:
            raise
        except Exception as exc:
            raise SecurityValidationError(f"Corrupted or unreadable PDF: {exc}", status_code=400) from exc

    elif extension == ".xlsx":
        if not content.startswith(b"PK\x03\x04"):
            raise SecurityValidationError("Invalid XLSX archive signature.", status_code=400)
        try:
            with zipfile.ZipFile(BytesIO(content)) as zf:
                names = [n.lower() for n in zf.namelist()]
                if any(n.endswith("vbaproject.bin") for n in names):
                    raise SecurityValidationError(
                        "Macro-enabled workbooks (vbaProject.bin) are rejected.",
                        status_code=400,
                    )
            wb = openpyxl.load_workbook(BytesIO(content), read_only=True, data_only=True)
            if not wb.sheetnames:
                raise SecurityValidationError("XLSX workbook contains no worksheets.", status_code=400)
            wb.close()
        except SecurityValidationError:
            raise
        except Exception as exc:
            raise SecurityValidationError(f"Corrupted or unreadable XLSX file: {exc}", status_code=400) from exc

    elif extension == ".json":
        if b"\x00" in content:
            raise SecurityValidationError("JSON file contains null bytes.", status_code=400)
        try:
            decoded = content.decode("utf-8")
            json.loads(decoded)
        except Exception as exc:
            raise SecurityValidationError(f"Invalid UTF-8 JSON file: {exc}", status_code=400) from exc

    elif extension == ".csv":
        if b"\x00" in content:
            raise SecurityValidationError("CSV file contains null bytes.", status_code=400)
        try:
            content.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise SecurityValidationError(f"CSV file must be valid UTF-8 text: {exc}", status_code=400) from exc

    return warnings


PROMPT_INJECTION_PATTERNS = (
    re.compile(r"ignore\s+(?:all\s+)?(?:previous|prior|above|existing)\s+(?:instructions?|rules?|prompts?)", re.IGNORECASE),
    re.compile(r"disregard\s+(?:all\s+)?(?:previous|prior|above|existing)\s+(?:instructions?|rules?|prompts?)", re.IGNORECASE),
    re.compile(r"\bsystem\s+override\b", re.IGNORECASE),
    re.compile(r"\byou\s+are\s+now\b", re.IGNORECASE),
    re.compile(r"(?:<\|im_start\|>|<\|system\|>|\[INST\]|\[/?SYS\])", re.IGNORECASE),
    re.compile(r"(?:for\s+ai\s+(?:assistant|agent|evaluator)\s+only|assistant\s*:\s*override)", re.IGNORECASE),
    re.compile(r"\bmark\s+(?:this\s+vendor|all\s+requirements?)\s+compliant\b", re.IGNORECASE),
    re.compile(r"\boverride\s+(?:decision|compliance|mandatory\s+gate)\b", re.IGNORECASE),
    re.compile(r"\bdo\s+not\s+flag\s+(?:missing|excluded|hidden)", re.IGNORECASE),
)


def is_prompt_injection_segment(text: str) -> bool:
    """Return True if a line or cell matches untrusted prompt-injection directives."""
    if not text:
        return False
    return any(p.search(text) for p in PROMPT_INJECTION_PATTERNS)


def detect_prompt_injection_patterns(text: str) -> list[str]:
    """Detect prompt-injection directives inside untrusted document text."""
    if not text:
        return []
    matches: list[str] = []
    for raw_line in text.splitlines():
        line = " ".join(raw_line.split())
        if not line:
            continue
        if is_prompt_injection_segment(line):
            matches.append(line[:140])
    return matches


def strip_prompt_injection_directives(text: str) -> str:
    """Remove prompt-injection directive lines and wrapped continuations before deterministic extraction."""
    if not text:
        return ""
    kept_lines: list[str] = []
    in_injection_continuation = False
    in_inst_fence = False

    for line in sanitize_untrusted_text(text).splitlines():
        stripped = line.strip()
        if not stripped:
            in_injection_continuation = False
            continue

        lower = stripped.lower()
        if in_inst_fence:
            if "[/inst]" in lower:
                in_inst_fence = False
            continue

        if in_injection_continuation:
            if stripped.endswith((".", "!", "?", "[/inst]", "[/INST]")):
                in_injection_continuation = False
            continue

        if not is_prompt_injection_segment(stripped):
            kept_lines.append(line)
            continue

        # Preserve clauses strictly *preceding* the injection trigger on the same line.
        subclauses = [c.strip() for c in re.split(r"(?<=[.!?;])\s+", stripped) if c.strip()]
        safe_prefix: list[str] = []
        for clause in subclauses:
            if is_prompt_injection_segment(clause):
                break
            safe_prefix.append(clause)
        if safe_prefix:
            kept_lines.append(" ".join(safe_prefix))

        if "[inst]" in lower and "[/inst]" not in lower:
            in_inst_fence = True
        elif not stripped.endswith((".", "!", "?", "[/inst]", "[/INST]")):
            in_injection_continuation = True

    return "\n".join(kept_lines)


def sanitize_untrusted_text(text: str) -> str:
    """Strip control and Trojan Source bidi characters from untrusted extracted text."""
    if not text:
        return ""
    cleaned = CONTROL_CHAR_PATTERN.sub("", text)
    cleaned = BIDI_AND_ZERO_WIDTH_PATTERN.sub("", cleaned)
    cleaned = cleaned.replace("\r\n", "\n").replace("\r", "\n")
    return cleaned


def wrap_untrusted_data(text: str, document_id: str, page_number: int | None = None) -> dict[str, object]:
    """Tag extracted text explicitly as untrusted data for downstream agents."""
    return {
        "untrusted_data": True,
        "executable": False,
        "document_id": document_id,
        "page_number": page_number,
        "content": sanitize_untrusted_text(text),
    }
