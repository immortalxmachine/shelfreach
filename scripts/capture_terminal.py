"""Screenshot REAL text output (pipeline run log, or any web page such as the CI run).

    python -m shelfreach.pipeline > outputs/pipeline_run.txt
    python scripts/capture_terminal.py log outputs/pipeline_run.txt docs/screenshots/06-pipeline-run.png
    python scripts/capture_terminal.py url <actions-run-url> docs/screenshots/07-ci-passing.png

The log is shown verbatim (HTML-escaped) in a terminal-style page; nothing is edited.
"""

import html
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

PAGE = """<html><body style="margin:0;background:#1a1a19">
<div style="font:13px/1.45 Consolas,'Courier New',monospace;color:#f0efec;padding:18px 22px;white-space:pre">
<span style="color:#8a8983">$ python -m shelfreach.pipeline</span>
{body}</div></body></html>"""


def shot_log(log_path: str, out: str) -> None:
    text = Path(log_path).read_text(encoding="utf-8")
    with sync_playwright() as p:
        b = p.chromium.launch()
        page = b.new_page(viewport={"width": 1000, "height": 400})
        page.set_content(PAGE.format(body=html.escape(text)))
        page.screenshot(path=out, full_page=True)
        b.close()


def shot_url(url: str, out: str) -> None:
    with sync_playwright() as p:
        b = p.chromium.launch()
        page = b.new_page(viewport={"width": 1280, "height": 800})
        page.goto(url, wait_until="networkidle")
        page.screenshot(path=out)
        b.close()


if __name__ == "__main__":
    mode, src, dst = sys.argv[1:4]
    shot_log(src, dst) if mode == "log" else shot_url(src, dst)
    print(f"saved {dst}")
