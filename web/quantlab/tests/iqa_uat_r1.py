"""Independent QA (Phase 05B-UAT-R1) · adversarial checks on the UAT-01 remediation delta.

Ditulis terpisah dari `history_timezone.py` milik owner: tidak memakai helper-nya,
memeriksa seluruh baris halaman (bukan hanya baris pertama), mengukur bahwa History
langsung benar pada event `hashchange` yang sama (tanpa menunggu jaringan), dan
menguji respons tertunda/tak berurutan saat History tersembunyi.

Jalankan terhadap fixture v2 reguler (port 3000) dan fixture expired (port 3001).
Gunakan `--expect-defect` untuk menjalankan skenario UAT-01 terhadap kandidat asli dan
memastikan tes ini memang mendeteksi defect tersebut.
"""

from argparse import ArgumentParser
from datetime import datetime, timedelta
import json
from pathlib import Path
import re
import shutil

from playwright.sync_api import Error as PlaywrightError, expect, sync_playwright

STAMP = re.compile(r"\d{2} [A-Z][a-z]{2} \d{4}, \d{2}:\d{2}:\d{2}")
ZONE_LABEL = {"Asia/Jakarta": "WIB", "UTC": "UTC"}
SIGNAL_ID = "ce67e602e584270a6441007c8de51c4cf5244697e6b86671455c543573445177"
ROUTES = ["Overview", "Signals", "History", "Research", "System"]
VIEWPORTS = [
    ("desktop-1440x900", dict(viewport={"width": 1440, "height": 900})),
    ("mobile-390x844", dict(viewport={"width": 390, "height": 844}, device_scale_factor=3,
                            is_mobile=True, has_touch=True)),
    ("mobile-360x800", dict(viewport={"width": 360, "height": 800}, device_scale_factor=3,
                            is_mobile=True, has_touch=True)),
]


def parse(stamp):
    return datetime.strptime(stamp, "%d %b %Y, %H:%M:%S")


class Session:
    def __init__(self, browser, base, options, log):
        self.base, self.log = base, log
        self.context = browser.new_context(**options)
        self.page = self.context.new_page()
        self.errors, self.history_requests, self.qualifications = [], [], set()
        self.page.on("pageerror", lambda error: self.errors.append(str(error)))
        self.expected_503 = 0
        self.page.on("console", self._console)
        self.page.on("request", self._request)
        self.page.on("response", self._response)

    def _console(self, msg):
        if msg.type != "error":
            return
        # OBS-01: /health sengaja menjawab HTTP 503 saat blocked; Chromium mencatatnya di console.
        if "status of 503" in msg.text:
            self.expected_503 += 1
        else:
            self.errors.append(msg.text)

    def _request(self, request):
        if "/signals/history?" in request.url:
            self.history_requests.append(request.url)

    def _response(self, response):
        if "/api/v2/" not in response.url:
            return
        try:
            self._collect(response.json())
        except Exception:  # noqa: BLE001 - aborted or non-JSON responses carry no payload to scan.
            pass

    def _collect(self, value):
        if isinstance(value, dict):
            for key, item in value.items():
                if key == "historical_qualification":
                    self.qualifications.add(item)
                self._collect(item)
        elif isinstance(value, list):
            for item in value:
                self._collect(item)

    def close(self):
        self.page.unroute_all(behavior="ignoreErrors")
        self.context.close()

    def go(self, name):
        p = self.page
        link = p.get_by_role("navigation").get_by_role("link", name=name, exact=True)
        if p.viewport_size["width"] < 740:
            box = link.bounding_box()
            assert box and box["width"] >= 44 and box["height"] >= 44, (name, box)
            assert box["x"] >= 0 and box["x"] + box["width"] <= p.viewport_size["width"], (name, box)
            link.tap()
        else:
            link.click()
        expect(p.locator(f"#{name.lower()}")).to_be_visible()
        expect(link).to_have_attribute("aria-current", "page")

    def go_sync(self, name):
        """Ganti route lalu baca DOM History di handler hashchange yang sama, tanpa menunggu apa pun."""
        return self.page.evaluate("""async (target) => {
            const done = new Promise(r => addEventListener('hashchange', r, {once: true}));
            location.hash = target;
            await done;
            const rows = [...document.querySelectorAll('#history-results tbody tr')];
            return {
              hidden: document.getElementById('history').hidden,
              header: document.getElementById('history-snapshot').textContent,
              page: document.getElementById('page-number').textContent,
              stamps: rows.map(r => r.cells[2].textContent),
            };
        }""", "#" + name.lower())

    def rows(self):
        return self.page.locator("#history-results tbody tr").evaluate_all(
            "rows => rows.map(r => [...r.cells].slice(0, 4).map(c => c.textContent))")

    def no_overflow(self, where):
        width = self.page.evaluate("[document.documentElement.scrollWidth, innerWidth]")
        assert width[0] <= width[1], (where, width)

    def assert_safe(self, where):
        p = self.page
        chip = p.locator("#feed-chip").inner_text()
        assert chip != "Feed healthy", (where, chip)
        text = p.locator("body").inner_text()
        unqualified = re.findall(r"(?<!NOT )(?<!NOT_)(?<!No )\bQUALIFIED\b", text, re.I)
        assert not [w for w in unqualified if w.isupper()], (where, unqualified)
        assert not re.search(r"(?<!IN)\bELIGIBLE\b", text), (where, "ELIGIBLE visible in blocked fixture")
        expect(p.locator(".scope-badge")).to_have_text("EXPERIMENTAL")


def open_page2(s, zone):
    p = s.page
    p.goto(s.base)
    expect(p.locator("#timezone")).to_have_value(zone)
    expect(p.locator("#feed-chip")).not_to_have_text("Connecting")
    s.go("History")
    p.locator("#history-frame").select_option("M15")
    p.locator("#history-strategy").select_option("S01")
    expect(p.locator("#history-results tbody tr").first).to_contain_text("S01 · M15")
    p.get_by_role("button", name="Next", exact=True).click()
    expect(p.locator("#page-number")).to_have_text("Page 2")
    expect(p.locator("#history-snapshot")).to_contain_text(" · Journal order · " + ZONE_LABEL[zone])
    return p.locator("#history-snapshot").inner_text().rsplit(" · ", 1)[0]


def check_detail(s, stamp, zone_label, deadline):
    p = s.page
    p.locator("#history-results tbody tr").first.get_by_role("button").click()
    dialog = p.get_by_role("dialog")
    expect(dialog).to_be_visible()

    def dd(name):
        return dialog.get_by_text(name, exact=True).locator("xpath=following-sibling::dd")

    expect(dd("Published at")).to_have_text(f"{stamp} {zone_label}")
    expect(dd("Candle closed at")).to_have_text(f"{stamp} {zone_label}")
    expect(dd("Entry deadline")).to_have_text(f"{deadline} {zone_label}")
    expect(dd("Published direction")).to_have_text("NO TRADE")
    expect(dd("Signal ID")).to_have_text(SIGNAL_ID)
    p.keyboard.press("Escape")
    expect(dialog).not_to_be_visible()


def uat01_scenario(s, name, shots):
    """Skenario owner persis: History S01 M15 Page 2 → sembunyikan → UTC → kembali."""
    p = s.page
    snapshot = open_page2(s, "Asia/Jakarta")
    wib = s.rows()
    assert len(wib) == 10, len(wib)
    assert wib[0][2] == "26 Mar 2026, 09:45:00", wib[0]
    check_detail(s, "26 Mar 2026, 09:45:00", "WIB", "26 Mar 2026, 09:45:05")
    s.go("System")
    expect(p.locator("#history")).to_be_hidden()
    s.history_requests.clear()
    p.locator("#timezone").select_option("UTC")
    expect(p.locator("#system-grid")).to_contain_text("29 Mar 2026, 07:25:00 UTC")
    instant = s.go_sync("History")
    s.log.append({"viewport": name, "check": "UAT-01 immediate repaint", "dom_on_hashchange": instant})
    assert instant["stamps"][:1] == ["26 Mar 2026, 02:45:00"], instant
    assert instant["header"] == f"{snapshot} · UTC", instant
    assert instant["page"] == "Page 2", instant
    utc = s.rows()
    assert len(utc) == len(wib)
    for before, after in zip(wib, utc):
        assert before[0] == after[0] and before[1] == after[1] and before[3] == after[3], (before, after)
        assert parse(before[2]) - parse(after[2]) == timedelta(hours=7), (before, after)
    expect(p.locator("#history-frame")).to_have_value("M15")
    expect(p.locator("#history-strategy")).to_have_value("S01")
    check_detail(s, "26 Mar 2026, 02:45:00", "UTC", "26 Mar 2026, 02:45:05")
    assert not s.history_requests, s.history_requests
    s.no_overflow(name + " history page 2 UTC")
    p.screenshot(path=str(shots / f"{name}-history-p2-utc.png"), full_page=False)
    return snapshot, wib, utc


def round_trip_and_repeat(s, name, snapshot, wib, utc):
    p = s.page
    tz = p.locator("#timezone")
    # Toggle berulang saat History tersembunyi; jumlah ganjil → akhir WIB.
    s.go("Research")
    for zone in ["Asia/Jakarta", "UTC", "Asia/Jakarta", "UTC", "Asia/Jakarta"]:
        tz.select_option(zone)
    instant = s.go_sync("History")
    assert instant["stamps"] == [r[2] for r in wib], instant
    assert instant["header"] == f"{snapshot} · WIB", instant
    # Toggle berulang saat History terlihat.
    for zone, expected, label in [("UTC", utc, "UTC"), ("Asia/Jakarta", wib, "WIB"), ("UTC", utc, "UTC")]:
        tz.select_option(zone)
        assert s.rows() == expected
        expect(p.locator("#history-snapshot")).to_have_text(f"{snapshot} · {label}")
    # Lintas semua route lalu kembali, masih UTC dan Page 2.
    for route in ROUTES:
        s.go(route)
        s.no_overflow(f"{name} {route}")
        s.assert_safe(f"{name} {route}")
    s.go("History")
    assert s.rows() == utc
    expect(p.locator("#page-number")).to_have_text("Page 2")
    assert not s.history_requests, s.history_requests


def delayed_and_out_of_order(s, name):
    p = s.page
    tz = p.locator("#timezone")
    header = p.locator("#history-snapshot")
    held = []
    # (a) Dua request bertumpuk; yang lama (S01) dilepas paling akhir dan harus diabaikan.
    p.route("**/api/v2/signals/history?*", lambda route: held.append(route), times=2)
    p.get_by_role("button", name="Previous", exact=True).click()
    expect(header).to_have_text("Loading publication journal…")
    p.locator("#history-strategy").select_option("S02")
    for _ in range(50):
        if len(held) == 2:
            break
        p.wait_for_timeout(50)
    assert len(held) == 2, len(held)
    assert "strategy_id=S01" in held[0].request.url and "strategy_id=S02" in held[1].request.url
    tz.select_option("Asia/Jakarta")
    expect(header).to_have_text("Loading publication journal…")
    held[1].continue_()
    expect(p.locator("#history-results tbody tr").first).to_contain_text("S02 · M15")
    try:
        held[0].continue_()
    except PlaywrightError:
        pass  # Request sudah di-abort oleh RequestSlot; itulah yang diharapkan.
    p.wait_for_timeout(400)
    rows = s.rows()
    assert rows and all(r[0] == "S02 · M15" for r in rows), rows
    expect(p.locator("#page-number")).to_have_text("Page 1")
    assert header.inner_text().endswith(" · WIB")
    assert all(STAMP.fullmatch(r[2]) for r in rows)
    # (b) Respons tertunda saat History disembunyikan lalu timezone diganti.
    held.clear()
    p.route("**/api/v2/signals/history?*", lambda route: held.append(route), times=1)
    p.locator("#history-strategy").select_option("S01")
    for _ in range(50):
        if held:
            break
        p.wait_for_timeout(50)
    assert len(held) == 1
    s.go("System")
    tz.select_option("UTC")
    s.go("History")
    expect(p.locator("#history-results tbody tr").first).to_contain_text("S01 · M15")
    try:
        held[0].continue_()
    except PlaywrightError:
        pass
    p.wait_for_timeout(400)
    expect(header).to_contain_text(" · Journal order · UTC")
    expect(p.locator("#history-strategy")).to_have_value("S01")
    first = s.rows()[0]
    assert first[0] == "S01 · M15" and first[2] == "26 Mar 2026, 00:15:00", first
    s.log.append({"viewport": name, "check": "delayed/out-of-order",
                  "note": "History reloaded on return because the in-flight request was cancelled on route change"})


def reload_persistence(s):
    p = s.page
    tz = p.locator("#timezone")
    p.reload()
    expect(tz).to_have_value("UTC")
    expect(p.locator("#history-snapshot")).to_contain_text(" · UTC")
    assert p.evaluate("localStorage.getItem('quantlab-timezone')") == "UTC"
    tz.select_option("Asia/Jakarta")
    p.reload()
    expect(tz).to_have_value("Asia/Jakarta")
    expect(p.locator("#history-snapshot")).to_contain_text(" · WIB")
    expect(p.locator("#history-results tbody tr").first.locator("td").nth(2)).to_have_text("26 Mar 2026, 07:05:00")


def utc_first_round_trip(browser, base, name, options, log):
    """Mulai dari UTC tersimpan, lalu UTC → Asia/Jakarta saat History tersembunyi."""
    s = Session(browser, base, options, log)
    try:
        s.page.goto(base)
        s.page.evaluate("localStorage.setItem('quantlab-timezone', 'UTC')")
        snapshot = open_page2(s, "UTC")
        assert s.rows()[0][2] == "26 Mar 2026, 02:45:00"
        s.go("Signals")
        s.page.locator("#timezone").select_option("Asia/Jakarta")
        instant = s.go_sync("History")
        assert instant["stamps"][0] == "26 Mar 2026, 09:45:00", instant
        assert instant["header"] == f"{snapshot} · WIB", instant
        check_detail(s, "26 Mar 2026, 09:45:00", "WIB", "26 Mar 2026, 09:45:05")
        assert not s.errors, s.errors
    finally:
        s.close()


def blocked_fixture(browser, base, name, options, log):
    s = Session(browser, base, options, log)
    p = s.page
    try:
        p.goto(base)
        expect(p.locator("#feed-chip")).not_to_have_text("Connecting")
        health = p.request.get(base + "/health")
        assert health.status == 503 and health.json()["ok"] is False, health.status
        for zone in ["UTC", "Asia/Jakarta", "UTC"]:
            p.locator("#timezone").select_option(zone)
            for route in ROUTES:
                s.go(route)
                s.assert_safe(f"expired {name} {route} {zone}")
                s.no_overflow(f"expired {name} {route}")
        assert s.qualifications <= {"NOT_QUALIFIED"}, s.qualifications
        log.append({"viewport": name, "check": "expired fixture blocked",
                    "health_status": health.status, "chip": p.locator("#feed-chip").inner_text(),
                    "qualifications": sorted(s.qualifications)})
        assert not s.errors, s.errors
    finally:
        s.close()


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--base", default="http://127.0.0.1:3000")
    parser.add_argument("--expired-base", default="http://127.0.0.1:3001")
    parser.add_argument("--chromium", default=shutil.which("chromium"))
    parser.add_argument("--output", type=Path, default=Path("reports/phase_05b_uat_r1_iqa"))
    parser.add_argument("--expect-defect", action="store_true",
                        help="Jalankan hanya skenario UAT-01 dan sukses bila defect terdeteksi")
    args = parser.parse_args()
    shots = args.output / "screenshots"
    shots.mkdir(parents=True, exist_ok=True)
    log = []
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=args.chromium)
        log.append({"browser": browser.version})
        if args.expect_defect:
            s = Session(browser, args.base, VIEWPORTS[0][1], log)
            try:
                uat01_scenario(s, "original-desktop", shots)
            except AssertionError as error:
                print("UAT-01 defect reproduced:", str(error)[:300])
                return
            finally:
                s.close()
            raise SystemExit("UAT-01 defect NOT reproduced on this candidate")
        for name, options in VIEWPORTS:
            s = Session(browser, args.base, options, log)
            try:
                health = s.page.request.get(args.base + "/health")
                assert health.status == 503 and health.json()["ok"] is False
                snapshot, wib, utc = uat01_scenario(s, name, shots)
                round_trip_and_repeat(s, name, snapshot, wib, utc)
                delayed_and_out_of_order(s, name)
                reload_persistence(s)
                s.assert_safe(name + " after reload")
                assert s.qualifications == {"NOT_QUALIFIED"}, s.qualifications
                assert not s.errors, s.errors
                log.append({"viewport": name, "check": "regular fixture passed",
                            "qualifications": sorted(s.qualifications),
                            "chip": s.page.locator("#feed-chip").inner_text()})
            finally:
                s.close()
            utc_first_round_trip(browser, args.base, name, options, log)
            blocked_fixture(browser, args.expired_base, name, options, log)
            print(f"IQA UAT-R1 passed at {name}")
        browser.close()
    (args.output / "iqa_browser_evidence.json").write_text(json.dumps(log, indent=2, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
