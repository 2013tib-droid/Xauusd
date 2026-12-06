"""Independent Track C browser probe for the combined dashboard QA ref.

Assumes the candidate's synthetic fixtures are served exactly as in its workflow
(execution v2 mock replay on :3000 with --market-data-db). Usage:
    python <this file> --chromium /path/to/chrome [--base http://127.0.0.1:3000]
Checks not covered by web/quantlab/tests/history_timezone.py:
  P1 context-wide 503 on the diagnostic snapshot while the main History view is live
  P2 delayed History response released while OFF-route, with a timezone change in between
  P3 repeated 503 bursts on the main bundle endpoints keep cached History intact
  P4 non-actionable surface: no order/trade controls, read-only API methods
"""
from argparse import ArgumentParser
import re

from playwright.sync_api import expect, sync_playwright

ORDER_WORDS = re.compile(r"\b(buy|sell|place order|execute|submit order|open position|close position)\b", re.I)
results = []


def check(name, fn):
    try:
        fn()
        results.append((name, "PASS"))
    except Exception as exc:  # noqa: BLE001
        results.append((name, f"FAIL {type(exc).__name__}: {(str(exc).splitlines() or [repr(exc)])[0][:300]}"))


def nav(page, name):
    page.get_by_role("navigation").get_by_role("link", name=name, exact=True).click()
    expect(page.locator(f"#{name.lower()}")).to_be_visible()


def open_history_page2(page, base):
    page.goto(base)
    nav(page, "History")
    page.locator("#history-frame").select_option("M15")
    page.locator("#history-strategy").select_option("S01")
    expect(page.locator("#history-results tbody tr").first).to_contain_text("S01 · M15")
    page.get_by_role("button", name="Next", exact=True).click()
    expect(page.locator("#page-number")).to_have_text("Page 2")
    expect(page.locator("#history-snapshot")).to_contain_text("· WIB")


def first_stamp(page):
    return page.locator("#history-results tbody tr").first.locator("td").nth(2)


def p1(browser, base):
    ctx = browser.new_context(viewport={"width": 1440, "height": 900})
    errors = []
    try:
        page = ctx.new_page()
        page.on("pageerror", lambda e: errors.append(str(e)))
        open_history_page2(page, base)
        hits = []
        ctx.route("**/api/market-data/v1/snapshot*", lambda r: (hits.append(r.request.url), r.fulfill(status=503, body="synthetic 503")))
        market = ctx.new_page()
        market.goto(base + "/market-data")
        expect(market.get_by_role("status")).to_have_text("Market data request failed.")
        expect(market.locator("#feed-chart")).to_be_hidden()
        # Main page keeps working concurrently while the diagnostic feed fails.
        page.bring_to_front()
        page.locator("#timezone").select_option("UTC")
        expect(page.locator("#history-snapshot")).to_contain_text("· UTC")
        expect(first_stamp(page)).to_have_text("26 Mar 2026, 02:45:00")
        page.wait_for_timeout(4000)              # several dashboard poll cycles under the 503
        expect(page.locator("#history-snapshot")).to_contain_text("· UTC")
        expect(page.locator("#page-number")).to_have_text("Page 2")
        expect(first_stamp(page)).to_have_text("26 Mar 2026, 02:45:00")
        assert hits, "diagnostic snapshot was never requested"
        assert not errors, errors
        assert market.locator("text=/Execution disabled/").count() >= 1
    finally:
        ctx.close()


def p2(browser, base):
    ctx = browser.new_context(viewport={"width": 390, "height": 844})
    errors = []
    try:
        page = ctx.new_page()
        page.on("pageerror", lambda e: errors.append(str(e)))
        open_history_page2(page, base)
        page.get_by_role("button", name="Previous", exact=True).click()
        expect(page.locator("#page-number")).to_have_text("Page 1")
        held = []
        page.route("**/api/v2/signals/history?*", lambda r: held.append(r), times=1)
        page.get_by_role("button", name="Next", exact=True).click()
        expect(page.locator("#history-snapshot")).to_have_text("Loading publication journal…")
        nav(page, "System")                      # leave the route while the request is held
        page.locator("#timezone").select_option("UTC")
        assert len(held) == 1, held
        held[0].continue_()                      # late page-2 response arrives off-route
        page.wait_for_timeout(300)
        nav(page, "History")
        # Designed behaviour (dashboard.ts navigate/loadHistory): the off-route request is
        # cancelled and History reloads from page 1; the late page-2 body must not be applied.
        expect(page.locator("#page-number")).to_have_text("Page 1")
        expect(page.locator("#history-snapshot")).to_contain_text("· UTC")
        expect(first_stamp(page)).to_have_text("26 Mar 2026, 00:15:00")
        page.locator("#timezone").select_option("Asia/Jakarta")
        expect(first_stamp(page)).to_have_text("26 Mar 2026, 07:15:00")
        expect(page.locator("#history-snapshot")).to_contain_text("· WIB")
        page.get_by_role("button", name="Next", exact=True).click()
        expect(page.locator("#page-number")).to_have_text("Page 2")
        expect(first_stamp(page)).to_have_text("26 Mar 2026, 09:45:00")
        assert not errors, errors
    finally:
        ctx.close()


def p3(browser, base):
    ctx = browser.new_context(viewport={"width": 768, "height": 1024})
    errors = []
    try:
        page = ctx.new_page()
        page.on("pageerror", lambda e: errors.append(str(e)))
        open_history_page2(page, base)
        before = (first_stamp(page).inner_text(), page.locator("#page-number").inner_text())
        failing = re.compile(r".*/api/v2/(market|candles|system/status|signals/latest).*")
        page.route(failing, lambda r: r.fulfill(status=503, body="synthetic 503"))
        # Let the dashboard's own poll loop hit the failing endpoints (no manual refresh,
        # which by design reloads History from page 1).
        page.wait_for_timeout(6000)
        after = (first_stamp(page).inner_text(), page.locator("#page-number").inner_text())
        assert after == before, f"poll-time 503 changed cached History {before} -> {after}"
        page.locator("#timezone").select_option("UTC")
        expect(first_stamp(page)).to_have_text("26 Mar 2026, 02:45:00")
        notice = page.locator("#notice").inner_text()
        page.get_by_role("button", name="Refresh from server", exact=True).click()
        page.wait_for_timeout(500)
        results.append(("P3b manual Refresh during main 503", "INFO page=%s first=%s header=%s" % (
            page.locator("#page-number").inner_text(), first_stamp(page).inner_text() if page.locator("#history-results tbody tr").count() else "-",
            page.locator("#history-snapshot").inner_text())))
        page.unroute(failing)
        assert not errors, errors
        results.append(("P3 notice text during main 503", f"INFO {notice!r}"))
    finally:
        ctx.close()


def p4(browser, base):
    ctx = browser.new_context()
    try:
        page = ctx.new_page()
        page.goto(base)
        for name in ["Overview", "Signals", "History", "Research", "System"]:
            nav(page, name)
            for b in page.locator("button:visible").all():
                label = (b.get_attribute("aria-label") or "") + " " + b.inner_text()
                assert not ORDER_WORDS.search(label), f"{name}: actionable control {label!r}"
        assert page.locator("form").count() == 0, "form element present"
        api = page.request.get(base + "/openapi.json").json()
        methods = {m for p in api["paths"].values() for m in p}
        assert methods == {"get"}, methods
        for path in api["paths"]:
            r = page.request.post(base + path)
            assert r.status in (404, 405), (path, r.status)
        market = ctx.new_page()
        market.goto(base + "/market-data")
        assert market.locator("form").count() == 0
        text = market.locator("body").inner_text()
        assert "Execution disabled" in text, "missing execution-disabled banner"
    finally:
        ctx.close()


if __name__ == "__main__":
    ap = ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:3000")
    ap.add_argument("--chromium", required=True)
    a = ap.parse_args()
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=a.chromium)
        print("chromium", browser.version)
        check("P1 diagnostic 503 concurrent with live History", lambda: p1(browser, a.base))
        check("P2 held History released off-route + tz change (late body discarded)", lambda: p2(browser, a.base))
        check("P3 main-bundle 503 bursts keep cached History", lambda: p3(browser, a.base))
        check("P4 non-actionable DOM and read-only API", lambda: p4(browser, a.base))
        browser.close()
    w = max(len(n) for n, _ in results)
    for n, r in results:
        print(f"{n:<{w}}  {r}")
    raise SystemExit(1 if any(r.startswith("FAIL") for _, r in results) else 0)
