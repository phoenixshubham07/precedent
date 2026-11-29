"""End-to-end UI tests in a real headless browser.

Skipped unless Playwright and its Chromium are installed:
    pip install -e ".[e2e]" && python -m playwright install chromium
"""

from __future__ import annotations

import socket
import threading
import time

import pytest

playwright = pytest.importorskip("playwright.sync_api")


@pytest.fixture(scope="module")
def base_url(monkeypatch_module):
    import uvicorn

    from precedent import service

    monkeypatch_module.delenv("PRECEDENT_DATABASE_URL", raising=False)
    service.backend.cache_clear()
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config("precedent.api:app", port=port, log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.time() + 20
    while not server.started:
        if time.time() > deadline:
            raise RuntimeError("server did not start")
        time.sleep(0.05)
    yield f"http://127.0.0.1:{port}"
    server.should_exit = True
    thread.join(timeout=5)


@pytest.fixture(scope="module")
def monkeypatch_module():
    mp = pytest.MonkeyPatch()
    yield mp
    mp.undo()


@pytest.fixture
def page(base_url):
    try:
        with playwright.sync_playwright() as p:
            browser = p.chromium.launch()
            pg = browser.new_page(viewport={"width": 1400, "height": 1000})
            errors: list[str] = []
            pg.on("pageerror", lambda e: errors.append(str(e)))
            pg.goto(base_url + "/?role=Staff")  # skips the entry screen, as a shared link would
            yield pg
            browser.close()
            assert errors == []
    except playwright.Error as exc:  # browser binary not installed
        if "Executable doesn't exist" in str(exc):
            pytest.skip("Playwright Chromium not installed")
        raise


def value_is(page, text: str) -> None:
    page.wait_for_function(
        "t => document.querySelector('#answer .value')?.textContent === t", arg=text
    )


def test_default_view_shows_current_decision(page):
    value_is(page, "Tuesday 10:00")
    answer = page.text_content("#answer")
    assert "null" not in answer and "undefined" not in answer
    assert "customer acceptance criteria changed" in answer


def test_time_travel_by_clicking_records(page):
    value_is(page, "Tuesday 10:00")
    page.click('.marker[aria-label^="D002"]')
    value_is(page, "Friday 18:00")
    page.click('.marker[aria-label^="D001"]')
    page.wait_for_function(
        "document.querySelector('#answer .badge')?.textContent === 'No decision yet'"
    )
    assert "null" not in page.text_content("#answer")


def test_restricted_project_by_role(page):
    value_is(page, "Tuesday 10:00")
    page.click('.project-list button:has-text("Ember mobile")')
    page.wait_for_function(
        "document.querySelector('#answer .badge.access_denied') && "
        "document.querySelector('#answer .meta')?.textContent.includes('Ember mobile')"
    )
    assert "24-hour" not in page.text_content("body")
    page.click('#roles button:has-text("Manager")')
    value_is(page, "24-hour coverage")


def test_free_text_question_with_typo_and_record_dialog(page):
    value_is(page, "Tuesday 10:00")
    page.fill("#question", "whats the retention period for becon analytics and why")
    page.click("#ask-form button[type=submit]")
    value_is(page, "90 days")
    page.click("#answer .chip.primary >> nth=0")
    page.wait_for_selector("dialog[open] .record-text")
    assert "retention period" in page.text_content("dialog[open] .record-text")


def test_fast_slider_drag_never_leaves_a_stale_answer(page):
    value_is(page, "Tuesday 10:00")
    # Sweep from the end to the start in many quick steps; responses may arrive out of
    # order, but the final render must match the final slider position (before approval).
    page.evaluate(
        """() => {
            const s = document.querySelector('.slider-row input');
            for (let v = Number(s.max); v >= 0; v -= Math.ceil(Number(s.max) / 40)) {
                s.value = String(v); s.dispatchEvent(new Event('input'));
            }
            s.value = '0'; s.dispatchEvent(new Event('input'));
        }"""
    )
    page.wait_for_function(
        "document.querySelector('#answer .badge')?.textContent === 'No records yet'"
    )
    page.wait_for_timeout(600)  # let any straggling responses arrive
    assert page.text_content("#answer .badge") == "No records yet"


def test_handover_view_respects_access(page):
    value_is(page, "Tuesday 10:00")
    page.click("#tab-handover")
    page.click('#people button:has-text("Staff 05")')
    page.wait_for_function(
        "document.querySelector('#handover .ho-name')?.textContent.includes('U005')"
    )
    staff_view = page.text_content("#handover")
    # U005 decided only on restricted projects: none of that may reach a Staff reader.
    for restricted in ("P005", "P010", "P015", "P020", "Knowledge that leaves with them"):
        assert restricted not in staff_view
    page.click('#roles button:has-text("Manager")')
    page.wait_for_function(
        "document.querySelector('#handover')?.textContent.includes('Knowledge that leaves with them')"
    )
    assert "P005, P010, P015, P020" in page.text_content("#handover")


def test_asked_answer_is_not_overwritten_by_background_refresh(page):
    value_is(page, "Tuesday 10:00")
    page.check("#rewrite")  # models are off in tests, so the rewrite is reported unavailable
    page.fill("#question", "retry limit for Delta support")
    page.click("#ask-form button[type=submit]")
    page.wait_for_selector("#answer .verify.rejected")
    page.wait_for_timeout(800)  # longer than the refresh debounce
    assert page.is_visible("#answer .verify.rejected")
    assert page.text_content("#answer .value") == "4 retries"


def test_evidence_profile_and_drift_explain_the_noise(page):
    value_is(page, "Tuesday 10:00")
    page.wait_for_selector("#evidence-card:not([hidden]) .ev")
    assert page.locator("#evidence .ev").count() == 12
    assert page.text_content("#evidence .ev-figure .num") == "2"
    lead = page.text_content("#evidence .ev-lead")
    assert "only 2" in lead and "nobody approved" in lead
    rows = page.locator("#drift tbody tr")
    assert rows.count() == 6
    assert rows.first.text_content().startswith("Staff 09")
    notice = page.text_content("#drift .notice-text")
    assert "Tuesday 10:00" in notice and "replacing Friday 18:00" in notice
    assert "Friday 20:00 was never approved" in notice
    page.click("#evidence .ev.st-in_force")
    page.wait_for_selector("dialog[open] .record-text")
    assert "D003" in page.text_content("dialog[open] .record-id")


def test_no_evidence_or_drift_for_a_restricted_project(page):
    value_is(page, "Tuesday 10:00")
    page.click('#projects button:has-text("Ember mobile")')
    page.wait_for_selector("#answer .badge.access_denied")
    page.wait_for_timeout(300)
    assert page.is_hidden("#evidence-card") and page.is_hidden("#drift-card")
    assert page.locator("#evidence .ev").count() == 0


def test_catch_up_lists_changes_and_jumps_to_the_decision(page):
    value_is(page, "Tuesday 10:00")
    page.click("#tab-catchup")
    page.wait_for_selector("#catchup .cu-entry")
    # Only the catch-up view is visible: hidden views must stay hidden whatever their layout.
    assert page.is_hidden("#view-decisions") and page.is_hidden("#asof-field")
    first = page.locator("#catchup .cu-entry").first
    assert "Atlas checkout" in first.text_content()
    assert "Tuesday 10:00" in first.text_content() and "Changed" in first.text_content()
    body = page.text_content("#catchup")
    assert "Ember mobile" not in body and "4" in page.text_content("#catchup .cu-summary")
    first.locator("button.link").click()
    page.wait_for_selector("#view-decisions:not([hidden])")
    value_is(page, "Tuesday 10:00")
    assert page.input_value("#asof").startswith(page.input_value("#back")[:10])


def test_catch_up_follows_the_role(page):
    value_is(page, "Tuesday 10:00")
    page.click("#tab-catchup")
    page.wait_for_selector("#catchup .cu-entry")
    page.fill("#since", "2026-08-15T00:00")
    page.fill("#back", "2026-08-25T00:00")
    page.dispatch_event("#back", "change")
    page.click('#roles button:has-text("Manager")')
    page.wait_for_function(
        "document.querySelector('#catchup')?.textContent.includes('Ember mobile')"
    )
    page.click('#roles button:has-text("Staff")')
    page.wait_for_function(
        "!document.querySelector('#catchup')?.textContent.includes('Ember mobile')"
    )
    assert "24-hour" not in page.text_content("#catchup")


def test_phone_width_has_no_horizontal_scroll(base_url):
    try:
        with playwright.sync_playwright() as p:
            browser = p.chromium.launch()
            pg = browser.new_page(viewport={"width": 390, "height": 844})
            pg.goto(base_url)
            overflow = pg.evaluate("document.querySelector('#gate').scrollWidth - innerWidth")
            assert overflow <= 0, ("entry screen", overflow)
            pg.click('#gate button[data-role="Staff"]')
            value_is(pg, "Tuesday 10:00")
            for tab in ("#tab-catchup", "#tab-handover", "#tab-decisions"):
                pg.click(tab)
                pg.wait_for_timeout(300)
                overflow = pg.evaluate("document.scrollingElement.scrollWidth - innerWidth")
                assert overflow <= 0, (tab, overflow)
            browser.close()
    except playwright.Error as exc:
        if "Executable doesn't exist" in str(exc):
            pytest.skip("Playwright Chromium not installed")
        raise


def test_search_labels_every_hit(page):
    value_is(page, "Tuesday 10:00")
    page.fill("#question", "friday 20:00 atlas checkout")
    page.click("#search-btn")
    page.wait_for_selector("#answer .hits .hit")
    assert page.text_content("#answer .in-force b") == "Tuesday 10:00"
    labels = page.locator("#answer .hit-label").all_text_contents()
    assert "Never approved" in labels and len(labels) > 1
    assert page.is_hidden("#evidence-card") and page.is_hidden("#drift-card")
    page.click("#answer .in-force button.link")
    value_is(page, "Tuesday 10:00")
    page.wait_for_selector("#evidence-card:not([hidden])")


def test_unanswerable_question_falls_back_to_search(page):
    value_is(page, "Tuesday 10:00")
    page.fill("#question", "who keeps pushing friday 20:00?")
    page.click("#ask-form button[type=submit]")
    page.wait_for_selector("#answer .hits .hit")
    assert "Closest records you may read" in page.text_content("#answer .search .lead")


def test_tabs_and_roles_work_from_the_keyboard(page):
    value_is(page, "Tuesday 10:00")
    page.focus('#roles [aria-checked="true"]')
    page.keyboard.press("ArrowRight")
    page.wait_for_function(
        "document.querySelector('#roles [aria-checked=\"true\"]')?.textContent === 'Manager'"
    )
    assert page.evaluate("document.activeElement.textContent") == "Manager"
    page.focus("#tab-decisions")
    page.keyboard.press("ArrowRight")
    page.wait_for_selector("#view-catchup:not([hidden])")
    assert page.evaluate("document.activeElement.id") == "tab-catchup"
    page.keyboard.press("End")
    page.wait_for_selector("#view-handover:not([hidden])")


def test_the_demo_script_in_order(page):
    """docs/demo.md, live-demo table, steps 1-8 in one session (the rewrite is reported
    unavailable because models are off in tests)."""
    # 1. The ruling.
    value_is(page, "Tuesday 10:00")
    assert "D003" in page.text_content("#answer .since")
    # 2. What a search would have shown you.
    page.wait_for_selector("#evidence-card:not([hidden]) .ev")
    assert page.text_content("#evidence .ev-figure .num") == "2"
    # 3. Still in circulation.
    assert page.locator("#drift tbody tr").count() == 6
    # 4. Time travel: first approval, then the proposal.
    page.click('.marker[aria-label^="D002"]')
    value_is(page, "Friday 18:00")
    page.click('.marker[aria-label^="D001"]')
    page.wait_for_function(
        "document.querySelector('#answer .badge')?.textContent === 'No decision yet'"
    )
    # 5. Now, a restricted project, then the Manager role.
    page.click("#asof-now")
    page.click('#projects button:has-text("Ember mobile")')
    page.wait_for_selector("#answer .badge.access_denied")
    assert page.is_hidden("#evidence-card")
    page.click('#roles button:has-text("Manager")')
    value_is(page, "24-hour coverage")
    # 6. Catch up, back as Staff.
    page.click('#roles button:has-text("Staff")')
    page.click("#tab-catchup")
    page.wait_for_selector("#catchup .cu-entry")
    assert "Ember mobile" not in page.text_content("#catchup")
    # 7. A typo'd question with the plain-English toggle.
    page.click("#tab-decisions")
    page.check("#rewrite")
    page.fill("#question", "retention period for becon analytics?")
    page.click("#ask-form button[type=submit]")
    value_is(page, "90 days")
    page.wait_for_selector("#answer .verify")
    # 8. Handover.
    page.click("#tab-handover")
    page.click('#roles button:has-text("Manager")')
    page.click('#people button:has-text("Staff 01")')
    page.wait_for_function(
        "document.querySelector('#handover')?.textContent.includes('Knowledge that leaves with them')"
    )


def test_entry_screen_chooses_the_role(base_url):
    try:
        with playwright.sync_playwright() as p:
            browser = p.chromium.launch()
            pg = browser.new_page(viewport={"width": 1400, "height": 900})
            errors: list[str] = []
            pg.on("pageerror", lambda e: errors.append(str(e)))
            pg.goto(base_url)
            assert pg.is_visible("#gate")
            assert pg.locator("#matrix .cell").count() == 240
            assert pg.locator("#matrix .k-now, #matrix .k-right").count() == 40
            assert pg.locator("#matrix .k-drift").count() == 80
            pg.click('#gate button[data-role="Manager"]')
            pg.wait_for_selector("#gate", state="hidden")
            pg.wait_for_function(
                "document.querySelector('#roles [aria-checked=true]')?.textContent === 'Manager'"
            )
            # Remembered for the tab: a reload goes straight back in.
            pg.reload()
            pg.wait_for_function("document.querySelector('#answer .value')")
            assert pg.is_hidden("#gate")
            # The wordmark returns to the entry screen.
            pg.click("#home")
            assert pg.is_visible("#gate")
            browser.close()
            assert errors == []
    except playwright.Error as exc:
        if "Executable doesn't exist" in str(exc):
            pytest.skip("Playwright Chromium not installed")
        raise


def test_entry_screen_shows_the_workbook_through_the_access_view(base_url):
    try:
        with playwright.sync_playwright() as p:
            browser = p.chromium.launch()
            pg = browser.new_page(viewport={"width": 1400, "height": 900})
            errors: list[str] = []
            pg.on("pageerror", lambda e: errors.append(str(e)))
            pg.goto(base_url)
            pg.wait_for_selector("#wb-table tbody tr")
            assert "80 of the 100 rows" in pg.text_content("#wb-status")
            pg.click("#wb-atlas")
            pg.wait_for_function("document.querySelectorAll('#wb-table tbody tr').length === 5")
            assert pg.locator("#wb-table tbody tr").first.text_content().startswith("D001")
            pg.click("#wb-roles button:has-text('External')")
            pg.wait_for_function(
                "document.querySelector('#wb-status').textContent.startsWith('External')"
            )
            assert pg.locator("#wb-table .wb-empty").count() == 1
            pg.click("#wb-roles button:has-text('Manager')")
            pg.wait_for_function(
                "document.querySelector('#wb-status').textContent.startsWith('Manager')"
            )
            pg.select_option("#wb-project", "")
            pg.wait_for_function(
                "document.querySelector('#wb-status').textContent.includes('100 of the 100')"
            )
            browser.close()
            assert errors == []
    except playwright.Error as exc:
        if "Executable doesn't exist" in str(exc):
            pytest.skip("Playwright Chromium not installed")
        raise


def test_register_and_folio_scroll_independently(page):
    value_is(page, "Tuesday 10:00")
    page.set_viewport_size({"width": 1400, "height": 600})
    page.wait_for_timeout(200)
    # The page itself does not scroll; each pane does.
    assert page.evaluate("document.scrollingElement.scrollHeight <= innerHeight + 1")
    for pane in (".index", ".folio"):
        assert (
            page.evaluate(f"getComputedStyle(document.querySelector('{pane}')).overflowY") == "auto"
        )
    assert page.evaluate("(e => e.scrollHeight > e.clientHeight)(document.querySelector('.folio'))")
    page.evaluate("document.querySelector('.folio').scrollTo({top: 400, behavior: 'instant'})")
    page.wait_for_timeout(100)
    assert page.evaluate("document.querySelector('.index').scrollTop") == 0
    assert page.evaluate("document.querySelector('.folio').scrollTop") > 0
