"""Export AmberGuard_AI_Final_Pitch_Deck.pptx -> PDF via PowerPoint COM (slides only, no notes pages),
render Slide_01..Slide_10 PNG previews via PyMuPDF, and create All_Slides_Contact_Sheet.png.
"""

from pathlib import Path
import time
import fitz  # PyMuPDF
from PIL import Image, ImageDraw
import subprocess

BASE_DIR = Path(__file__).resolve().parents[1]
PPTX_PATH = BASE_DIR / "output" / "AmberGuard_AI_Final_Pitch_Deck.pptx"
PDF_PATH = BASE_DIR / "output" / "AmberGuard_AI_Final_Pitch_Deck.pdf"
PREV_DIR = BASE_DIR / "previews"
PREV_DIR.mkdir(parents=True, exist_ok=True)


def export_pdf_via_powerpoint():
    if PDF_PATH.exists():
        PDF_PATH.unlink()
    ps = (
        f"$ppt = New-Object -ComObject PowerPoint.Application; "
        f"$pres = $ppt.Presentations.Open('{str(PPTX_PATH)}', $true, $false, $false); "
        f"$pres.SaveAs('{str(PDF_PATH)}', 32); "
        f"$pres.Close(); "
        f"$ppt.Quit(); "
        f"[System.Runtime.InteropServices.Marshal]::ReleaseComObject($ppt) | Out-Null"
    )
    res = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True, check=True)
    if res.stdout.strip():
        print(res.stdout.strip())
    assert PDF_PATH.exists(), f"PDF not generated at {PDF_PATH}"


def render_previews_and_contact_sheet():
    doc = fitz.open(str(PDF_PATH))
    page_count = len(doc)
    assert page_count == 10, f"Expected exactly 10 PDF pages (no notes pages!), got {page_count}"

    thumbs = []
    for idx, page in enumerate(doc, start=1):
        mat = fitz.Matrix(2.0, 2.0)  # 1920 x 1080 crisp preview
        pix = page.get_pixmap(matrix=mat, alpha=False)
        out_png = PREV_DIR / f"Slide_{idx:02d}.png"
        pix.save(str(out_png))
        thumbs.append(Image.open(out_png).convert("RGB"))
        print(f"Rendered {out_png.name}: {pix.width}x{pix.height}")

    # Build 2 columns x 5 rows contact sheet
    tw, th = 720, 405
    pad = 24
    cols, rows = 2, 5
    sheet_w = cols * tw + (cols + 1) * pad
    sheet_h = rows * th + (rows + 1) * pad
    sheet = Image.new("RGB", (sheet_w, sheet_h), (250, 246, 223))
    draw = ImageDraw.Draw(sheet)

    for idx, im in enumerate(thumbs):
        r = idx // cols
        c = idx % cols
        x = pad + c * (tw + pad)
        y = pad + r * (th + pad)
        resized = im.resize((tw, th), Image.Resampling.LANCZOS)
        # Neubrutalist offset shadow + border
        draw.rectangle([x + 6, y + 6, x + tw + 6, y + th + 6], fill=(32, 32, 32))
        sheet.paste(resized, (x, y))
        draw.rectangle([x, y, x + tw, y + th], outline=(32, 32, 32), width=3)

    cs_path = PREV_DIR / "All_Slides_Contact_Sheet.png"
    sheet.save(cs_path, "PNG", optimize=True)
    pdf_mb = PDF_PATH.stat().st_size / (1024 * 1024)
    pptx_mb = PPTX_PATH.stat().st_size / (1024 * 1024)
    print(f"PDF Pages: {page_count} | PDF Size: {pdf_mb:.2f} MB | PPTX Size: {pptx_mb:.2f} MB")
    print(f"Saved contact sheet: {cs_path}")


if __name__ == "__main__":
    export_pdf_via_powerpoint()
    time.sleep(0.5)
    render_previews_and_contact_sheet()
