"""Second independent adversarial suite for HDR2 WINPREP R2 (JForex side).

The unmodified ``scripts/JForexHistoryExport.java`` is compiled together with this
QA's own ``IqaDriver.java`` (reflection proxies only) and run as a real JVM process.
Python then tampers with the export folder and the sibling commitment store and
re-runs both the Java writer and the Python reader (``inventory``) in normal and
launcher-recovery mode.

API: set IQA2_JFOREX_JAR to the official JForex-API-2.13.99.jar. Without it a minimal
interface stub written for this QA is compiled; stub results establish exporter
behaviour against the interfaces it calls, not vendor compatibility.
"""

from collections import Counter
import hashlib
import os
from pathlib import Path
import re
import shutil
import subprocess
from datetime import datetime, timezone

import pytest

from scripts import validate_broker_history as vb
from scripts.windows import inventory as inv

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
SESSION = "3f2b8c1e-9a4d-4c2e-8b1a-6d5e4f3a2b1c"
BUILD = "3.6.51"
HOUR = 3_600_000
MONTH = ("2020-01-01T00:00:00Z", "2020-02-01T00:00:00Z")
PILOT = ("2023-03-13T14:00:00Z", "2023-03-13T15:00:00Z")
TOKENS = {"Full": "ACQUIRE-2020-01-TO-2026-11", "Pilot": "ACQUIRE-BOUNDED-PILOT",
          "Probe": "ACQUIRE-HISTORICAL-PROBE"}
STUB = {
    "Configurable": "import java.lang.annotation.*; @Retention(RetentionPolicy.RUNTIME) "
                    "@Target(ElementType.FIELD) public @interface Configurable { String value(); }",
    "JFException": "public class JFException extends Exception { public JFException(String m) { super(m); } }",
    "Instrument": "public enum Instrument { XAUUSD, EURUSD }",
    "Period": "public enum Period { ONE_MIN }",
    "IBar": "public interface IBar {}",
    "IAccount": "public interface IAccount {}",
    "IMessage": "public interface IMessage {}",
    "ITick": "public interface ITick { long getTime(); double getBid(); double getAsk(); "
             "double getBidVolume(); double getAskVolume(); }",
    "IConsole": "public interface IConsole { java.io.PrintStream getOut(); java.io.PrintStream getErr(); }",
    "IHistory": "public interface IHistory { java.util.List<ITick> getTicks(Instrument i, long f, long t) "
                "throws JFException; }",
    "IContext": "public interface IContext { java.io.File getFilesDir(); java.util.Set<Instrument> "
                "getSubscribedInstruments(); IConsole getConsole(); IHistory getHistory(); "
                "boolean isStopped(); void stop(); }",
    "IStrategy": "public interface IStrategy { void onStart(IContext c) throws JFException; "
                 "void onTick(Instrument i, ITick t) throws JFException; void onBar(Instrument i, Period p, "
                 "IBar a, IBar b) throws JFException; void onMessage(IMessage m) throws JFException; "
                 "void onAccount(IAccount a) throws JFException; void onStop() throws JFException; }",
}


def epoch(text):
    return int(datetime.fromisoformat(text.replace("Z", "+00:00")).timestamp() * 1000)


@pytest.fixture(scope="session")
def java(tmp_path_factory):
    if not shutil.which("javac"):
        pytest.skip("JDK not available")
    work = tmp_path_factory.mktemp("iqa2-java")
    api = os.environ.get("IQA2_JFOREX_JAR")
    if not api:
        package = work / "stub" / "com" / "dukascopy" / "api"
        package.mkdir(parents=True)
        for name, body in STUB.items():
            (package / f"{name}.java").write_text("package com.dukascopy.api; " + body + "\n")
        subprocess.run(["javac", "-d", str(work / "api"), *map(str, package.glob("*.java"))], check=True)
        api = str(work / "api")
    classes = work / "classes"
    subprocess.run(["javac", "--release", "11", "-cp", api, "-d", str(classes),
                    str(REPO / "scripts" / "JForexHistoryExport.java"), str(HERE / "IqaDriver.java")], check=True)
    legacy = work / "legacy"
    subprocess.run(["javac", "--release", "8", "-cp", api, "-d", str(legacy),
                    str(REPO / "scripts" / "JForexHistoryProbe.java")], check=True,
                   stderr=subprocess.DEVNULL)
    subprocess.run(["javac", "--release", "11", "-cp", api, "-d", str(legacy),
                    str(HERE / "IqaDriver.java")], check=True)
    return {"api": api, "classes": str(classes), "legacy": str(legacy),
            "mode": "vendor" if os.environ.get("IQA2_JFOREX_JAR") else "stub"}


class Desk:
    """One synthetic desktop: a strategy files root, an approvals folder and an outside folder."""

    def __init__(self, java, base, folder="iqa2-month", window=MONTH, stage="Full"):
        self.java, self.folder, self.window, self.stage = java, folder, window, stage
        self.files = (base / "files").resolve()
        self.files.mkdir(parents=True, exist_ok=True)
        self.approvals = base / "approvals"
        self.approvals.mkdir(exist_ok=True)
        self.export = self.files / folder
        self.store = self.files / (folder + ".jforex-commitment")
        start, end = (epoch(x) for x in window)
        self.start, self.end = start, end
        self.approval = self.approvals / (folder + ".approval")
        self.approval.write_text(
            "schema=1\nsource=JForex\nsymbol=XAU/USD\nenvironment=DEMO\nstage=" + stage
            + "\napproval=" + TOKENS[stage] + "\nroot=" + str(self.files) + "\nfolder=" + folder
            + "\nstart_epoch_ms=" + str(start) + "\nend_epoch_ms=" + str(end) + "\nchunk_ms=3600000"
            + "\nsession_id=" + SESSION + "\nclient_build=" + BUILD + "\napi_version=2.13.99\n",
            encoding="utf-8")

    def run(self, stop_after=-1, files=None, **override):
        fields = {"startUtc": self.window[0], "endUtc": self.window[1], "folder": self.folder,
                  "environment": "DEMO", "clientBuild": BUILD, "apiVersion": "2.13.99",
                  "sessionId": SESSION, "stage": self.stage, "approvalFile": str(self.approval), **override}
        result = subprocess.run(
            ["java", "-cp", os.pathsep.join([self.java["api"], self.java["classes"]]), "IqaDriver",
             "JForexHistoryExport", str(files or self.files), str(stop_after),
             *(f"{k}={v}" for k, v in fields.items())],
            capture_output=True, text=True, check=True, timeout=300)
        line = [x for x in result.stdout.splitlines() if x.startswith("IQA2 ")][-1]
        calls = int(re.search(r"calls=(\d+)", line).group(1))
        first = re.search(r"first=(\S+)", line).group(1)
        return {"calls": calls, "first": None if first == "-" else int(first), "line": line}

    def key(self, hour):
        lower = self.start + hour * HOUR
        return f"{lower:013d}_{min(lower + HOUR, self.end):013d}"

    def artifacts(self, hour):
        return [self.export / (self.key(hour) + s) for s in (".receipt", ".sealed", ".csv")]

    def records(self, hour):
        return [self.store / (self.key(hour) + s) for s in (".prepared", ".committed")]

    def snapshot(self):
        found = {}
        for base in (self.export, self.store):
            if base.exists():
                for path in sorted(base.rglob("*")):
                    if path.is_file() and path.name != ".capture.lock":
                        found[str(path.relative_to(self.files))] = hashlib.sha256(path.read_bytes()).hexdigest()
        return found

    def inventory(self, recovery=False):
        try:
            inv.inventory(self.export, "jforex", audit=True, recovery=recovery)
            return "ACCEPT"
        except (ValueError, KeyError, OSError):
            return "REFUSE"

    def replay(self):
        try:
            list(vb.jforex_sources(self.export, Counter()))
            return "ACCEPT"
        except (ValueError, KeyError, OSError):
            return "REFUSE"


def committed_desk(java, tmp_path, hours=3):
    desk = Desk(java, tmp_path)
    result = desk.run(stop_after=hours)
    assert result["calls"] == hours, result
    if desk.store.exists() or not os.environ.get("IQA2_BASELINE"):
        assert sorted(p.name for p in desk.store.glob("*.committed")) == [
            desk.key(h) + ".committed" for h in range(hours)]
    return desk


def assert_refused(desk, inventory_modes=(False, True)):
    before = desk.snapshot()
    result = desk.run(stop_after=-1)
    assert result["calls"] == 0, result
    assert desk.snapshot() == before, "refusal changed export or store bytes"
    for mode in inventory_modes:
        assert desk.inventory(recovery=mode) == "REFUSE", f"inventory recovery={mode} accepted"
    assert desk.replay() == "REFUSE"
    assert desk.snapshot() == before
    return result


# --------------------------------------------------------------------------- control

def test_control_resume_requests_only_the_next_hour(java, tmp_path):
    desk = committed_desk(java, tmp_path)
    assert desk.inventory() == "ACCEPT" and desk.inventory(recovery=True) == "ACCEPT" and desk.replay() == "ACCEPT"
    result = desk.run(stop_after=1)
    assert result["calls"] == 1 and result["first"] == desk.start + 3 * HOUR, result


def test_completed_pilot_is_not_requested_again(java, tmp_path):
    desk = Desk(java, tmp_path, folder="iqa2-pilot", window=PILOT, stage="Pilot")
    assert desk.run()["calls"] == 1
    assert desk.inventory() == "ACCEPT"
    assert desk.run()["calls"] == 0
    for path in desk.artifacts(0):
        path.unlink()
    assert_refused(desk)


# --------------------------------------------------------------------------- missing / partial evidence

@pytest.mark.parametrize("hours", [[2], [1, 2], [0, 1, 2]])
def test_committed_tail_deletion_is_refused(java, tmp_path, hours):
    desk = committed_desk(java, tmp_path)
    for hour in hours:
        for path in desk.artifacts(hour):
            path.unlink()
    assert_refused(desk)


@pytest.mark.parametrize("suffix", [".receipt", ".sealed", ".csv"])
def test_single_artifact_of_final_hour_deleted_is_refused(java, tmp_path, suffix):
    desk = committed_desk(java, tmp_path)
    (desk.export / (desk.key(2) + suffix)).unlink()
    assert_refused(desk)


@pytest.mark.parametrize("damage", ["csv-truncated", "csv-empty", "receipt-truncated", "seal-truncated"])
def test_partially_persisted_artifact_is_refused(java, tmp_path, damage):
    desk = committed_desk(java, tmp_path)
    kind, how = damage.split("-")
    path = desk.export / (desk.key(1) + "." + {"csv": "csv", "receipt": "receipt", "seal": "sealed"}[kind])
    data = path.read_bytes()
    path.write_bytes(data[: len(data) // 2] if how == "truncated" else b"")
    assert_refused(desk)


def test_hours_reordered_is_refused(java, tmp_path):
    desk = committed_desk(java, tmp_path)
    a, b = desk.artifacts(0), desk.artifacts(1)
    for x, y in zip(a, b):
        xb, yb = x.read_bytes(), y.read_bytes()
        x.write_bytes(yb)
        y.write_bytes(xb)
    assert_refused(desk)


def test_artifact_only_forgery_with_consistent_digests_is_refused(java, tmp_path):
    desk = committed_desk(java, tmp_path)
    receipt, seal, csv = desk.artifacts(2)
    lower = desk.start + 2 * HOUR
    fake = csv.read_bytes() + f"{lower + 5000},1600.0,1600.25,1.0,2.0\n".encode()
    fields = receipt.read_text().strip().split(",")
    fields[2], fields[4] = str(int(fields[2]) + 1), str(lower + 5000)
    fields[5], fields[6] = str(len(fake)), hashlib.sha256(fake).hexdigest()
    csv.write_bytes(fake)
    receipt.write_text(",".join(fields) + "\n")
    seal.write_text(",".join(fields) + "\n")
    assert_refused(desk)


# --------------------------------------------------------------------------- retained store damage

@pytest.mark.parametrize("damage", ["store-deleted", "scope-deleted", "final-committed-and-prepared",
                                    "middle-committed", "middle-prepared", "foreign-record",
                                    "forged-next-record", "head-substituted", "scope-edited"])
def test_store_damage_is_refused(java, tmp_path, damage):
    desk = committed_desk(java, tmp_path)
    if damage == "store-deleted":
        shutil.rmtree(desk.store)
    elif damage == "scope-deleted":
        (desk.store / "scope").unlink()
    elif damage == "final-committed-and-prepared":
        for path in desk.records(2):
            path.unlink()
    elif damage == "middle-committed":
        desk.records(1)[1].unlink()
    elif damage == "middle-prepared":
        desk.records(1)[0].unlink()
    elif damage == "foreign-record":
        (desk.store / "notes.txt").write_text("foreign")
    elif damage == "forged-next-record":
        last = desk.records(2)[1].read_text().split()
        (desk.store / (desk.key(3) + ".committed")).write_text(
            f"4 {desk.key(3)} {hashlib.sha256(desk.records(2)[1].read_bytes()).hexdigest()} {last[3]}\n")
    elif damage == "head-substituted":
        record = desk.records(1)[1]
        parts = record.read_text().split()
        parts[2] = "0" * 64
        record.write_text(" ".join(parts) + "\n")
    elif damage == "scope-edited":
        scope = desk.store / "scope"
        scope.write_bytes(scope.read_bytes().replace(b"stage=Full", b"stage=Pilot"))
    assert_refused(desk)
    if damage == "store-deleted":
        assert not desk.store.exists(), "commitment store was re-created"


def test_final_committed_record_lost_completes_from_retained_intent(java, tmp_path):
    """Indistinguishable from a cut before the final commitment: completion uses the
    retained exact intent and the committed bytes, with no request for that hour."""
    desk = committed_desk(java, tmp_path)
    csv = desk.artifacts(2)[2].read_bytes()
    desk.records(2)[1].unlink()
    assert desk.inventory() == "REFUSE" and desk.inventory(recovery=True) == "ACCEPT"
    result = desk.run(stop_after=1)
    assert result["calls"] == 1 and result["first"] == desk.start + 3 * HOUR, result
    assert desk.artifacts(2)[2].read_bytes() == csv and desk.records(2)[1].is_file()


def make_stale_pair(java, tmp_path):
    desk = committed_desk(java, tmp_path, hours=2)
    saved = tmp_path / "saved"
    shutil.copytree(desk.export, saved / "export")
    shutil.copytree(desk.store, saved / "store")
    assert desk.run(stop_after=1)["calls"] == 1
    return desk, saved


def test_stale_store_over_current_artifacts_is_refused(java, tmp_path):
    desk, saved = make_stale_pair(java, tmp_path)
    shutil.rmtree(desk.store)
    shutil.copytree(saved / "store", desk.store)
    assert_refused(desk)


def test_stale_artifacts_over_current_store_is_refused(java, tmp_path):
    desk, saved = make_stale_pair(java, tmp_path)
    shutil.rmtree(desk.export)
    shutil.copytree(saved / "export", desk.export)
    assert_refused(desk)


def test_observation_coordinated_rollback_requests_the_hour_again(java, tmp_path):
    desk, saved = make_stale_pair(java, tmp_path)
    for name, target in (("export", desk.export), ("store", desk.store)):
        shutil.rmtree(target)
        shutil.copytree(saved / name, target)
    result = desk.run(stop_after=1)
    assert result["calls"] == 1 and result["first"] == desk.start + 2 * HOUR  # out-of-model, by design


def test_deleted_export_with_retained_store_never_reacquires(java, tmp_path):
    desk = committed_desk(java, tmp_path)
    store = desk.snapshot()
    store = {k: v for k, v in store.items() if k.startswith(desk.store.name)}
    shutil.rmtree(desk.export)
    result = desk.run()
    assert result["calls"] == 0, result
    assert not (desk.export / "request.txt").exists() and not (desk.export / "session.txt").exists()
    assert {k: v for k, v in desk.snapshot().items() if k.startswith(desk.store.name)} == store


# --------------------------------------------------------------------------- interrupted publication boundaries

def in_progress(desk, hour):
    lower = desk.start + hour * HOUR
    return f"{lower},{lower + HOUR},0,,,0,,IN_PROGRESS,0,0,0\n"


def rewind(desk, hour, state):
    """Rebuild the on-disk state the exporter leaves at each publication boundary of
    ``hour`` (exporter order: IN_PROGRESS receipt, staging, prepared, sealed, csv
    move, final receipt, committed)."""
    receipt, seal, csv = desk.artifacts(hour)
    prepared, committed = desk.records(hour)
    part = csv.with_suffix(".csv.part")
    final_bytes = csv.read_bytes()
    order = ["inprogress", "staging", "prepared", "sealed", "moved", "receipt", "committed"]
    level = order.index(state)
    committed.unlink()
    if level < order.index("receipt"):
        receipt.write_text(in_progress(desk, hour))
    if level < order.index("moved"):
        csv.rename(part)
    if level < order.index("sealed"):
        seal.unlink()
    if level < order.index("prepared"):
        prepared.unlink()
    if level < order.index("staging"):
        part.unlink()
    return final_bytes


@pytest.mark.parametrize("state", ["inprogress", "staging", "prepared", "sealed", "moved", "receipt"])
def test_interrupted_boundary_recovers_without_reacquiring_retained_intent(java, tmp_path, state):
    desk = committed_desk(java, tmp_path)
    payload = rewind(desk, 2, state)
    earlier = {k: v for k, v in desk.snapshot().items() if desk.key(0) in k or desk.key(1) in k}
    result = desk.run(stop_after=1)
    assert result["calls"] == 1
    if state in ("inprogress", "staging"):
        # No retained intent: the hour is requested again; prior staging is archived, not lost.
        assert result["first"] == desk.start + 2 * HOUR
        if state == "staging":
            archived = [p.read_bytes() for p in (desk.export / "interrupted").iterdir() if desk.key(2) in p.name]
            assert payload in archived
    else:
        # Retained exact intent: completed from the staged or published bytes, next hour requested.
        assert result["first"] == desk.start + 3 * HOUR
        assert desk.artifacts(2)[2].read_bytes() == payload
    assert {k: v for k, v in desk.snapshot().items() if desk.key(0) in k or desk.key(1) in k} == earlier
    assert desk.inventory() == "ACCEPT"


@pytest.mark.parametrize("state", ["prepared", "sealed", "moved", "receipt"])
@pytest.mark.parametrize("loss", ["earlier-csv", "intended-payload"])
def test_interrupted_boundary_plus_evidence_loss_is_refused(java, tmp_path, state, loss):
    desk = committed_desk(java, tmp_path)
    rewind(desk, 2, state)
    if loss == "earlier-csv":
        desk.artifacts(0)[2].unlink()
    else:
        csv = desk.artifacts(2)[2]
        (csv if csv.exists() else csv.with_suffix(".csv.part")).unlink()
    assert_refused(desk)


# --------------------------------------------------------------------------- archive redirection / containment

def test_symlinked_interruption_archive_is_refused_before_moving_staging(java, tmp_path):
    desk = committed_desk(java, tmp_path)
    rewind(desk, 2, "staging")
    part = desk.export / (desk.key(2) + ".csv.part")
    staged = part.read_bytes()
    outside = tmp_path / "outside"
    outside.mkdir()
    archive = desk.export / "interrupted"
    if archive.exists():
        shutil.rmtree(archive)
    archive.symlink_to(outside, target_is_directory=True)
    assert desk.run()["calls"] == 0
    assert part.read_bytes() == staged and list(outside.iterdir()) == []


def test_symlinked_store_interrupted_and_store_paths_are_refused(java, tmp_path):
    desk = committed_desk(java, tmp_path)
    outside = tmp_path / "outside"
    outside.mkdir()
    real = tmp_path / "real-store"
    shutil.move(str(desk.store), real)
    desk.store.symlink_to(real, target_is_directory=True)
    assert desk.run()["calls"] == 0
    assert desk.inventory() == "REFUSE"


def test_symlinked_files_root_is_refused(java, tmp_path):
    desk = committed_desk(java, tmp_path)
    alias = tmp_path / "alias"
    alias.symlink_to(desk.files, target_is_directory=True)
    assert desk.run(files=alias)["calls"] == 0


def test_occupied_archive_path_and_traversal_are_refused(java, tmp_path):
    desk = committed_desk(java, tmp_path)
    rewind(desk, 2, "staging")
    archive = desk.export / "interrupted"
    if archive.exists():
        shutil.rmtree(archive)
    archive.write_text("occupied")
    assert desk.run()["calls"] == 0 and archive.read_text() == "occupied"
    assert desk.run(folder="../outside")["calls"] == 0


# --------------------------------------------------------------------------- retired legacy entry point

@pytest.mark.parametrize("day", ["", "2020-03-09", "2021-11-08", "2026-11-30"])
def test_retired_legacy_probe_issues_no_history_request(java, tmp_path, day):
    files = tmp_path / "files"
    files.mkdir()
    result = subprocess.run(
        ["java", "-cp", os.pathsep.join([java["api"], java["legacy"]]), "IqaDriver", "JForexHistoryProbe",
         str(files), "-1", f"day={day}", "approval=ACQUIRE-BOUNDED-PILOT", "environment=DEMO"],
        capture_output=True, text=True, check=True, timeout=120)
    assert "IQA2 calls=0 " in result.stdout and "AUTHORIZATION_REQUIRED" in result.stdout
    assert list(files.iterdir()) == []


def test_api_mode_is_recorded(java):
    print("IQA2-JAVA-API", java["mode"])
