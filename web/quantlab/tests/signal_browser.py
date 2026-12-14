"""Exercise short v2 windows using actual SQLite projections and a test-only clock."""

from argparse import ArgumentParser
from copy import deepcopy
from datetime import timedelta
from pathlib import Path
import re
import shutil
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit

from fastapi.testclient import TestClient
from playwright.sync_api import expect, sync_playwright

from web.quantlab.tests.expired_fixture import BUY, SOURCE, entry_quote, make_v2, warm_input
from xauusd.realtime.adapters import event_for
from xauusd.realtime.adapters_v2 import replay_synthetic
from xauusd.realtime.api_v2 import create_v2_app
from xauusd.realtime.storage import Journal

SYSTEM = "/api/v2/system/status"
MARKET = "/api/v2/market"
HEALTH = "/health"
LATEST = "/api/v2/signals/latest"
PATHS = (SYSTEM, MARKET, HEALTH, LATEST)
PROJECTION_PATTERN = re.compile("(" + "|".join(PATHS) + r")(\?|$)")


def snapshots(database):
    prefix, boundary = warm_input(BUY)
    at = boundary.timestamp
    client = TestClient(create_v2_app(database, clock=lambda: observed))

    def snapshot(state):
        result = {}
        for path in PATHS:
            query = {"limit": 10} if path == LATEST else None
            response = client.get(path, params=query)
            result[path] = (response.status_code, response.json())
        row = next(row for row in result[LATEST][1]["items"]
                   if (row["timeframe"], row["strategy_id"]) == ("M5", "S01"))
        assert row["published_direction"] == "BUY"
        assert row["current_eligibility"] == state, (state, row)
        assert (row["validated_executable_reference"] is not None) == (state == "ELIGIBLE")
        return result, row

    with Journal(database, make_v2()) as journal:
        replay_synthetic(journal, (*prefix, event_for(SOURCE, "HEARTBEAT", at)))
        observed = at
        pending, _ = snapshot("PENDING")
        point = at + timedelta(microseconds=123456)
        journal.append(entry_quote(BUY, point))
        observed = point
        eligible, row = snapshot("ELIGIBLE")
        journal.append(entry_quote(BUY, point + timedelta(microseconds=1), drift=.01, sequence="2"))
        observed = point + timedelta(microseconds=1)
        invalidated, _ = snapshot("INVALIDATED")
    client.close()
    return at, pending, eligible, invalidated, row


def run(browser, base, profiles):
    at, pending, eligible, invalidated, published = profiles
    context = browser.new_context(viewport={"width": 360, "height": 800})
    page = context.new_page()
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.clock.install(time=at)
    page.clock.pause_at(at + timedelta(milliseconds=100))
    active = pending
    held = []
    hold = False

    def fulfill(route, profile):
        status, body = profile[urlsplit(route.request.url).path]
        route.fulfill(status=status, json=body)

    def projection(route):
        if hold and urlsplit(route.request.url).path == SYSTEM:
            held.append(route)
            return
        fulfill(route, active)

    page.route(PROJECTION_PATTERN, projection)
    page.goto(base + "/#signals")
    row = page.locator('#series-grid [data-disclosure="M5/S01"]')
    summary = row.locator("summary").first
    reference = page.get_by_text("Validated executable reference")
    expect(summary).to_contain_text("BUY")
    expect(summary).to_contain_text("PENDING")
    expect(reference).to_have_count(0)
    summary.evaluate("node => { node.focus(); node.click(); }")

    active = eligible
    page.clock.run_for(1650)
    expect(summary).to_contain_text("ELIGIBLE")
    expect(summary).to_be_focused()
    expect(row).to_have_attribute("open", "")
    expect(row.get_by_text("Validated executable reference")).to_be_visible()
    ref = published["validated_executable_reference"]["price"]
    expected_price = f"{ref:,.6f}".rstrip("0")
    if len(expected_price.partition(".")[2]) < 2:
        expected_price = f"{ref:,.2f}"
    expect(row.locator(".reference")).to_contain_text(expected_price)
    expect(row.locator(".reference")).to_contain_text(".123456 WIB")
    expect(row.locator("[data-window]")).to_have_text(re.compile(r"^[1-5]\.\d s$"))
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")

    # Lifecycle events clear a still-current reference while the next read is delayed.
    hold = True
    page.evaluate("""() => {
        Object.defineProperty(document, 'hidden', {configurable: true, value: true});
        document.dispatchEvent(new Event('visibilitychange'));
    }""")
    expect(reference).to_have_count(0)
    with page.expect_request(lambda request: urlsplit(request.url).path == SYSTEM):
        page.evaluate("""() => {
            delete document.hidden;
            document.dispatchEvent(new Event('visibilitychange'));
        }""")
    expect(summary).to_contain_text("UNVERIFIED")
    expect(page.locator("#feed-chip")).to_have_text("Revalidating")
    hold = False
    active = invalidated
    page.clock.fast_forward(1200)
    page.clock.run_for(100)
    expect(summary).to_contain_text("INVALIDATED")
    assert len(held) == 1
    fulfill(held.pop(), eligible)  # canceled before this old response can commit
    expect(row).to_contain_text("ENTRY PRICE DRIFT")
    expect(row).to_contain_text("Historical candidate plan")
    expect(reference).to_have_count(0)

    # A later payload that repeats the same signal as eligible cannot revive it.
    active = deepcopy(invalidated)
    next_rows = active[LATEST][1]["items"]
    next_rows[next(i for i, item in enumerate(next_rows) if item["signal_id"] == published["signal_id"])] = published
    page.clock.run_for(1650)
    expect(summary).to_contain_text("INVALIDATED")
    expect(reference).to_have_count(0)
    assert not errors, errors
    context.close()

    # Fresh context for deadline tests. Production mode never installs a browser clock.
    context = browser.new_context(viewport={"width": 390, "height": 844})
    page = context.new_page()
    page.clock.install(time=at + timedelta(milliseconds=200))
    page.clock.pause_at(at + timedelta(milliseconds=250))
    active = eligible
    page.route(PROJECTION_PATTERN, projection)
    page.goto(base + "/#signals")
    summary = page.locator('#series-grid [data-disclosure="M5/S01"] summary').first
    expect(summary).to_contain_text("ELIGIBLE")
    context.set_offline(True)
    expect(page.locator("#feed-chip")).to_have_text("Disconnected")
    expect(page.get_by_text("Validated executable reference")).to_have_count(0)
    context.set_offline(False)
    expect(summary).to_contain_text("ELIGIBLE")
    page.clock.fast_forward(5100)
    expect(summary).to_contain_text("EXPIRED")
    expect(summary).to_contain_text("BUY")
    expect(page.get_by_text("Validated executable reference")).to_have_count(0)
    context.close()


def verify_bundle_failures(browser, base):
    context = browser.new_context(viewport={"width": 360, "height": 800})
    page = context.new_page()
    page.goto(base + "/#signals")
    expect(page.locator("#feed-chip")).to_have_text("Stale feed")
    expected = (
        ("config", "configuration boundary"),
        ("duplicate", "configuration boundary"),
        ("partial", "Incomplete strategy series"),
        ("missing-frame", "complete, current server snapshot"),
    )
    for mode, reason in expected:
        def alter(route):
            body = route.fetch().json()
            if mode == "config":
                body["config_hash"] = "unexpected"
            elif mode == "duplicate":
                body["items"][1] = body["items"][0]
            elif mode == "partial":
                body["items"].pop()
            else:
                body["items"] = [row for row in body["items"] if row["timeframe"] != "M5"]
            route.fulfill(json=body)

        page.route(PROJECTION_PATTERN, lambda route: alter(route)
                   if urlsplit(route.request.url).path == LATEST else route.fallback())
        page.get_by_role("button", name="Refresh from server").click()
        expect(page.locator("#notice")).to_contain_text(reason)
        expect(page.locator("#series-grid .series-row")).to_have_count(10)
        expect(page.get_by_text("Validated executable reference")).to_have_count(0)
        page.unroute(PROJECTION_PATTERN)
        page.get_by_role("button", name="Refresh from server").click()
        expect(page.locator("#feed-chip")).to_have_text("Stale feed")
    context.close()


def verify_conflict(browser, base):
    page = browser.new_page(viewport={"width": 360, "height": 800})

    def mixed_directions(route):
        body = route.fetch().json()
        rows = [row for row in body["items"] if row["timeframe"] == "M5"]
        for row, side in zip(rows[:2], ("BUY", "SELL")):
            row.update(published_direction=side, current_eligibility="EXPIRED",
                       expires_at=row["entry_deadline"], invalidation_reason="ENTRY_WINDOW_EXPIRED")
        route.fulfill(json=body)

    page.route("**/api/v2/signals/latest?*", mixed_directions)
    page.goto(base)
    group = page.locator('#overview-setups [data-disclosure="batch/M5"]')
    summary = group.locator("summary").first
    expect(summary).to_contain_text("BUY / SELL conflict")
    expect(summary).to_contain_text("2 EXPIRED")
    expect(group.locator(":scope > summary")).to_be_visible()
    summary.click()
    expect(group.locator(".series-row > summary .buy")).to_have_text("BUY")
    expect(group.locator(".series-row > summary .sell")).to_have_text("SELL")
    expect(page.get_by_text("Validated executable reference")).to_have_count(0)
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.close()


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--base", default="http://127.0.0.1:3000")
    parser.add_argument("--chromium", default=shutil.which("chromium"))
    args = parser.parse_args()
    with TemporaryDirectory(prefix="phase05b-browser-") as directory:
        profiles = snapshots(Path(directory) / "windows.sqlite")
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(executable_path=args.chromium)
            run(browser, args.base, profiles)
            verify_bundle_failures(browser, args.base)
            verify_conflict(browser, args.base)
    print("Targeted signal-state and snapshot browser checks passed")
