"""Capture genuine, crisp high-DPI screenshots of the live deployed AmberGuard AI app."""

from pathlib import Path
import json
import time
from playwright.sync_api import sync_playwright

LIVE_URL = "https://amberguard-ai.vercel.app/"
OUT_DIR = Path(__file__).resolve().parents[1] / "assets" / "genuine_screenshots"
OUT_DIR.mkdir(parents=True, exist_ok=True)


def dismiss_toasts(page):
    page.evaluate(
        """() => {
            document.querySelectorAll('[role="status"], [class*="fixed"][class*="bottom-"]').forEach(el => {
                el.style.display = 'none';
            });
        }"""
    )


def main():
    meta = {"source_url": LIVE_URL, "captured_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "shots": []}
    with sync_playwright() as p:
        browser = p.chromium.launch(
            executable_path=r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            headless=True,
            args=["--no-sandbox", "--disable-gpu"],
        )
        context = browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=2)
        page = context.new_page()

        def snap(filename, label, scroll_y=0):
            if scroll_y:
                page.evaluate(f"window.scrollTo(0, {scroll_y})")
                page.wait_for_timeout(350)
            else:
                page.evaluate("window.scrollTo(0, 0)")
                page.wait_for_timeout(250)
            dismiss_toasts(page)
            page.wait_for_timeout(150)
            path = OUT_DIR / filename
            page.screenshot(path=str(path), full_page=False)
            meta["shots"].append({"filename": filename, "label": label, "url": page.url, "scroll_y": scroll_y})
            print(f"Captured {filename}: {label} ({page.url})", flush=True)

        # 1. Landing Hero + Agent Explorer
        page.goto(LIVE_URL, wait_until="networkidle", timeout=60000)
        page.wait_for_timeout(1200)
        snap("01_live_landing_hero.png", "Live Vercel Landing Hero (Bolt, Atlas, Chrono Standby/Live)")
        snap("02_live_agent_explorer.png", "Interactive Specialist Character Explorer", scroll_y=640)

        # 2. Launch Workspace -> Overview
        page.get_by_role("button", name="Launch Workspace").first.click()
        page.wait_for_timeout(1800)

        # Load sample switchgear data if needed
        load_btn = page.get_by_role("button", name="Load Sample Switchgear Data")
        if load_btn.count() > 0:
            load_btn.first.click()
            page.wait_for_timeout(3500)

        # Enter 20000 in DELAY $/D input in header
        delay_input = page.locator("input[placeholder*='DELAY'], input[placeholder*='Optional']").first
        if delay_input.count() > 0:
            delay_input.fill("20000")
            page.wait_for_timeout(200)

        run_btn = page.get_by_role("button", name="Run Complete Analysis").first
        if run_btn.count() > 0:
            run_btn.click()
            try:
                page.locator("text=Running Pipeline...").first.wait_for(state="hidden", timeout=45000)
            except Exception:
                page.wait_for_timeout(6000)
            try:
                page.locator("text=USD 2,845,000").first.wait_for(state="visible", timeout=15000)
            except Exception:
                pass
            page.wait_for_timeout(1000)

        snap("03_live_overview_kpis.png", "Executive Procurement Overview KPIs & Agent Pipeline")
        snap("04_live_overview_charts.png", "Executive Overview Cost & Schedule Comparison Charts", scroll_y=680)

        def nav_to(label):
            page.locator(f"nav[aria-label='Primary sidebar navigation'] a:has-text('{label}')").first.click()
            page.wait_for_timeout(1500)

        # 3. Bid Intelligence + EvidenceDrawer
        nav_to("Bid Intelligence")
        snap("05_live_bid_summary.png", "Bolt Bid Intelligence Normalized Landed Cost")
        snap("06_live_bid_exclusions.png", "Bolt Hidden Commercial Exclusions & Conflicts", scroll_y=620)

        # Click citation pill to open EvidenceDrawer
        source_pill = page.locator("button:has-text('Source p.')").first
        if source_pill.count() > 0:
            source_pill.click()
            page.wait_for_timeout(1500)
            verify_btn = page.get_by_role("button", name="Verify Against Source")
            if verify_btn.count() > 0:
                verify_btn.click()
                page.wait_for_timeout(1500)
            snap("07_live_evidence_drawer.png", "Slide-over Source Evidence Inspector with Verified BBox", scroll_y=620)
            # Close drawer cleanly using exact aria-label="Close panel"
            close_panel = page.locator("button[aria-label='Close panel']")
            if close_panel.count() > 0:
                close_panel.first.click()
            else:
                page.keyboard.press("Escape")
            page.locator("button[aria-label='Close panel']").wait_for(state="hidden", timeout=5000)
            page.wait_for_timeout(400)

        # 4. Technical Compliance
        nav_to("Technical Compliance")
        snap("08_live_tech_summary.png", "Atlas Technical Compliance Vendor Cards & Gates")
        failed_tab = page.get_by_role("button", name="Failed")
        if failed_tab.count() > 0:
            failed_tab.first.click()
            page.wait_for_timeout(400)
        snap("09_live_tech_failed_gates.png", "Atlas Mandatory Failed Gates & Missing Spec Audit", scroll_y=400)

        # 5. Schedule Risk & What-If (+20d) & Critical Path DAG
        nav_to("Schedule Risk")
        snap("10_live_schedule_baseline.png", "Chrono Schedule Risk Baseline & Vendor Forecast")

        # Trigger +20d What-If at $20,000/day
        slider = page.locator("input[type='range']").first
        if slider.count() > 0:
            slider.fill("20")
            page.wait_for_timeout(300)
            sim_btn = page.locator("button:has-text('Simulate What-If')").first
            if sim_btn.count() > 0:
                sim_btn.click()
                page.wait_for_timeout(3000)
        snap("11_live_schedule_whatif.png", "Chrono Interactive What-If (+20d @ $20K/d) Simulation")
        snap("12_live_schedule_dag.png", "Chrono NetworkX Critical Path DAG (T-01..T-12)", scroll_y=1340)

        # 6. Decision Intelligence
        nav_to("Decision Intelligence")
        snap("13_live_decision_top.png", "Unified Decision Engine Conditional Recommendation")
        details_btn = page.get_by_role("button", name="Details")
        if details_btn.count() > 1:
            details_btn.nth(1).click()
            page.wait_for_timeout(400)
        snap("14_live_decision_matrix.png", "Decision Matrix Expanded with Low-Price Override Lock", scroll_y=430)

        # 7. Human Review (Read-Only Capture)
        nav_to("Human Review")
        snap("15_live_human_review.png", "Human Review Mandatory Safety Locks & Open Queue", scroll_y=360)

        # 8. Audit Trail
        nav_to("Audit Trail")
        snap("16_live_audit_trail.png", "Document Versioning & Chronological Audit Trail", scroll_y=260)

        # 9. MCP Integration
        nav_to("MCP Integration")
        page.wait_for_timeout(1500)
        inspect_btn = page.get_by_role("button", name="Inspect Schema")
        if inspect_btn.count() > 2:
            inspect_btn.nth(2).click()
            page.wait_for_timeout(400)
        snap("17_live_mcp_registry.png", "FastMCP 11-Tool Registry & Live JSON Parameter Schema")

        browser.close()

    with open(OUT_DIR / "capture_manifest.json", "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2)
    print(f"Done. Captured {len(meta['shots'])} screenshots.")


if __name__ == "__main__":
    main()
