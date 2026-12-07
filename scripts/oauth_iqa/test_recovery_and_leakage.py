"""IQA pemulihan: interupsi + token kedaluwarsa, crash sweep, duplikasi, integritas, backup, kebocoran."""
from copy import deepcopy
import json
import re

import pytest

from iqa_fixtures import SECRETS, Crash, Installation, no_browser
from scripts.low_storage import drive_diagnostic as diagnostic
from scripts.low_storage import oauth_windows as oauth
from scripts.low_storage.drive import AuthorizationExpired, RemoteError, Retryable
from scripts.low_storage.scan_drive_secrets import findings
from scripts.low_storage.storage import StorageError, canonical, drive_sha

MIB = 1024 * 1024


def _identity(saved):
    return {"folder": saved.get("folder"), "reservation_id": saved.get("reservation_id"),
            "plan": deepcopy(saved.get("plan"))}


def _assert_final(inst, identity=None):
    saved = inst.store.saved
    assert saved.get("published") is True
    plan_ids = set(saved["plan"]["ids"].values())
    assert set(inst.api.objects) == plan_ids | {saved["reservation_id"]}
    keys = [meta["appProperties"]["archiveKey"] for meta, _ in inst.api.objects.values()]
    assert len(keys) == len(set(keys))
    for role, size in (("empty", 0), ("one-byte", 1), ("multi-chunk", diagnostic.FIXTURE_BYTES)):
        assert len(inst.api.objects[saved["plan"]["ids"][role]][1]) == size
    if identity:
        assert _identity(saved) == identity


# --- Interupsi + kedaluwarsa token -----------------------------------------------------------

def test_interrupt_then_access_expiry_then_revocation_then_reauthorize_resume(tmp_path):
    inst = Installation(tmp_path).interrupted()
    identity = _identity(inst.store.saved)
    allocations = inst.api.next_id
    sessions = [r.get("session") for r in inst.store.saved["journal"]["objects"].values() if r.get("session")]
    assert len(sessions) == 1
    inst.api.valid.clear()                     # server-side access expiry
    inst.api.revoke()                          # and refresh revocation
    mutations = list(inst.api.mutations)
    with pytest.raises(AuthorizationExpired):
        inst.run("resume")
    assert inst.api.mutations == mutations and inst.browser_launches == 1
    assert inst.store.saved["token"]["expires"] == 0  # invalidated, not discarded
    assert inst.run("reauthorize") == "REAUTHORIZED_RECONCILED"
    assert inst.api.mutations == mutations
    assert inst.run("resume") == "SYNTHETIC_SHA256_VERIFIED"
    _assert_final(inst, identity)
    assert inst.api.next_id == allocations
    big = f"/{diagnostic.FIXTURE_BYTES}"
    used = {path.rsplit("/", 1)[-1] for method, path, _r, span in inst.api.calls
            if method == "PUT" and span and span.endswith(big)}
    assert used == {sessions[0].split("upload_id=")[1]}


def test_401_mid_chunk_resumes_from_confirmed_offset_with_same_session(tmp_path):
    inst = Installation(tmp_path).provisioned()
    count = {"put": 0}

    def second_chunk(method, path):
        if method == "PUT":
            count["put"] += 1
            return count["put"] == 2
        return False

    inst.api.fail_401 = second_chunk
    with pytest.raises(AuthorizationExpired):
        inst.run("upload")
    assert inst.store.saved["token"]["expires"] == 0
    identity = _identity(inst.store.saved)
    inst.api.requests.clear()
    assert inst.run("resume") == "SYNTHETIC_SHA256_VERIFIED"
    assert inst.api.refreshes >= 1
    _assert_final(inst, identity)
    # The resumed transfer never re-sent the first confirmed 8 MiB chunk.
    spans = [h for _m, _p, _r, h in inst.api.calls if h and h.endswith(f"/{diagnostic.FIXTURE_BYTES}")]
    assert spans.count(f"bytes 0-{8 * MIB - 1}/{diagnostic.FIXTURE_BYTES}") == 1
    assert len({path for m, path, _r, h in inst.api.calls if h and h.endswith(f"/{diagnostic.FIXTURE_BYTES}")}) == 1


def test_upload_after_interrupt_is_refused_and_resume_required(tmp_path):
    inst = Installation(tmp_path).interrupted()
    for command in ("upload", "interrupt"):
        with pytest.raises(RemoteError, match="requires resume"):
            inst.run(command)
    assert inst.run("resume") == "SYNTHETIC_SHA256_VERIFIED"
    for command in ("upload", "interrupt", "resume"):
        with pytest.raises(RemoteError):
            inst.run(command)


# --- Crash sweep pada setiap simpan state dan setiap mutasi remote ------------------------------

def _drive_to_completion(inst, limit=12):
    outcomes = []
    for _ in range(limit):
        saved = inst.store.saved
        if saved.get("published"):
            return outcomes
        if not saved.get("folder"):
            command = "provision"
        elif saved.get("reservation_id"):
            command = "resume"
        else:
            command = "upload"
        try:
            outcomes.append(inst.run(command))
        except (Retryable,) as error:
            outcomes.append(type(error).__name__)
    raise AssertionError(f"no convergence: {outcomes}")


def _count_saves(tmp_path):
    inst = Installation(tmp_path / "count")
    (tmp_path / "count").mkdir()
    inst.provisioned()
    start = inst.store.saves
    inst.run("upload")
    return inst.store.saves - start


@pytest.fixture(scope="module")
def save_points(tmp_path_factory):
    return _count_saves(tmp_path_factory.mktemp("savepoints"))


@pytest.mark.parametrize("mode", ["before", "after"])
@pytest.mark.parametrize("point", range(1, 16))
def test_crash_at_every_state_save_converges_without_duplicates(tmp_path, save_points, mode, point):
    if point > save_points:
        pytest.skip(f"only {save_points} saves in one upload")
    inst = Installation(tmp_path).provisioned()
    inst.store.crash_at, inst.store.crash_mode = inst.store.saves + point, mode
    with pytest.raises(Crash):
        inst.run("upload")
    inst.store.crash_at = None
    _drive_to_completion(inst)
    _assert_final(inst)
    assert inst.browser_launches == 1


MUTATION_POINTS = [
    ("POST", "/drive/v3/files"),               # folder create
    ("GET", "/drive/v3/files/generateIds"),     # allocation
    ("POST", "/upload/drive/v3/files"),         # reservation / small objects / session begin
    ("PUT", "/upload/drive/v3/files"),          # chunks
]


@pytest.mark.parametrize("where", ["before", "after"])
@pytest.mark.parametrize("target", MUTATION_POINTS)
@pytest.mark.parametrize("occurrence", [1, 2, 3, 4])
def test_crash_around_each_remote_mutation_converges(tmp_path, where, target, occurrence):
    inst = Installation(tmp_path)
    inst.run("authorize")
    seen = {"n": 0}

    def hit(method, path):
        if (method, path) == target:
            seen["n"] += 1
            return seen["n"] == occurrence
        return False

    setattr(inst.api, f"crash_{where}", hit)
    try:
        _drive_to_completion(inst)
    except Crash:
        setattr(inst.api, f"crash_{where}", None)
        _drive_to_completion(inst)
    _assert_final(inst)
    folder = inst.store.saved["folder"]
    assert inst.api.folder_meta["id"] == folder


# --- Duplikasi dan integritas -------------------------------------------------------------------

def test_foreign_object_with_reservation_key_blocks_resume(tmp_path):
    inst = Installation(tmp_path).interrupted()
    pin = inst.store.saved["reservation"]
    meta, payload = inst.api.objects[pin["id"]]
    inst.api.objects["intruder"] = ({**meta, "id": "intruder"}, payload)
    mutations = list(inst.api.mutations)
    with pytest.raises(RemoteError):
        inst.run("resume")
    with pytest.raises(RemoteError):
        inst.run("reconcile")
    assert inst.api.mutations == mutations


def test_object_with_planned_key_but_foreign_id_blocks_publication(tmp_path):
    inst = Installation(tmp_path).interrupted()
    key = drive_sha(canonical([drive_sha(canonical(diagnostic.FIXTURE)), "one-byte"]))
    inst.api.objects["squatter"] = ({"id": "squatter", "parents": [inst.store.saved["folder"]], "trashed": False,
                                     "appProperties": {"archiveKey": key}, "size": "1", "version": "1",
                                     "sha256Checksum": drive_sha(b"X")}, b"X")
    with pytest.raises(RemoteError, match="[Dd]uplicate|identity"):
        inst.run("resume")
    assert not inst.store.saved.get("published")


@pytest.mark.parametrize("strip", [False, True])
def test_upload_readback_detects_single_flipped_tail_byte(tmp_path, strip):
    inst = Installation(tmp_path).provisioned()
    last = diagnostic.FIXTURE_BYTES - 1
    inst.api.strip_checksum = strip
    inst.api.corrupt = lambda path, rng: bool(rng) and rng.endswith(f"-{last}")
    with pytest.raises(RemoteError, match="SHA-256|metadata"):
        inst.run("upload")
    assert not inst.store.saved.get("published")
    inst.api.corrupt = None
    identity = _identity(inst.store.saved)
    assert inst.run("resume") == "SYNTHETIC_SHA256_VERIFIED"
    _assert_final(inst, identity)


def test_reservation_plan_tampering_is_refused(tmp_path):
    inst = Installation(tmp_path).provisioned()
    inst.store.crash_at, inst.store.crash_mode = None, "before"
    inst.api.crash_before = lambda m, p: m == "POST" and p == "/upload/drive/v3/files"
    with pytest.raises(Crash):
        inst.run("upload")
    assert inst.store.saved.get("pending_reservation")
    inst.store.saved["plan"]["ids"]["empty"] = "mock-999"
    with pytest.raises(RemoteError, match="plan changed"):
        inst.run("resume")
    assert not inst.api.objects


def test_local_fixture_tamper_refused(tmp_path):
    inst = Installation(tmp_path).interrupted()
    path = tmp_path / "fixture-multi-chunk.bin"
    data = bytearray(path.read_bytes())
    data[-1] ^= 1
    path.write_bytes(bytes(data))
    with pytest.raises(RemoteError, match="fixture changed"):
        inst.run("resume")


# --- Backup tidak dapat dipromosikan -----------------------------------------------------------

def test_oauth_success_cannot_promote_backup_or_enable_eviction(tmp_path):
    inst = Installation(tmp_path).provisioned()
    result = inst.run("upload")
    assert result == "SYNTHETIC_SHA256_VERIFIED" and "BACKUP" not in result
    key = drive_sha(canonical(diagnostic.FIXTURE))
    catalog = json.loads((tmp_path / f"{key}.published.json").read_text())
    assert catalog["backup_status"] == "BACKUP_NOT_ESTABLISHED"
    assert catalog["backup_verified"] is False and catalog["local_eviction_enabled"] is False
    assert "backup_provenance" not in catalog
    assert not [k for k in inst.store.saved if "backup" in k.lower()]
    archive = diagnostic.DiagnosticArchive(None, inst.store, inst.store.load(), inst.admission)
    assert archive.backup_trust is None


# --- Kebocoran rahasia -------------------------------------------------------------------------

def test_plaintext_artifacts_hold_no_token_or_session_url(tmp_path):
    inst = Installation(tmp_path).interrupted()
    for path in tmp_path.iterdir():
        if path.is_file() and not path.name.startswith("fixture-"):
            data = path.read_bytes()
            assert not SECRETS.search(data.decode(errors="replace")), path.name
            assert not findings(data, b"")
    assert not list(tmp_path.glob("*.journal.json"))
    inst.run("resume")
    for path in tmp_path.iterdir():
        if path.is_file() and not path.name.startswith("fixture-"):
            assert not SECRETS.search(path.read_text(errors="replace")), path.name


@pytest.mark.parametrize("error", [
    RemoteError("Bearer iqa-access-1 https://www.googleapis.com/upload/drive/v3/files?upload_id=SESSIONX"),
    ValueError("iqa-refresh-9 iqa-client-secret-value"),
    KeyError("iqa-access-2"),
    Retryable("upload_id=SESSIONX"),
    AuthorizationExpired("iqa-refresh-3"),
    oauth.ProtectionError("C:\\Users\\owner\\AppData\\Local\\XAUUSD QuantLab\\DriveOAuth\\state.dpapi"),
    StorageError("iqa-access-4"),
    diagnostic.Interrupted("upload_id=SESSIONX"),
    OSError("iqa-code"),
])
def test_cli_output_is_coarse_and_redacted(monkeypatch, capsys, tmp_path, error):
    from contextlib import contextmanager

    class Fake:
        root = tmp_path

        def __init__(self, _root):
            pass

        @contextmanager
        def locked(self):
            yield

    def boom(*_a, **_k):
        raise error

    monkeypatch.setattr(diagnostic, "WindowsStore", Fake)
    monkeypatch.setattr(diagnostic, "Admission", lambda *a, **k: None)
    monkeypatch.setattr(diagnostic, "HttpsTransport", lambda: None)
    monkeypatch.setattr(diagnostic, "run", boom)
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    monkeypatch.setenv("SystemDrive", "C:")
    monkeypatch.setattr("sys.argv", ["diagnostic", "inspect"])
    code = diagnostic.main()
    out = capsys.readouterr()
    text = out.out + out.err
    assert code in (2, 3)
    assert not SECRETS.search(text) and "SESSIONX" not in text and "AppData" not in text
    assert re.fullmatch(r"[A-Z_]+\n", text)


def test_non_windows_refuses_plaintext_fallback(monkeypatch, capsys, tmp_path):
    import os
    if os.name == "nt":
        pytest.skip("Linux-only fallback probe")
    with pytest.raises(oauth.ProtectionError, match="DPAPI"):
        oauth.WindowsStore(tmp_path)
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    for command in ("preflight", "inspect", "authorize"):
        monkeypatch.setattr("sys.argv", ["diagnostic", command])
        assert diagnostic.main() == 2
    assert capsys.readouterr().err.count("CREDENTIAL_PROTECTION_REFUSED") == 3
    assert list(tmp_path.iterdir()) == []


def test_saved_state_is_the_only_holder_of_session_and_refresh(tmp_path):
    inst = Installation(tmp_path).interrupted()
    blob = json.dumps(inst.store.saved)
    assert "upload_id=" in blob and inst.api.refresh_token in blob
    # Everything else the CLI touched on disk is free of both.
    for path in tmp_path.iterdir():
        if path.is_file() and not path.name.startswith("fixture-"):
            text = path.read_text(errors="replace")
            assert "upload_id=" not in text and inst.api.refresh_token not in text
