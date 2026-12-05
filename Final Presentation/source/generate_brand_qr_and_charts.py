"""Prepare original brand artwork, crisp QR codes, and Neubrutalist analytical charts."""

from pathlib import Path
import shutil
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import numpy as np
from PIL import Image, ImageDraw
import qrcode

ROOT = Path(__file__).resolve().parents[2]
OUT_BASE = Path(__file__).resolve().parents[1] / "assets"
BRAND_DIR = OUT_BASE / "original_brand_assets"
QR_DIR = OUT_BASE / "qr_codes"
CHART_DIR = OUT_BASE / "charts"
DIAG_DIR = OUT_BASE / "diagrams"
for d in (BRAND_DIR, QR_DIR, CHART_DIR, DIAG_DIR):
    d.mkdir(parents=True, exist_ok=True)


def copy_mascots_and_build_shield():
    src_chars = ROOT / "Explain Video" / "assets" / "characters"
    for name in ("bolt.png", "atlas.png", "chrono.png"):
        src = src_chars / name
        if src.exists():
            shutil.copy2(src, BRAND_DIR / name)
            # Also create soft cream-transparent cutout helper PNG if needed (originals are preserved)
    # Render crisp BrandShieldIcon PNG (512x512 RGBA via 4x supersampling)
    size = 2048
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    s = size / 28.0
    pts = [
        (14.0 * s, 2.5 * s),
        (4.5 * s, 6.4 * s),
        (4.5 * s, 12.7 * s),
        (5.4 * s, 17.5 * s),
        (7.7 * s, 21.3 * s),
        (10.6 * s, 24.0 * s),
        (14.0 * s, 25.5 * s),
        (17.4 * s, 24.0 * s),
        (20.3 * s, 21.3 * s),
        (22.6 * s, 17.5 * s),
        (23.5 * s, 12.7 * s),
        (23.5 * s, 6.4 * s),
    ]
    sh_pts = [(x + 36, y + 36) for (x, y) in pts]
    draw.polygon(sh_pts, fill=(32, 32, 32, 255))
    draw.polygon(pts, fill=(255, 204, 0, 255), outline=(32, 32, 32, 255), width=int(2.2 * s))
    chk = [(9.8 * s, 14.0 * s), (12.5 * s, 16.8 * s), (18.2 * s, 10.9 * s)]
    draw.line(chk, fill=(32, 32, 32, 255), width=int(2.7 * s), joint="curve")
    img = img.resize((512, 512), Image.Resampling.LANCZOS)
    img.save(BRAND_DIR / "amberguard_shield.png", "PNG")


def generate_qr_codes():
    links = {
        "qr_live_app.png": "https://amberguard-ai.vercel.app/",
        "qr_github.png": "https://github.com/hitanshusince2004/AmberGuard-AI",
        "qr_demo_video.png": "https://youtu.be/-bqarCwUwlQ",
        "qr_explainer_video.png": "https://youtu.be/tz4S4gMNxM8",
    }
    for fname, url in links.items():
        qr = qrcode.QRCode(
            version=None,
            error_correction=qrcode.constants.ERROR_CORRECT_H,
            box_size=12,
            border=2,
        )
        qr.add_data(url)
        qr.make(fit=True)
        img = qr.make_image(fill_color="#202020", back_color="#FFFEF8").convert("RGBA")
        # Add clean 2px Neubrutalist border
        w, h = img.size
        bordered = Image.new("RGBA", (w + 16, h + 16), (32, 32, 32, 255))
        bordered.paste(img, (8, 8))
        bordered.save(QR_DIR / fname, "PNG")


def style_ax(ax):
    ax.set_facecolor("#FFFEF8")
    for spine in ax.spines.values():
        spine.set_edgecolor("#202020")
        spine.set_linewidth(2.0)
    ax.tick_params(colors="#202020", labelsize=11)
    ax.grid(axis="x", linestyle="--", alpha=0.35, color="#9CA3AF")
    ax.set_axisbelow(True)


def generate_charts():
    plt.rcParams["font.family"] = "sans-serif"
    plt.rcParams["font.sans-serif"] = ["Segoe UI", "Arial", "DejaVu Sans"]
    plt.rcParams["text.parse_math"] = False

    # 1. Total Procurement Exposure Breakdown Chart (for Slide 2/4 & Devpost gallery)
    fig, ax = plt.subplots(figsize=(8.6, 4.4), dpi=300)
    fig.patch.set_facecolor("#FFFEF8")
    style_ax(ax)
    vendors = [
        "VND-002 Apex Power\n(DISQUALIFIED: 3 Safety Fails)",
        "VND-001 Meridian Corp.\n(ELIGIBLE AWARD CANDIDATE)",
        "VND-003 Solstice Electric\n(DISQUALIFIED: +7d Overrun)",
    ]
    base = np.array([2.390, 2.845, 3.120])
    adj = np.array([0.175, 0.000, 0.000])
    delay = np.array([0.000, 0.000, 0.140])

    y = np.arange(len(vendors))
    h = 0.50
    ax.barh(y, base, h, color=["#64748B", "#16A34A", "#94A3B8"], edgecolor="#202020", linewidth=2, label="Confirmed Base Bid")
    ax.barh(y, adj, h, left=base, color="#FFCC00", edgecolor="#202020", linewidth=2, label="Hidden Cost Adjustments (Est.)")
    ax.barh(y, delay, h, left=base + adj, color="#DC2626", edgecolor="#202020", linewidth=2, label="Target Delay Exposure (@ $20K/d)")

    totals = base + adj + delay
    notes = [
        "$2.565M Norm.\n(+$175K EXW / FAT / Warranty)",
        "$2.845M Total\n(7/7 Mandatory Pass, Day 175)",
        "$3.260M Exposure\n(+7d x $20K/d Scenario Est.)",
    ]
    for idx, (tot, note) in enumerate(zip(totals, notes)):
        ax.text(tot + 0.08, idx, note, va="center", ha="left", fontsize=9.8, fontweight="bold", color="#202020")

    ax.set_yticks(y)
    ax.set_yticklabels(vendors, fontsize=10.2, fontweight="bold")
    ax.invert_yaxis()
    ax.set_ylim(2.55, -0.55)
    ax.set_xlim(0, 5.15)
    ax.set_xticks([0, 1, 2, 3, 4])
    ax.set_xticklabels(["$0", "$1M", "$2M", "$3M", "$4M"])
    ax.set_xlabel("USD (Millions) — Switchgear Package dc-ph2-swg-2026", fontsize=10.5, fontweight="bold", color="#202020")
    ax.set_title("True Normalized Procurement Exposure vs Headline Price Trap", fontsize=12.5, fontweight="bold", color="#202020", pad=32)
    ax.legend(
        loc="lower center",
        bbox_to_anchor=(0.5, 1.01),
        ncol=3,
        frameon=True,
        facecolor="#FAF6DF",
        edgecolor="#202020",
        framealpha=1,
        fontsize=8.6,
    )
    plt.tight_layout()
    fig.savefig(CHART_DIR / "chart_exposure_breakdown.png", dpi=300)
    plt.close(fig)

    # 2. Schedule Impact Chart (Baseline vs Target Day 210 vs Vendor Finish + What-If)
    fig, ax = plt.subplots(figsize=(8.2, 4.1), dpi=300)
    fig.patch.set_facecolor("#FFFEF8")
    style_ax(ax)
    labels = [
        "Baseline CPM Schedule",
        "Meridian (VND-001, 20w DDP)",
        "Apex (VND-002, Est. 21w)",
        "Solstice (VND-003, 26w DDP)",
        "Solstice (+20d What-If Test)",
    ]
    days = [196, 175, 182, 217, 237]
    colors = ["#2563A6", "#16A34A", "#F59E0B", "#DC2626", "#991B1B"]
    y = np.arange(len(labels))
    ax.barh(y, days, 0.54, color=colors, edgecolor="#202020", linewidth=2)
    ax.axvline(210, color="#202020", linestyle="--", linewidth=2.4, zorder=4)
    ax.text(
        210,
        -0.68,
        " Target M-08 = Day 210 ",
        ha="center",
        va="center",
        fontsize=9.5,
        fontweight="bold",
        color="#202020",
        zorder=6,
        bbox=dict(boxstyle="square,pad=0.25", facecolor="#FFCC00", edgecolor="#202020", linewidth=1.6),
    )
    for idx, d in enumerate(days):
        margin = 210 - d
        tag = f"Day {d} ({'+' if margin>=0 else ''}{margin}d margin)"
        if d <= 200:
            txt_col = "#FFFEF8" if idx in (0, 1) else "#202020"
            ax.text(d - 5, idx, tag, va="center", ha="right", fontsize=9.8, fontweight="bold", color=txt_col)
        else:
            ax.text(d + 4, idx, tag, va="center", ha="left", fontsize=9.8, fontweight="bold", color="#202020")
    ax.set_yticks(y)
    ax.set_yticklabels(labels, fontsize=10.0, fontweight="bold")
    ax.invert_yaxis()
    ax.set_ylim(4.55, -1.05)
    ax.set_xlim(0, 340)
    ax.set_xticks([0, 50, 100, 150, 200, 250, 300])
    ax.set_xlabel("Calendar Days from Notice to Proceed (NTP = Day 0)", fontsize=10.5, fontweight="bold", color="#202020")
    ax.set_title("NetworkX CPM Substation Energization Forecast vs Day 210 Target", fontsize=12.0, fontweight="bold", color="#202020", pad=12)
    plt.tight_layout()
    fig.savefig(CHART_DIR / "chart_schedule_timeline.png", dpi=300)
    plt.close(fig)

    # 3. Benchmark & Ablation Chart (Slide 9)
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.6, 4.15), dpi=300)
    fig.patch.set_facecolor("#FFFEF8")
    style_ax(ax1)
    style_ax(ax2)

    # Left: Paired Ablation & Held-out Accuracy
    metrics = [
        "Paired Naive Baseline\n(N=9 Quote Cases)",
        "AmberGuard Paired\n(N=9 Quote Cases)",
        "AmberGuard Decision\n(N=11 Full Suite)",
        "Verified Citations\n(171 / 171 BBoxes)",
    ]
    vals = [11.11, 100.0, 100.0, 100.0]
    m_cols = ["#DC2626", "#FFCC00", "#16A34A", "#2563A6"]
    yy = np.arange(len(metrics))
    ax1.barh(yy, vals, 0.52, color=m_cols, edgecolor="#202020", linewidth=2)
    for idx, v in enumerate(vals):
        lbl = f"{v:.1f}% (1/9)" if idx == 0 else ("100% (9/9)" if idx == 1 else ("100% (11/11)" if idx == 2 else "100% (171/171)"))
        ax1.text(v + 3.5, idx, lbl, va="center", ha="left", fontsize=9.5, fontweight="bold", color="#202020")
    ax1.set_yticks(yy)
    ax1.set_yticklabels(metrics, fontsize=9.3, fontweight="bold")
    ax1.invert_yaxis()
    ax1.set_xlim(0, 175)
    ax1.set_xticks([0, 25, 50, 75, 100])
    ax1.set_xlabel("Synthetic Held-Out Accuracy (%)", fontsize=10, fontweight="bold")
    ax1.set_title("Paired Ablation & Citation Proof", fontsize=11.5, fontweight="bold", pad=10)

    # Right: Median Execution Latency (ms)
    ops = [
        "Full 3-Agent Workflow (n=21)",
        "Doc Ingestion PDF/XLSX (n=102)",
        "Chrono Schedule CPM (n=15)",
        "Bolt Bid Agent (n=20)",
        "MCP Stdio Schedule (n=6)",
        "Atlas Tech Agent (n=17)",
        "Decision Engine (n=10)",
        "MCP Cite Verify (n=6)",
    ]
    ms = [530.91, 240.97, 168.30, 118.37, 117.69, 102.45, 47.41, 23.48]
    o_cols = ["#202020", "#64748B", "#F97316", "#FFCC00", "#EA580C", "#2563A6", "#16A34A", "#0D9488"]
    yo = np.arange(len(ops))
    ax2.barh(yo, ms, 0.58, color=o_cols, edgecolor="#202020", linewidth=1.8)
    for idx, m in enumerate(ms):
        ax2.text(m + 12, idx, f"{m:.1f} ms", va="center", ha="left", fontsize=9.2, fontweight="bold", color="#202020")
    ax2.set_yticks(yo)
    ax2.set_yticklabels(ops, fontsize=9.0, fontweight="bold")
    ax2.invert_yaxis()
    ax2.set_xlim(0, 710)
    ax2.set_xticks([0, 200, 400, 600])
    ax2.set_xlabel("Median Execution Latency (ms, Offline Mode)", fontsize=10, fontweight="bold")
    ax2.set_title("Sub-Second Agent & MCP Latencies", fontsize=11.5, fontweight="bold", pad=10)

    plt.tight_layout()
    fig.savefig(CHART_DIR / "chart_benchmarks_and_latency.png", dpi=300)
    plt.close(fig)


if __name__ == "__main__":
    copy_mascots_and_build_shield()
    generate_qr_codes()
    generate_charts()
    print("Generated brand assets, QR codes, and charts cleanly.")
