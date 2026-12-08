"""Check the read-only Phase 05C view against a served synthetic journal."""

from argparse import ArgumentParser
import shutil

from playwright.sync_api import expect, sync_playwright

PATH = "/api/market-data/v1/snapshot"


def run(browser, base):
    page = browser.new_page(viewport={"width": 390, "height": 844})
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(base)
    link = page.get_by_role("link", name="Market data", exact=True)
    expect(link).to_be_visible()
    link.click()
    expect(page.get_by_role("heading", name="XAUUSD market data")).to_be_visible()
    expect(page.locator("#feed-environment")).to_have_text("SYNTHETIC")
    expect(page.get_by_text("Provider qualification pending · Execution disabled")).to_be_visible()
    expect(page.locator("#feed-coverage")).to_contain_text("Generated fixture")
    expect(page.locator("#feed-chart")).to_be_visible()
    with page.expect_response(lambda response: PATH + "?frame=M15" in response.url) as result:
        page.get_by_role("combobox", name="Timeframe").select_option("M15")
    assert result.value.json()["frame"] == "M15"
    expect(page.locator("#feed-candle")).to_contain_text("Bid O")
    assert page.evaluate("document.documentElement.scrollWidth === innerWidth")
    assert page.request.post(base + PATH).status == 405
    page.route("**" + PATH + "?*", lambda route: route.fulfill(status=503))
    expect(page.get_by_role("status")).to_have_text("Market data request failed.")
    expect(page.locator("#feed-chart")).to_be_hidden()
    expect(page.locator("#feed-bid")).to_have_text("—")
    assert not errors, errors
    page.close()


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--base", default="http://127.0.0.1:3000")
    parser.add_argument("--chromium", default=shutil.which("chromium"))
    args = parser.parse_args()
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=args.chromium)
        run(browser, args.base)
    print("Phase 05C market data browser verification passed")
