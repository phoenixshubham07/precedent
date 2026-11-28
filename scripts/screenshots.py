"""Regenerate the README screenshots from a running server.

    precedent serve --port 8000          # with models, for the verified rewrite
    python scripts/screenshots.py http://localhost:8000 docs/img

Needs Playwright with Chromium (pip install -e ".[e2e]"). Every capture waits for real
content, so a screenshot never shows a loading state.
"""

from __future__ import annotations

import sys
from pathlib import Path

from playwright.sync_api import Page, sync_playwright

WIDTH, HEIGHT = 1440, 1000


def value_is(page: Page, text: str, timeout: float = 30_000) -> None:
    page.wait_for_function(
        "t => document.querySelector('#answer .value')?.textContent === t",
        arg=text,
        timeout=timeout,
    )


def main(base: str, out: Path, rewrite: bool = True) -> None:
    out.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": WIDTH, "height": HEIGHT}, color_scheme="light")
        page.goto(base)
        value_is(page, "Tuesday 10:00")
        page.wait_for_selector("#evidence-card:not([hidden]) .ev")
        page.wait_for_timeout(400)
        page.screenshot(path=str(out / "ui-current.png"))
        page.locator("#evidence-card").screenshot(path=str(out / "ui-evidence.png"))
        page.locator("#drift-card").screenshot(path=str(out / "ui-drift.png"))

        tall = browser.new_page(viewport={"width": WIDTH, "height": 2200})
        tall.goto(base)
        value_is(tall, "Tuesday 10:00")
        tall.fill("#question", "friday 20:00 atlas checkout")
        tall.click("#search-btn")
        tall.wait_for_selector("#answer .hits .hit")
        tall.wait_for_timeout(300)
        tall.locator("#answer").screenshot(path=str(out / "ui-search.png"))
        tall.close()

        page.click('.marker[aria-label^="D001"]')
        page.wait_for_function(
            "document.querySelector('#answer .badge')?.textContent === 'No decision yet'"
        )
        page.wait_for_timeout(300)
        page.locator("#answer").screenshot(path=str(out / "ui-time-travel.png"))
        page.locator("#timeline-card").screenshot(path=str(out / "ui-timeline.png"))

        page.click("#asof-now")
        page.click("#tab-catchup")
        page.wait_for_selector("#catchup .cu-entry")
        page.wait_for_timeout(300)
        page.screenshot(path=str(out / "ui-catch-up.png"))

        page.click("#tab-handover")
        page.click('#roles button:has-text("Manager")')
        page.click('#people button:has-text("Staff 01")')
        page.wait_for_selector("#handover .ho-name")
        page.wait_for_timeout(300)
        page.screenshot(path=str(out / "ui-handover.png"))

        if rewrite:
            page.click("#tab-decisions")
            page.click('#roles button:has-text("Staff")')
            page.check("#rewrite")
            page.fill("#question", "why did the launch window for atlas chekout change?")
            page.click("#ask-form button[type=submit]")
            page.wait_for_selector("#answer .verify", timeout=180_000)
            page.wait_for_timeout(300)
            page.locator("#answer").screenshot(path=str(out / "ui-verified-rewrite.png"))

        dark = browser.new_page(viewport={"width": WIDTH, "height": HEIGHT}, color_scheme="dark")
        dark.goto(base)
        value_is(dark, "Tuesday 10:00")
        dark.wait_for_selector("#evidence-card:not([hidden]) .ev")
        dark.wait_for_timeout(400)
        dark.screenshot(path=str(out / "ui-dark.png"))

        phone = browser.new_page(viewport={"width": 390, "height": 844}, device_scale_factor=2)
        phone.goto(base)
        value_is(phone, "Tuesday 10:00")
        phone.wait_for_timeout(400)
        phone.screenshot(path=str(out / "ui-phone.png"))
        browser.close()


if __name__ == "__main__":
    main(sys.argv[1], Path(sys.argv[2]), rewrite="--no-rewrite" not in sys.argv)
