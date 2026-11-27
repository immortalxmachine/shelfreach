"""Capture REAL screenshots and a demo video of the running Streamlit app.

Prereq: streamlit run app/streamlit_app.py --server.port 8570   (in another terminal)
Usage:  python scripts/capture_screenshots.py
Then:   ffmpeg converts docs/screenshots/_video/*.webm -> docs/screenshots/demo.gif (see README)
"""

from pathlib import Path

from playwright.sync_api import sync_playwright

URL = "http://localhost:8570"
OUT = Path(__file__).resolve().parent.parent / "docs" / "screenshots"
PAGES = [
    ("Territory overview", "01-territory.png"),
    ("Distributor scorecard", "02-distributors.png"),
    ("Beat compliance", "03-beat-compliance.png"),
    ("Route map", "04-route-map.png"),
    ("SKU performance", "05-sku-performance.png"),
]


def open_report(page, label: str, wait_ms: int) -> None:
    page.get_by_text(label, exact=True).first.click()
    page.wait_for_timeout(wait_ms)
    page.wait_for_selector("text=Running", state="detached", timeout=60000)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch()
        # 1) Still screenshots
        page = browser.new_page(viewport={"width": 1440, "height": 900}, device_scale_factor=1)
        page.goto(URL)
        page.wait_for_selector("text=Territory overview", timeout=60000)
        page.wait_for_timeout(5000)
        for label, name in PAGES:
            open_report(page, label, 6000 if label == "Route map" else 3500)
            page.screenshot(path=str(OUT / name))
            print(f"saved {name}")
        page.close()

        # 2) Short demo video of the flow
        ctx = browser.new_context(
            viewport={"width": 1280, "height": 760},
            record_video_dir=str(OUT / "_video"),
            record_video_size={"width": 1280, "height": 760},
        )
        page = ctx.new_page()
        page.goto(URL)
        page.wait_for_selector("text=Territory overview", timeout=60000)
        page.wait_for_timeout(3500)
        for label in ["Distributor scorecard", "Beat compliance", "Route map"]:
            open_report(page, label, 3000)
        page.mouse.wheel(0, 400)
        page.wait_for_timeout(2500)
        ctx.close()  # finalises the .webm
        browser.close()


if __name__ == "__main__":
    main()
