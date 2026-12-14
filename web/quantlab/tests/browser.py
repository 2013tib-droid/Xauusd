"""Playwright UAT against the running same-origin Phase 05A v2 service."""

from argparse import ArgumentParser
from pathlib import Path
import re
import shutil

from playwright.sync_api import expect, sync_playwright


def verify_layout(page):
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")


def screenshot(page, output, name):
    if output:
        page.screenshot(path=output / f"{name}.png", animations="disabled")


def run(browser, base, output):
    expected_paths = {"/health", "/openapi.json", "/api/v2/market", "/api/v2/candles",
                      "/api/v2/signals/latest", "/api/v2/signals/history", "/api/v2/system/status"}
    paths = set()
    errors = []
    for device, width, height in [("desktop", 1440, 900), ("mobile", 390, 844), ("tablet", 768, 1024), ("small-mobile", 360, 800)]:
        context = browser.new_context(viewport={"width": width, "height": height}, device_scale_factor=1)
        page = context.new_page()
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on("request", lambda request: paths.add((request.method, request.url.split("?")[0])))
        page.goto(base)
        expect(page.locator("#feed-chip")).to_have_text("Stale feed")
        expect(page.locator("#timezone")).to_have_value("Asia/Jakarta")
        assert page.evaluate("document.querySelector('#overview-grid').firstElementChild.id") == (
            "chart-panel" if device == "desktop" else "setup-panel"
        )
        expect(page.locator("#chart")).to_be_visible()
        expect(page.locator("#bid")).not_to_have_text("—")
        expect(page.get_by_text("Validated executable reference")).to_have_count(0)
        expect(page.locator("#overview-setups .batch-row")).to_have_count(10)
        batch = page.locator("#overview-setups details.batch").first
        batch_summary = batch.locator("summary").first
        if device != "desktop":
            expect(batch_summary).to_contain_text("5 NO SIGNAL")
            batch_summary.click()
        batch.locator(".batch-row summary").first.click()
        expect(batch.locator(".batch-row[open]")).to_contain_text("Entry deadline")
        batch.locator(".batch-row summary").first.click()
        if device != "desktop":
            batch_summary.click()
        page.evaluate("window.scrollTo(0, 0)")
        verify_layout(page)
        screenshot(page, output, f"{device}-overview-stale")
        for tf in ["M1", "M15", "H1", "M5"]:
            page.get_by_role("button", name=tf, exact=True).click()
            expect(page.get_by_role("button", name=tf, exact=True)).to_have_attribute("aria-pressed", "true")
            expect(page.locator("#chart")).to_be_visible()
        page.get_by_text("Inspect candle data").click()
        expect(page.locator("#candle-values")).to_contain_text("Bid close")
        for tab in ["Signals", "History", "System", "Research"]:
            page.get_by_role("navigation").get_by_role("link", name=tab).click()
            if tab == "Signals":
                expect(page.locator("#series-grid .series-row")).to_have_count(10)
                expect(page.locator("#series-grid details[open]")).to_have_count(0)
                expect(page.locator("#series-grid summary").first).to_contain_text("NO TRADE")
                expect(page.locator("#series-grid summary").first).to_contain_text("NO SIGNAL")
            if tab == "System":
                expect(page.locator("#system-grid")).to_contain_text("NOT VERIFIED")
            if tab == "History":
                expect(page.locator("#history-results tbody tr")).to_have_count(10)
            verify_layout(page)
            if (device, tab) in {("mobile", "Signals"), ("desktop", "History"), ("desktop", "System")}:
                screenshot(page, output, f"{device}-{tab.lower()}")
        if device == "desktop":
            page.get_by_role("link", name="History", exact=True).click()
            first_row = page.locator("#history-results tbody tr").first.get_by_role("button")
            first = first_row.get_attribute("aria-label")
            page.get_by_role("button", name="Next", exact=True).click()
            expect(page.locator("#page-number")).to_have_text("Page 2")
            expect(page.locator("#history-results tbody tr")).to_have_count(10)
            expect(first_row).not_to_have_attribute("aria-label", first)
            page.get_by_role("button", name="Previous", exact=True).click()
            expect(page.locator("#history-results tbody tr")).to_have_count(10)
            expect(first_row).to_have_attribute("aria-label", first)
            page.locator("#history-frame").select_option("M15")
            page.locator("#history-strategy").select_option("S01")
            expect(page.locator("#history-results tbody tr").first).to_contain_text("S01 · M15")
            page.locator("#timezone").select_option("UTC")
            expect(page.locator("#history-snapshot")).to_contain_text("UTC")
            page.reload()
            expect(page.locator("#timezone")).to_have_value("UTC")
            page.locator("#history-frame").select_option("M15")
            page.locator("#history-strategy").select_option("S01")
            page.locator("#timezone").select_option("Asia/Jakarta")
            expect(page.locator("#history-snapshot")).to_contain_text("WIB")
            trigger = page.get_by_role("button", name="View S01 M15 publication", exact=False).first
            trigger.focus()
            page.keyboard.press("Enter")
            expect(page.get_by_role("dialog")).to_contain_text("Experiment ID")
            page.keyboard.press("Escape")
            expect(page.get_by_role("dialog")).not_to_be_visible()
            expect(trigger).to_be_focused()
            context.set_offline(True)
            expect(page.locator("#feed-chip")).to_have_text("Disconnected")
            context.set_offline(False)
            expect(page.locator("#feed-chip")).to_have_text("Stale feed")
            page.evaluate("window.dispatchEvent(new PageTransitionEvent('pageshow', {persisted:true}))")
            expect(page.locator("#feed-chip")).to_have_text("Stale feed")
        if device == "small-mobile":
            page.keyboard.press("Tab")
            page.locator(".skip").focus()
            page.keyboard.press("Enter")
            expect(page.locator("#main-content")).to_be_focused()
            page.locator('nav a[href="#signals"]').focus()
            page.keyboard.press("Enter")
            first = page.locator("#series-grid summary").first
            expect(first).to_be_visible()
            first.focus()
            expect(first).to_be_focused()
            page.keyboard.press("Space")
            expect(page.locator("#series-grid details[open]")).to_have_count(1)
            page.keyboard.press("Tab")
            expect(page.locator("#series-grid summary").nth(1)).to_be_focused()
        context.close()

    assert not errors, errors
    api_paths = {url.removeprefix(base) for method, url in paths if method == "GET"}
    assert expected_paths <= api_paths
    assert all(method == "GET" and url.startswith(base + "/") for method, url in paths), paths
    assert not any("/api/v1/" in url for _, url in paths)

    page = browser.new_page(viewport={"width": 1440, "height": 900})
    page.route("**/api/v2/candles?*", lambda route: route.fulfill(json={}, status=400), times=1)
    page.goto(base)
    expect(page.locator("#chart-empty")).to_contain_text("HTTP 400")
    expect(page.locator("#chart")).to_be_visible()
    page.close()

    page = browser.new_page(viewport={"width": 1440, "height": 900})
    def capture_loading(route):
        expect(page.locator("#feed-chip")).to_have_text("Connecting")
        screenshot(page, output, "desktop-overview-loading")
        route.continue_()

    page.route("**/openapi.json", capture_loading, times=1)
    page.goto(base)
    expect(page.locator("#feed-chip")).to_have_text("Stale feed")
    page.route("**/api/v2/market", lambda route: route.fulfill(json={"execution_contract_version": "1.0.0"}))
    expect(page.locator("#notice")).to_contain_text("API v2 schema mismatch")
    screenshot(page, output, "desktop-overview-error")
    page.unroute("**/api/v2/market")
    expect(page.locator("#feed-chip")).to_have_text("Stale feed")

    def empty_or_hostile(route):
        body = route.fetch().json()
        if "strategy_id=S02" in route.request.url:
            body.update(items=[], next_after=None)
        else:
            body["items"][0]["reason_codes"] = ['<img src=x onerror="window.injected=true">']
        route.fulfill(json=body)

    page.route("**/api/v2/signals/history?*", empty_or_hostile)
    page.get_by_role("link", name="History", exact=True).click()
    expect(page.locator("#history-results")).to_contain_text('<img src=x onerror="window.injected=true">')
    assert not page.evaluate("window.injected")
    expect(page.locator("#history-results img")).to_have_count(0)
    page.locator("#history-strategy").select_option("S02")
    expect(page.locator("#history-results")).to_contain_text("No publications match these filters.")
    page.unroute("**/api/v2/signals/history?*")
    delayed = []
    page.route(re.compile(r"/api/v2/signals/history\?.*strategy_id=S01"), lambda route: delayed.append(route))
    with page.expect_request(lambda request: "strategy_id=S01" in request.url):
        page.locator("#history-strategy").select_option("S01")
    page.locator("#history-strategy").select_option("S02")
    expect(page.locator("#history-results tbody tr").first).to_contain_text("S02")
    assert len(delayed) == 1
    delayed[0].fulfill(json=delayed[0].fetch().json())
    expect(page.locator("#history-results tbody tr").first).to_contain_text("S02")
    assert page.request.post(base + "/api/v2/market").status == 405
    assert page.request.post(base + "/api/v2/orders").status == 405
    page.close()


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--base", default="http://127.0.0.1:3000")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--expired-base")
    parser.add_argument("--chromium", default=shutil.which("chromium"))
    args = parser.parse_args()
    if args.output:
        args.output.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=args.chromium)
        run(browser, args.base, args.output)
        if args.expired_base:
            page = browser.new_page(viewport={"width": 1440, "height": 900})
            page.goto(args.expired_base + "/#signals")
            row = page.locator('[data-disclosure="M5/S01"]')
            expect(row.locator("summary").first).to_contain_text("BUY")
            expect(row.locator("summary").first).to_contain_text("EXPIRED")
            row.locator("summary").first.click()
            expect(row).to_contain_text("Historical candidate plan")
            expect(row.get_by_text("Validated executable reference")).to_have_count(0)
            row.get_by_text("Historical candidate plan").click()
            expect(row).to_contain_text("Planned risk")
            screenshot(page, args.output, "desktop-expired-signal")
            page.close()
        print("Browser E2E passed at 1440×900, 390×844, 768×1024 and 360×800")
