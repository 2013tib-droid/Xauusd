"""IQA Windows native: DPAPI current-user, ACL NTFS, link/junction/hardlink, kunci, crash recovery.

Hanya berjalan di Windows (hosted runner). Di Linux seluruh modul di-skip dan tidak
dihitung sebagai bukti Windows.
"""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import textwrap
import time

import pytest

if os.name != "nt":
    pytest.skip("Windows-native IQA evidence only", allow_module_level=True)

import win32api  # noqa: E402
import win32con  # noqa: E402
import win32crypt  # noqa: E402
import win32security  # noqa: E402

from iqa_fixtures import CLIENT, SECRETS, IQAEndpoint, grant  # noqa: E402
from scripts.low_storage import drive_diagnostic as diagnostic  # noqa: E402
from scripts.low_storage import oauth_windows as oauth  # noqa: E402
from scripts.low_storage.storage import Admission  # noqa: E402

CANDIDATE = Path(diagnostic.__file__).resolve().parents[2]
ADMINISTRATORS = "*S-1-5-32-544"
EVERYONE = "*S-1-1-0"


@contextmanager
def token_owner(sid):
    flags = win32con.TOKEN_QUERY | win32con.TOKEN_ADJUST_DEFAULT
    token = win32security.OpenProcessToken(win32api.GetCurrentProcess(), flags)
    try:
        previous = win32security.GetTokenInformation(token, win32security.TokenOwner)
        win32security.SetTokenInformation(token, win32security.TokenOwner, sid)
        try:
            yield previous
        finally:
            win32security.SetTokenInformation(token, win32security.TokenOwner, previous)
    finally:
        token.Close()


def default_owner():
    token = win32security.OpenProcessToken(win32api.GetCurrentProcess(), win32con.TOKEN_QUERY)
    try:
        return win32security.GetTokenInformation(token, win32security.TokenOwner)
    finally:
        token.Close()


def runbook_acl(root):
    """Jalankan blok ACL persis dari runbook pemilik kandidat."""
    guide = (CANDIDATE / "reports/XAUUSD_GOOGLE_DRIVE_OAUTH_OWNER_RUNBOOK.md").read_text(encoding="utf-8")
    block = guide.split("$sid = ", 1)[1].split('icacls "$priv"', 1)[0]
    subprocess.run(["pwsh.exe", "-NoProfile", "-NonInteractive", "-Command",
                    "$ErrorActionPreference='Stop'\n$priv = $env:IQA_ROOT\n$sid = " + block],
                   env={**os.environ, "IQA_ROOT": str(root)}, check=True, capture_output=True)


def icacls(*args):
    subprocess.run(["icacls", *map(str, args)], check=True, capture_output=True)


@pytest.fixture
def root(tmp_path):
    user = oauth.current_user_sid()
    with token_owner(user):
        path = tmp_path / "DriveOAuth"
        path.mkdir()
        runbook_acl(path)
        yield path


@pytest.fixture
def store(root):
    return oauth.WindowsStore(root)


def blob_flags(blob):
    # DPAPI_BLOB: dwVersion, guidProvider, dwMasterKeyVersion, guidMasterKey, dwFlags
    return struct.unpack_from("<I", blob, 4 + 16 + 4 + 16)[0]


# --- DPAPI ---------------------------------------------------------------------------------

def test_dpapi_blob_is_current_user_scope_and_ciphertext(store):
    marker = "iqa-refresh-77 https://www.googleapis.com/upload/drive/v3/files?upload_id=IQASESSION"
    store.save({"token": {"refresh": marker}})
    blob = (store.root / "state.dpapi").read_bytes()
    assert marker.encode() not in blob and b"IQASESSION" not in blob and b"refresh" not in blob
    machine = win32crypt.CryptProtectData(b"calibration", None, None, None, None, 0x4 | 0x1)
    assert blob_flags(machine) & 0x4, "parser calibration: LOCAL_MACHINE blob must carry flag"
    assert not blob_flags(blob) & 0x4, "state must be current-user DPAPI, not machine scope"
    assert store.load() == {"token": {"refresh": marker}}


@pytest.mark.parametrize("damage", ["truncate", "flip_middle", "flip_last", "empty", "plaintext_json",
                                    "oversized", "non_object"])
def test_corrupted_encrypted_state_refused_without_fallback(store, damage):
    store.save({"token": "iqa"})
    path = store.root / "state.dpapi"
    blob = bytearray(path.read_bytes())
    if damage == "truncate":
        data = bytes(blob[: len(blob) // 2])
    elif damage == "flip_middle":
        blob[len(blob) // 2] ^= 0x01
        data = bytes(blob)
    elif damage == "flip_last":
        blob[-1] ^= 0x01
        data = bytes(blob)
    elif damage == "empty":
        data = b""
    elif damage == "plaintext_json":
        data = json.dumps({"token": "plaintext"}).encode()
    elif damage == "oversized":
        data = win32crypt.CryptProtectData(b"{}" + b" " * (oauth.MAX_STATE + 10), None, None, None, None, 1)
    else:
        data = win32crypt.CryptProtectData(b"[1,2]", None, None, None, None, 1)
    path.write_bytes(data)
    with pytest.raises(oauth.ProtectionError):
        store.load()


def test_runbook_acl_matches_store_requirements(root):
    sd = win32security.GetNamedSecurityInfo(str(root), win32security.SE_FILE_OBJECT,
                                            win32security.OWNER_SECURITY_INFORMATION
                                            | win32security.DACL_SECURITY_INFORMATION)
    acl = sd.GetSecurityDescriptorDacl()
    assert sd.GetSecurityDescriptorOwner() == oauth.current_user_sid() and acl.GetAceCount() == 1
    oauth.WindowsStore(root)


# --- ACL NTFS -------------------------------------------------------------------------------

@pytest.mark.parametrize("target", ["root", "state.dpapi", "installation.locked", "client.oauth.json"])
@pytest.mark.parametrize("change", ["everyone_read", "deny_everyone", "owner_administrators", "modify_only"])
def test_acl_deviation_refused(store, target, change):
    store.save({"token": "iqa"})
    (store.root / "client.oauth.json").write_text(json.dumps(CLIENT), encoding="utf-8")
    path = store.root if target == "root" else store.root / target
    sid = oauth.current_user_sid()
    user = "*" + win32security.ConvertSidToStringSid(sid)
    if change == "everyone_read":
        icacls(path, "/grant", f"{EVERYONE}:R")
    elif change == "deny_everyone":
        icacls(path, "/deny", f"{EVERYONE}:(WDAC)")
    elif change == "owner_administrators":
        icacls(path, "/setowner", ADMINISTRATORS)
    else:
        flags = "(OI)(CI)" if target == "root" else ""
        icacls(path, "/inheritance:r", "/remove:g", user, "/grant:r", f"{user}:{flags}M")
    with pytest.raises(oauth.ProtectionError):
        if target == "client.oauth.json":
            store.client()
        else:
            store.load()


def test_root_with_inheritance_enabled_refused(tmp_path):
    with token_owner(oauth.current_user_sid()):
        path = tmp_path / "Inherited"
        path.mkdir()
        runbook_acl(path)
        icacls(path, "/inheritance:e")
        with pytest.raises(oauth.ProtectionError):
            oauth.WindowsStore(path)


# --- Link, junction, hardlink --------------------------------------------------------------

def test_symlinked_state_refused(store, tmp_path):
    store.save({"token": "iqa"})
    real = store.root / "state.dpapi"
    elsewhere = tmp_path / "elsewhere.dpapi"
    os.replace(real, elsewhere)
    try:
        os.symlink(elsewhere, real)
    except OSError:
        pytest.skip("symlink privilege unavailable")
    with pytest.raises(oauth.ProtectionError):
        store.load()
    with pytest.raises(oauth.ProtectionError):
        store.save({"token": "after"})


def test_hardlinked_state_refused(store, tmp_path):
    store.save({"token": "iqa"})
    os.link(store.root / "state.dpapi", store.root / "copy.bin")
    with pytest.raises(oauth.ProtectionError):
        store.load()


def test_junction_root_and_parent_refused(root, tmp_path):
    junction = tmp_path / "junction-root"
    subprocess.run(["cmd", "/c", "mklink", "/J", str(junction), str(root)], check=True, capture_output=True)
    with pytest.raises(oauth.ProtectionError):
        oauth.WindowsStore(junction)
    parent_link = tmp_path / "junction-parent"
    subprocess.run(["cmd", "/c", "mklink", "/J", str(parent_link), str(root.parent)], check=True,
                   capture_output=True)
    with pytest.raises(oauth.ProtectionError):
        oauth.WindowsStore(parent_link / root.name)


def test_linked_client_and_guard_refused(store, tmp_path):
    outside = tmp_path / "client.json"
    outside.write_text(json.dumps(CLIENT), encoding="utf-8")
    subprocess.run(["cmd", "/c", "mklink", "/H", str(store.root / "client.oauth.json"), str(outside)],
                   check=True, capture_output=True)
    with pytest.raises(oauth.ProtectionError):
        store.client()
    guard = store.root / "installation.guard"
    subprocess.run(["cmd", "/c", "mklink", "/H", str(guard), str(outside)], check=True, capture_output=True)
    with pytest.raises(oauth.ProtectionError):
        with store.locked():
            pytest.fail("lock acquired through a hard link")


def test_unc_path_refused(root):
    unc = Path("\\\\localhost\\" + str(root)[0] + "$" + str(root)[2:])
    try:
        unc.stat()
    except OSError:
        pytest.skip("administrative share unavailable")
    with pytest.raises(oauth.ProtectionError):
        oauth.WindowsStore(unc)


# --- Marker/state dan crash recovery -------------------------------------------------------

def test_state_and_marker_must_coexist(store):
    store.save({"token": "iqa"})
    marker = store.root / "installation.locked"
    marker.rename(store.root / "marker.bak")
    with pytest.raises(oauth.ProtectionError):
        store.load()
    (store.root / "marker.bak").rename(marker)
    (store.root / "state.dpapi").rename(store.root / "state.bak")
    with pytest.raises(oauth.ProtectionError, match="missing"):
        store.load()


def test_leftover_partial_files_do_not_affect_committed_state(store):
    store.save({"token": "before"})
    (store.root / ".state.dpapi.deadbeef.part").write_bytes(b"torn write")
    assert store.load() == {"token": "before"}
    store.save({"token": "after"})
    assert store.load() == {"token": "after"}


def test_crash_between_replace_attempts_keeps_previous_state(store, monkeypatch):
    store.save({"token": "before"})
    import scripts.low_storage.oauth_windows as module

    def crash(path, data):
        raise OSError("power loss before replace")

    monkeypatch.setattr(module, "durable", crash)
    with pytest.raises(oauth.ProtectionError):
        store.save({"token": "after"})
    monkeypatch.undo()
    assert store.load() == {"token": "before"}


def test_first_save_failure_leaves_installation_unusable(store, monkeypatch):
    """IQA-OAUTH-02 (bukti): marker ditulis sebelum state; kegagalan pertama mengunci instalasi."""
    import scripts.low_storage.oauth_windows as module
    real = module.durable

    def fail_state(path, data):
        if path.name == "state.dpapi":
            raise OSError("crash after marker")
        return real(path, data)

    monkeypatch.setattr(module, "durable", fail_state)
    with pytest.raises(oauth.ProtectionError):
        store.save({"token": "first"})
    monkeypatch.undo()
    assert (store.root / "installation.locked").exists()
    with pytest.raises(oauth.ProtectionError, match="missing"):
        store.load()


def test_administrators_default_owner_fails_closed(tmp_path):
    """Simulasi kebijakan 'objek buatan anggota Administrators dimiliki grup Administrators'."""
    user = oauth.current_user_sid()
    with token_owner(user):
        root = tmp_path / "Elevated"
        root.mkdir()
        runbook_acl(root)
    administrators = win32security.ConvertStringSidToSid("S-1-5-32-544")
    try:
        context = token_owner(administrators)
        context.__enter__()
    except Exception:
        pytest.skip("token cannot take Administrators as default owner (not elevated)")
    try:
        store = oauth.WindowsStore(root)      # directory checks pass, as in preflight
        assert store.load() == {}
        with pytest.raises(oauth.ProtectionError):
            store.save({"token": "first"})    # new files are owned by Administrators
    finally:
        context.__exit__(None, None, None)
    with token_owner(user):
        with pytest.raises(oauth.ProtectionError, match="missing"):
            oauth.WindowsStore(root).load()   # later normal run is still refused


# --- Kunci lintas proses -------------------------------------------------------------------

def test_installation_lock_is_cross_process_and_released_on_kill(store):
    script = textwrap.dedent(f"""
        import sys, time
        sys.path.insert(0, {str(CANDIDATE)!r})
        from scripts.low_storage.oauth_windows import WindowsStore
        store = WindowsStore({str(store.root)!r})
        with store.locked():
            print("LOCKED", flush=True)
            time.sleep(60)
    """)
    with token_owner(oauth.current_user_sid()):
        with store.locked():
            pass  # creates guard with user owner
    child = subprocess.Popen([sys.executable, "-c", script], stdout=subprocess.PIPE, text=True)
    try:
        assert child.stdout.readline().strip() == "LOCKED"
        with pytest.raises(oauth.ProtectionError, match="lock"):
            with store.locked():
                pytest.fail("second process acquired the installation lock")
    finally:
        child.kill()
        child.wait()
    deadline = time.monotonic() + 5
    while True:
        try:
            with store.locked():
                break
        except oauth.ProtectionError:
            if time.monotonic() > deadline:
                raise
            time.sleep(0.2)


# --- End-to-end terlindungi ---------------------------------------------------------------

def test_protected_interrupt_token_expiry_reauthorize_resume(store):
    (store.root / "client.oauth.json").write_text(json.dumps(CLIENT), encoding="utf-8")
    api = IQAEndpoint()
    admission = Admission(store.root, store.root, store.root, diagnostic.BUDGET, 0,
                          probe=lambda _: ("disk", 100_000_000_000))

    def run(command, **kwargs):
        with store.locked():
            return diagnostic.run(command, store, api, admission, interactive=lambda _c: grant(),
                                  grant=diagnostic.WRITE_GRANTS.get(command), **kwargs)

    with token_owner(oauth.current_user_sid()):
        assert run("authorize", expected_email="owner@iqa.invalid") == "AUTHORIZATION_BOUND"
        assert run("provision") == "PRIVATE_ROOT_PINNED"
        with pytest.raises(diagnostic.Interrupted):
            run("interrupt")
        plan = store.load()["plan"]
        for path in store.root.iterdir():
            # client.oauth.json holds the Desktop client secret by design (owner-only ACL).
            if path.is_file() and not path.name.startswith("fixture-") and path.name != "client.oauth.json":
                assert not SECRETS.search(path.read_bytes().decode(errors="replace")), path.name
        api.revoke()
        with pytest.raises(diagnostic.AuthorizationExpired):
            run("resume")
        assert run("reauthorize") == "REAUTHORIZED_RECONCILED"
        assert run("resume") == "SYNTHETIC_SHA256_VERIFIED"
        state = store.load()
        assert state["plan"] == plan and state["published"] is True
