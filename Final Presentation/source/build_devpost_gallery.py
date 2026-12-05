"""Generate 10 high-resolution Devpost 3:2 (1800x1200, <5 MB) gallery images from genuine captures & charts."""

from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

BASE_DIR = Path(__file__).resolve().parents[1]
ASSETS = BASE_DIR / "assets"
SHOTS = ASSETS / "genuine_screenshots"
FALLBACK_SHOTS = BASE_DIR.parent / "Final Demo" / "evidence" / "screenshots"
BRAND = ASSETS / "original_brand_assets"
CHARTS = ASSETS / "charts"
OUT_DIR = BASE_DIR / "devpost_gallery"
OUT_DIR.mkdir(parents=True, exist_ok=True)

W, H = 1800, 1200
CREAM = (250, 246, 223)
WHITE = (255, 254, 248)
PANEL = (243, 238, 210)
INK = (32, 32, 32)
MUTED = (75, 85, 99)
YELLOW = (255, 204, 0)
YELLOW_SOFT = (254, 243, 199)
BLUE = (37, 99, 166)
BLUE_SOFT = (219, 234, 254)
ORANGE = (249, 115, 22)
ORANGE_SOFT = (255, 237, 213)
GREEN = (22, 163, 74)
GREEN_SOFT = (220, 252, 231)
RED = (220, 38, 38)
RED_SOFT = (254, 226, 226)

FONT_BOLD = r"C:\Windows\Fonts\segoeuib.ttf"
FONT_BLK = r"C:\Windows\Fonts\seguibl.ttf"
FONT_REG = r"C:\Windows\Fonts\segoeui.ttf"
FONT_MONO = r"C:\Windows\Fonts\consolab.ttf"


def get_font(path, size):
    try:
        return ImageFont.truetype(path, size)
    except Exception:
        return ImageFont.load_default()


def resolve_shot(primary, fallback=None):
    p = SHOTS / primary
    if p.exists():
        return p
    if fallback:
        fp = FALLBACK_SHOTS / fallback
        if fp.exists():
            return fp
    raise FileNotFoundError(f"Missing screenshot: {primary}")


def nb_box(draw, x, y, w, h, fill=WHITE, border=4, shadow=8):
    if shadow:
        draw.rectangle([x + shadow, y + shadow, x + w + shadow, y + h + shadow], fill=INK)
    draw.rectangle([x, y, x + w, y + h], fill=fill, outline=INK, width=border)


def paste_fit(canvas, draw, img_path, x, y, max_w, max_h, framed=True):
    im = Image.open(img_path).convert("RGBA")
    pw, ph = im.size
    scale = min(max_w / pw, max_h / ph)
    nw, nh = int(pw * scale), int(ph * scale)
    dx = x + (max_w - nw) // 2
    dy = y + (max_h - nh) // 2
    if framed:
        nb_box(draw, dx - 4, dy - 4, nw + 8, nh + 8, fill=WHITE, border=4, shadow=8)
    resized = im.resize((nw, nh), Image.Resampling.LANCZOS)
    canvas.paste(resized, (dx, dy), resized)
    return dx, dy, nw, nh


def header_footer(canvas, draw, idx, kicker, title, accent=YELLOW):
    # Top bar
    draw.rectangle([50, 36, 66, 130], fill=accent, outline=INK, width=3)
    draw.text((84, 34), kicker.upper(), font=get_font(FONT_MONO, 22), fill=MUTED)
    draw.text((84, 64), title, font=get_font(FONT_BLK, 44), fill=INK)
    paste_fit(canvas, draw, BRAND / "amberguard_shield.png", W - 135, 36, 84, 84, framed=False)
    draw.rectangle([50, 146, W - 50, 150], fill=INK)
    # Footer
    draw.rectangle([50, H - 72, W - 50, H - 69], fill=INK)
    draw.text(
        (50, H - 54),
        "AmberGuard AI  •  Kaya AI Grand Challenge 2026 (Track 03: Vertical Agents)  •  https://amberguard-ai.vercel.app/",
        font=get_font(FONT_BOLD, 21),
        fill=MUTED,
    )
    nb_box(draw, W - 210, H - 58, 160, 40, fill=accent, border=3, shadow=0)
    draw.text((W - 188, H - 49), f"{idx:02d} / 10", font=get_font(FONT_MONO, 22), fill=INK)


def save_gallery(canvas, filename):
    out = OUT_DIR / filename
    canvas.convert("RGB").save(out, "PNG", optimize=True)
    mb = out.stat().st_size / (1024 * 1024)
    assert mb < 5.0, f"{filename} exceeded 5MB: {mb:.2f}MB"
    print(f"Saved {filename} ({W}x{H}, {mb:.2f} MB)")


def make_single_showcase(idx, filename, kicker, title, accent, shot_primary, shot_fallback, banner_bg, banner_title, banner_bullets):
    canvas = Image.new("RGBA", (W, H), CREAM)
    draw = ImageDraw.Draw(canvas)
    header_footer(canvas, draw, idx, kicker, title, accent)
    paste_fit(canvas, draw, resolve_shot(shot_primary, shot_fallback), 50, 174, 1700, 795, framed=True)
    nb_box(draw, 50, 988, 1700, 122, fill=banner_bg, border=4, shadow=8)
    draw.text((74, 1002), banner_title, font=get_font(FONT_BLK, 24), fill=INK)
    draw.text((74, 1038), banner_bullets, font=get_font(FONT_BOLD, 21), fill=INK)
    save_gallery(canvas, filename)


def main():
    # 01: Hero Cover
    c = Image.new("RGBA", (W, H), CREAM)
    d = ImageDraw.Draw(c)
    header_footer(c, d, 1, "Kaya AI Grand Challenge 2026 • Track 03: Vertical Agents", "AmberGuard AI — Meet Your Smartest Construction Crew.", YELLOW)
    paste_fit(c, d, resolve_shot("01_live_landing_hero.png", "01_landing_hero.png"), 50, 174, 1140, 740, framed=True)
    nb_box(d, 1220, 174, 530, 740, fill=PANEL, border=4, shadow=8)
    d.text((1248, 198), "SPECIALIST AGENT CREW", font=get_font(FONT_MONO, 22), fill=INK)
    mascots = [
        ("bolt.png", "BOLT (BID-01)", "Commercial & Landed Cost", YELLOW_SOFT),
        ("atlas.png", "ATLAS (TEC-02)", "Mandatory Tech Compliance", BLUE_SOFT),
        ("chrono.png", "CHRONO (SCH-03)", "NetworkX CPM Schedule Risk", ORANGE_SOFT),
    ]
    for i, (mf, mn, ms, mbg) in enumerate(mascots):
        my = 242 + i * 218
        nb_box(d, 1246, my, 478, 196, fill=mbg, border=3, shadow=6)
        paste_fit(c, d, BRAND / mf, 1260, my + 16, 150, 164, framed=False)
        d.text((1428, my + 48), mn, font=get_font(FONT_BLK, 25), fill=INK)
        d.text((1428, my + 90), ms, font=get_font(FONT_BOLD, 19), fill=MUTED)
    nb_box(d, 50, 940, 1700, 166, fill=YELLOW, border=4, shadow=8)
    d.text((78, 962), "Three specialist agents. One evidence-backed procurement decision.", font=get_font(FONT_BLK, 36), fill=INK)
    d.text(
        (78, 1022),
        "9/9 vs 1/9 Paired Ablation  •  11/11 Decision Suite  •  171/171 PDF Bounding-Box Citations  •  530.91 ms Median Workflow  •  11 FastMCP Tools",
        font=get_font(FONT_BOLD, 23),
        fill=INK,
    )
    save_gallery(c, "01_Hero_Cover.png")

    # 02: Overview Dashboard
    make_single_showcase(
        2, "02_Overview_Dashboard.png", "Executive Control Room", "Live Workspace Overview & Switchgear Evaluation (dc-ph2-swg-2026)",
        YELLOW, "03_live_overview_kpis.png", "05_overview_kpis_populated.png", GREEN_SOFT,
        "OUTCOME: MERIDIAN SWITCHGEAR (VND-001) RANK #1 AWARD CANDIDATE — USD 2,845,000 DDP (DAY 175 FINISH)",
        "1 / 3 Vendors Eligible (Apex & Solstice blocked by safety/schedule gates)  •  94% Evidence Completeness Confidence  •  Pending Human Review",
    )

    # 03: Agent Crew Explorer
    make_single_showcase(
        3, "03_Agent_Crew.png", "Interactive Character Crew", "Meet Bolt, Atlas & Chrono — Live Role Specialization",
        BLUE, "02_live_agent_explorer.png", "02_agent_crew_explorer.png", BLUE_SOFT,
        "THREE COORDINATED VERTICAL AGENTS REPLACING BRITTLE SINGLE-PASS PROMPTS",
        "Each specialist owns structured domain math: Bolt normalizes BOQs, Atlas enforces unit conversions & locks, Chrono solves NetworkX CPM DAGs.",
    )

    # 04: Bolt Bid Intelligence (Split screenshot + chart)
    c = Image.new("RGBA", (W, H), CREAM)
    d = ImageDraw.Draw(c)
    header_footer(c, d, 4, "Bolt • Commercial & Cost Auditor (BID-01)", "Normalized Landed Cost & Hidden Scope Exposure", YELLOW)
    paste_fit(c, d, resolve_shot("05_live_bid_summary.png", "07_bid_normalized_cost.png"), 50, 174, 830, 560, framed=True)
    paste_fit(c, d, CHARTS / "chart_exposure_breakdown.png", 905, 174, 845, 560, framed=True)
    nb_box(d, 50, 760, 1700, 344, fill=YELLOW_SOFT, border=4, shadow=8)
    d.text((80, 782), "WHY APEX ($2.39M EXW) IS A PRICE TRAP — CONFIRMED VS. ESTIMATED VS. UNKNOWN", font=get_font(FONT_BLK, 28), fill=INK)
    d.text(
        (80, 836),
        "• Confirmed Base: Exact PDF/XLSX BOQ lines grounded to page coordinates.\n"
        "• Estimated Adjustments: +$175,000 uncovered on Apex (+$68K EXW freight, +$45K excluded FAT lab, +$62K warranty contradiction).\n"
        "• Unknown Never Treated as $0: Unpriced items stay explicitly flagged for human review; optional adders ($38.5K thermal sensors) isolated.\n"
        "• Benchmark Proof: 29/29 Bid Fields (100%), 36/36 BOQ Match (100%), 4/4 Hidden Costs (F1 = 1.0: TP=4, FP=0, FN=0).",
        font=get_font(FONT_BOLD, 22),
        fill=INK,
        spacing=12,
    )
    save_gallery(c, "04_Bolt_Bid_Intelligence.png")

    # 05: Atlas Technical Compliance
    make_single_showcase(
        5, "05_Atlas_Technical_Compliance.png", "Atlas • Technical Compliance Agent (TEC-02)", "Deterministic Spec Verification & Non-Overridable Safety Locks",
        BLUE, "09_live_tech_failed_gates.png", "12_technical_failed_gates.png", RED_SOFT,
        "NON-OVERRIDABLE MANDATORY SAFETY GATES: price_override_blocked = true",
        "Apex fails 31.5 kA < 40 kA, Type 2A != Type 2B, Aluminum != Copper (+ 1 MISSING kAIC). Meridian passes 7/7; 63/63 held-out checks (100%).",
    )

    # 06: Chrono Schedule Risk (DAG + Chart)
    c = Image.new("RGBA", (W, H), CREAM)
    d = ImageDraw.Draw(c)
    header_footer(c, d, 6, "Chrono • Schedule Risk Engine (SCH-03)", "NetworkX Critical-Path DAG (T-01..T-12) & Delay Exposure Modeling", ORANGE)
    paste_fit(c, d, resolve_shot("12_live_schedule_dag.png", "15_schedule_critical_path_dag.png"), 50, 174, 830, 560, framed=True)
    paste_fit(c, d, CHARTS / "chart_schedule_timeline.png", 905, 174, 845, 560, framed=True)
    nb_box(d, 50, 760, 1700, 344, fill=ORANGE_SOFT, border=4, shadow=8)
    d.text((80, 782), "EXACT CRITICAL-PATH FLOAT ABSORPTION VS. DAY 210 TARGET ENERGIZATION (M-08)", font=get_font(FONT_BLK, 28), fill=INK)
    d.text(
        (80, 836),
        "• Baseline CPM Finish: Day 196 (+14d buffer before Target Day 210). Meridian (20w DDP) improves finish to Day 175 (+35d margin, $0 overrun).\n"
        "• Apex (18w EXW + 3w est. transit = Day 147 arrival): Marked ESTIMATED with human review flags -> Day 182 finish (+28d margin).\n"
        "• Solstice (26w DDP): Slips finish to Day 217 (+7d target overrun, -7d float, CRITICAL -> $140,000 @ $20K/d = $3.260M total exposure).\n"
        "• Live +20d What-If Tested -> Day 237 ($540K scenario). Cyclic/invalid DAGs deterministically rejected (EV-19).",
        font=get_font(FONT_BOLD, 21),
        fill=INK,
        spacing=12,
    )
    save_gallery(c, "06_Chrono_Schedule_Risk.png")

    # 07: Evidence Citation Drawer
    make_single_showcase(
        7, "07_Evidence_Citation_Verification.png", "Source Provenance & Zero-Hallucination Grounding", "Slide-Over PDF/XLSX EvidenceDrawer with Live Bounding-Box Audit",
        YELLOW, "07_live_evidence_drawer.png", "10_evidence_drawer_verified.png", GREEN_SOFT,
        "171 / 171 HELD-OUT CITATIONS VERIFIED AGAINST SOURCE COORDINATES & SHA-256 HASHES",
        "Every extracted cost, technical rating, and schedule date maps to verbatim document text, page number, and exact pdfplumber/openpyxl coordinates.",
    )

    # 08: Decision Matrix & Human Review
    c = Image.new("RGBA", (W, H), CREAM)
    d = ImageDraw.Draw(c)
    header_footer(c, d, 8, "Unified Decision Engine & Governance", "Cross-Agent Synthesis, Staleness Protection & Human Review Locks", GREEN)
    paste_fit(c, d, resolve_shot("14_live_decision_matrix.png", "18_decision_matrix_ranked.png"), 50, 174, 835, 620, framed=True)
    paste_fit(c, d, resolve_shot("15_live_human_review.png", "20_human_review_locked_alert.png"), 915, 174, 835, 620, framed=True)
    nb_box(d, 50, 822, 1700, 284, fill=WHITE, border=4, shadow=8)
    d.text((80, 842), "RESPONSIBLE ENTERPRISE WORKFLOW: SAFE AUTONOMY WITH HUMAN-IN-THE-LOOP LOCKS", font=get_font(FONT_BLK, 27), fill=INK)
    d.text(
        (80, 892),
        "• Conditional Award Recommendation: Meridian ranked #1 ($2,845,000) pending buyer sign-off — never premature autonomous PO execution.\n"
        "• SHA-256 Staleness Guard (EV-17) & Graceful Partial Mode (EV-18): Re-runs invalidate stale snapshots; missing schedules degrade safely.\n"
        "• Immutable Audit Ledger & Prompt-Injection Immunity: 9 SQLite tables track every event; 0/24 held-out injections succeeded (EV-20).",
        font=get_font(FONT_BOLD, 22),
        fill=INK,
        spacing=12,
    )
    save_gallery(c, "08_Decision_Matrix_Human_Review.png")

    # 09: FastMCP & Audit Trail
    c = Image.new("RGBA", (W, H), CREAM)
    d = ImageDraw.Draw(c)
    header_footer(c, d, 9, "Interoperability & Provenance", "11 FastMCP Stdio Tools & Immutable Document Versioning Audit Trail", BLUE)
    paste_fit(c, d, resolve_shot("17_live_mcp_registry.png", "24_mcp_registry_schema.png"), 50, 174, 835, 620, framed=True)
    paste_fit(c, d, resolve_shot("16_live_audit_trail.png", "21_audit_trail_history.png"), 915, 174, 835, 620, framed=True)
    nb_box(d, 50, 822, 1700, 284, fill=BLUE_SOFT, border=4, shadow=8)
    d.text((80, 842), "STANDARDIZED MCP TOOL EXPOSURE + CHRONOLOGICAL REVISION PROVENANCE", font=get_font(FONT_BLK, 27), fill=INK)
    d.text(
        (80, 892),
        "• FastMCP Stdio Server: 11 registered tools (5 canonical: bid, technical, schedule, decision, evidence); 32 logged calls (18.5-117.7 ms median).\n"
        "• Strict JSON Parameter Schemas & 2 Gracefully Trapped Negative Error Tests; cold list_tools verified at 871.32 ms.\n"
        "• Revision Tracking: SHA-256 checksums link v1/v2 vendor revisions cleanly into the 9-table SQLite audit_logs ledger.",
        font=get_font(FONT_BOLD, 22),
        fill=INK,
        spacing=12,
    )
    save_gallery(c, "09_MCP_Audit_Trail.png")

    # 10: Technical Achievements & Honest AI Disclosure
    c = Image.new("RGBA", (W, H), CREAM)
    d = ImageDraw.Draw(c)
    header_footer(c, d, 10, "Verified Engineering & Benchmarks", "Reproducible Test Suites, Paired Ablation & Transparent AI Disclosure", GREEN)
    paste_fit(c, d, CHARTS / "chart_benchmarks_and_latency.png", 50, 174, 1700, 620, framed=True)
    nb_box(d, 50, 818, 1700, 288, fill=PANEL, border=4, shadow=8)
    d.text((80, 838), "VERIFIED BENCHMARK SUMMARY (100% SYNTHETIC DATASET • DETERMINISTIC OFFLINE MODE)", font=get_font(FONT_BLK, 27), fill=INK)
    d.text(
        (80, 888),
        "• Tests: 53/53 backend pytest (47.25s) + 8/8 UI regression tests (780ms) + Vite build (55 modules, 1.32s).\n"
        "• Held-Out Evaluation (24 cases): 29/29 Bid fields, 36/36 BOQ, 4/4 Hidden cost F1=1.0, 63/63 Tech checks, 11/11 Decision, 171/171 BBox citations.\n"
        "• Ablation & Latency: Paired AmberGuard 9/9 vs Naive 1/9 (offline ablation; live cloud LLM = NOT_EXECUTED). Workflow median: 530.91 ms (38.48 MB RAM).\n"
        "• Strict Disclosure: Public Demo runs deterministic_structural ($0.00, 0 tokens). gpt-4o-mini fallback is guarded in code; Gemini/Anthropic unwired.",
        font=get_font(FONT_BOLD, 21),
        fill=INK,
        spacing=10,
    )
    save_gallery(c, "10_Technical_Achievements.png")


if __name__ == "__main__":
    main()
