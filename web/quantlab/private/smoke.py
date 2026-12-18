"""Optional developer smoke test. Requires Playwright and Chromium."""
from http.client import HTTPConnection
import shutil
import subprocess
import sys

from playwright.sync_api import sync_playwright
from owner import ADDRESS, URL, active


def control(command):
    subprocess.run([sys.executable, "-I", "owner.py", command], check=True)


if __name__ == "__main__":
    if active():
        sys.exit("Stop existing demo before testing")
    control("start")
    try:
        control("restart")
        control("status")
        for method, path, headers, status in [
            ("POST", "/stop", {}, 403),
            ("GET", "/status", {"Host": "external.example"}, 403),
            ("GET", "/owner.py", {}, 404),
        ]:
            client = HTTPConnection(*ADDRESS)
            client.request(method, path, headers=headers)
            assert client.getresponse().status == status
            client.close()
        with sync_playwright() as p:
            browser = p.chromium.launch(executable_path=shutil.which("chromium"))
            page = browser.new_page()
            urls = []
            page.on("request", lambda req: urls.append(req.url))
            page.goto(URL)
            page.wait_for_selector("#state:has-text('ONLINE')")
            for frame, side in [("M5", "BUY"), ("M15", "SELL")]:
                page.get_by_role("button", name=frame).click()
                assert side in page.inner_text("#signal")
                assert page.locator("polyline").count() == 1
            assert page.locator("tbody tr").count() == 2
            page.click("#stop")
            page.wait_for_selector("#state:has-text('STOPPED')")
            assert not active()
            assert all(url.startswith(URL + "/") for url in urls)
            browser.close()
    finally:
        control("stop")
