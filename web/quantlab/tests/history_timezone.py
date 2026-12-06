"""Check History timezone synchronization against the regular synthetic v2 fixture."""

from argparse import ArgumentParser
import shutil

from playwright.sync_api import expect, sync_playwright


ZONES = {
    "Asia/Jakarta": ("WIB", "09:45:00", "09:45:05", "14:25:00"),
    "UTC": ("UTC", "02:45:00", "02:45:05", "07:25:00"),
}


def field(host, name):
    return host.get_by_text(name, exact=True).locator("xpath=following-sibling::dd")


def verify_history(page, snapshot, timezone):
    zone, published, deadline, _ = ZONES[timezone]
    stamp = f"26 Mar 2026, {published}"
    expect(page.locator("#timezone")).to_have_value(timezone)
    expect(page.locator("#history-frame")).to_have_value("M15")
    expect(page.locator("#history-strategy")).to_have_value("S01")
    expect(page.locator("#page-number")).to_have_text("Page 2")
    row = page.locator("#history-results tbody tr").first
    expect(row.locator("td").nth(0)).to_have_text("S01 · M15")
    expect(row.locator("td").nth(1)).to_have_text("NO TRADE")
    expect(row.locator("td").nth(2)).to_have_text(stamp)
    expect(page.locator("#history-snapshot")).to_have_text(f"{snapshot} · {zone}")
    row.get_by_role("button", name=f"View S01 M15 publication at {stamp} {zone}", exact=True).click()
    detail = page.get_by_role("dialog")
    expect(field(detail, "Published at")).to_have_text(f"{stamp} {zone}")
    expect(field(detail, "Candle closed at")).to_have_text(f"{stamp} {zone}")
    expect(field(detail, "Entry deadline")).to_have_text(f"26 Mar 2026, {deadline} {zone}")
    expect(field(detail, "Published direction")).to_have_text("NO TRADE")
    expect(field(detail, "Signal ID")).to_have_text(
        "ce67e602e584270a6441007c8de51c4cf5244697e6b86671455c543573445177"
    )
    page.keyboard.press("Escape")
    expect(detail).not_to_be_visible()


def run(browser, base, width, height, owner_sequence, with_market_data=False):
    context = browser.new_context(viewport={"width": width, "height": height})
    try:
        page = context.new_page()
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(base)
        expect(page.locator("#feed-chip")).to_have_text("Stale feed")
        health = page.request.get(base + "/health")
        assert health.status == 503
        assert health.json()["ok"] is False
        assert set(health.json()["blocking_reasons"]) == {
            "MARKET_DATA_STALE", "CONNECTION_UNHEALTHY",
            "CALENDAR_RECHECK_REQUIRED", "NEWS_RECHECK_REQUIRED",
        }

        def navigate(name):
            page.get_by_role("navigation").get_by_role("link", name=name, exact=True).click()
            expect(page.locator(f"#{name.lower()}")).to_be_visible()

        timezone = page.locator("#timezone")
        navigate("History")
        page.locator("#history-frame").select_option("M15")
        page.locator("#history-strategy").select_option("S01")
        expect(page.locator("#history-results tbody tr").first).to_contain_text("S01 · M15")
        next_page = page.get_by_role("button", name="Next", exact=True)
        next_page.click()
        header = page.locator("#history-snapshot")
        expect(header).to_contain_text(" · Journal order · WIB")
        snapshot = header.inner_text().removesuffix(" · WIB")
        verify_history(page, snapshot, "Asia/Jakarta")

        journal_requests = []

        def record_history_request(request):
            if "/signals/history?" in request.url:
                journal_requests.append(request.url)

        page.on("request", record_history_request)
        if owner_sequence:
            navigate("Research")
        navigate("System")
        received = field(page.locator("#system-grid"), "Last received")
        expect(received).to_have_text(f"29 Mar 2026, {ZONES['Asia/Jakarta'][3]} WIB")
        timezone.select_option("UTC")
        expect(received).to_have_text(f"29 Mar 2026, {ZONES['UTC'][3]} UTC")
        if with_market_data:
            link = page.get_by_role("link", name="Market data", exact=True)
            expect(link).to_be_visible()
            market = context.new_page()
            market.goto(base + link.get_attribute("href"))
            expect(market.locator("#feed-environment")).to_have_text("SYNTHETIC")
            expect(market.get_by_text("Provider qualification pending · Execution disabled")).to_be_visible()
            expect(market.locator("#feed-chart")).to_be_visible()
            market.route("**/api/market-data/v1/snapshot?*", lambda route: route.fulfill(status=503))
            expect(market.get_by_role("status")).to_have_text("Market data request failed.")
            expect(market.locator("#feed-chart")).to_be_hidden()
            expect(market.locator("#feed-bid")).to_have_text("—")
            market.close()
        if owner_sequence:
            page.set_viewport_size({"width": 390, "height": 844})
            navigate("Overview")
            navigate("Signals")
        navigate("History")
        verify_history(page, snapshot, "UTC")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        for selection in ["Asia/Jakarta", "UTC", "Asia/Jakarta"]:
            timezone.select_option(selection)
            verify_history(page, snapshot, selection)
        page.remove_listener("request", record_history_request)
        assert not journal_requests, journal_requests

        page.get_by_role("button", name="Previous", exact=True).click()
        expect(page.locator("#history-results tbody tr").first.locator("td").nth(2)).to_have_text(
            "26 Mar 2026, 07:15:00"
        )
        delayed = []
        page.route("**/api/v2/signals/history?*", lambda route: delayed.append(route), times=1)
        next_page.click()
        expect(header).to_have_text("Loading publication journal…")
        timezone.select_option("UTC")
        assert len(delayed) == 1
        delayed[0].continue_()
        verify_history(page, snapshot, "UTC")
        page.reload()
        expect(timezone).to_have_value("UTC")
        expect(header).to_have_text(f"{snapshot} · UTC")
        expect(page.locator("#page-number")).to_have_text("Page 1")
        expect(page.locator("#history-results tbody tr").first.locator("td").nth(2)).to_have_text(
            "26 Mar 2026, 00:05:00"
        )
        assert not errors, errors
    finally:
        context.close()


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--base", default="http://127.0.0.1:3000")
    parser.add_argument("--chromium", default=shutil.which("chromium"))
    parser.add_argument("--with-market-data", action="store_true")
    args = parser.parse_args()
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=args.chromium)
        for width, height, owner_sequence in [(1440, 900, True), (1440, 900, False),
                                               (390, 844, False), (360, 800, False)]:
            run(browser, args.base, width, height, owner_sequence, args.with_market_data)
            print(f"History timezone passed at {width}×{height}, owner sequence={owner_sequence}")
