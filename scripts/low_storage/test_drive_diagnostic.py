"""Engineering tests using synthetic OAuth, Drive and Windows DPAPI fixtures."""
from base64 import urlsafe_b64encode
from concurrent.futures import ThreadPoolExecutor
from contextlib import nullcontext
from copy import deepcopy
import hashlib
import os
import subprocess
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlencode, urlsplit
from urllib.request import urlopen

import pytest

from scripts.low_storage import drive_diagnostic as diagnostic
from scripts.low_storage import oauth_windows as oauth
from scripts.low_storage.drive import API, SCOPE, AuthorizationExpired, DriveConfig, RemoteError, Response
from scripts.low_storage.mock_drive import MockDrive
from scripts.low_storage.scan_drive_secrets import findings
from scripts.low_storage.storage import Admission, StorageError

CLIENT = {"installed": {"client_id": "synthetic.apps.googleusercontent.com", "client_secret": "dummy",
                        "auth_uri": oauth.AUTH, "token_uri": oauth.TOKEN}}
EMAIL = "example@invalid.test"
GRANT = {"grant_type": "authorization_code", "code": "synthetic"}
OWNER = "fixture-owner"


class MemoryStore:
    def __init__(self, root):
        self.root = root
        self.saved = {}
        self.configuration = deepcopy(CLIENT)
        self.fail = False

    def load(self):
        return deepcopy(self.saved)

    def save(self, state):
        if self.fail:
            raise oauth.ProtectionError("Synthetic atomic failure")
        self.saved = deepcopy(state)

    def client(self):
        return self.configuration

    def check(self, path):
        assert path.is_file() and not path.is_symlink()


class Endpoint(MockDrive):
    def __init__(self):
        super().__init__()
        self.email = EMAIL
        self.owner = OWNER
        self.folder = None
        self.shared = False
        self.hide = set()
        self.refreshes = 0
        self.token_error = None
        self.token_fault = None
        self.bad_scope = None
        self.mutations = []
        self.wrong_folder = False
        self.reject_put = False
        self.root_reads = 0
        self.posts = 0
        self.posted_parents = []

    def __call__(self, method, url, *, headers, params, document, data):
        path = urlsplit(url).path
        if url == oauth.TOKEN:
            args = parse_qs(data.decode())
            assert method == "POST" and args["client_id"] == [CLIENT["installed"]["client_id"]]
            if isinstance(self.token_fault, Exception):
                raise self.token_fault
            if self.token_fault is not None:
                return Response(self.token_fault, {"content-type": "text/html"}, data=b"<html>unavailable</html>")
            if self.token_error:
                return Response(400, {}, {"error": self.token_error})
            result = {"access_token": "synthetic-access", "expires_in": 3600, "token_type": "Bearer"}
            if args["grant_type"] == ["refresh_token"]:
                self.refreshes += 1
                assert args["refresh_token"] == ["synthetic-refresh"]
            else:
                result.update(refresh_token="synthetic-refresh", scope=SCOPE)
            if self.bad_scope is not None:
                result["scope"] = self.bad_scope
            return Response(200, {}, result)
        assert headers["Authorization"] == "Bearer synthetic-access"
        if method != "GET" or path.endswith("/generateIds"):
            self.mutations.append((method, path))
        if path.endswith("/about") and "user" in params["fields"]:
            return Response(200, {}, {"user": {"emailAddress": self.email, "permissionId": self.owner}})
        if path == "/drive/v3/files/root":
            # Native finding OA-NAT-01: drive.file cannot read the My Drive root.
            self.root_reads += 1
            return Response(404, {}, {"error": {"errors": [{"reason": "notFound"}]}})
        if path == "/drive/v3/files" and method == "POST":
            if self.folder:
                return Response(409, {})
            # Drive resolves the "root" alias; the folder then reports the real root ID ("my-drive").
            self.posted_parents.append(document["parents"])
            self.posts += 1
            self.folder = document["id"]
            self.folder_anchor = document["appProperties"]["archiveReservationId"]
            return Response(201, {}, document)
        if self.folder and path == f"/drive/v3/files/{self.folder}":
            return Response(200, {}, {"id": "other" if self.wrong_folder else self.folder,
                                      "parents": ["my-drive"], "trashed": False, "mimeType": diagnostic.FOLDER,
                                      "ownedByMe": True, "shared": self.shared,
                                      "owners": [{"permissionId": self.owner}],
                                      "appProperties": {"archiveReservationId": self.folder_anchor}})
        if path.endswith("/permissions"):
            permissions = [{"role": "owner", "type": "user", "id": self.owner}]
            if not self.owners_only:
                permissions.append({"type": "anyone", "role": "reader"})
            return Response(200, {}, {"permissions": permissions})
        if path.rsplit("/", 1)[-1] in self.hide:
            return Response(404, {})
        if method == "PUT":
            session = parse_qs(urlsplit(url).query)["upload_id"][0]
            if self.reject_put:
                self.reject_put = False
                return Response(401, {})
            url = f"https://www.googleapis.com/mock-session/{session}"
        response = super().__call__(method, url, headers=headers, params=params, document=document, data=data)
        if "location" in response.headers:
            session = response.headers["location"].rsplit("/", 1)[-1]
            # Same key set and order shape Google returned natively (OA-NAT-02); values synthetic.
            response.headers["location"] = "https://www.googleapis.com/upload/drive/v3/files?" + urlencode(
                {"uploadType": "resumable", "fields": diagnostic.FIELDS,
                 "session_crd": "SYNTHETIC_CRD", "upload_id": session})
        return response


@pytest.fixture
def installation(tmp_path):
    store = MemoryStore(tmp_path)
    api = Endpoint()
    admission = Admission(tmp_path, tmp_path, tmp_path, diagnostic.BUDGET, 0,
                          probe=lambda _: ("disk", 100_000_000_000))

    def run(command, **kwargs):
        return diagnostic.run(command, store, api, admission, interactive=lambda _: GRANT, **kwargs)

    return store, api, run


def authorize(run):
    return run("authorize", expected_email=EMAIL)


def provision(run):
    authorize(run)
    return run("provision", grant=diagnostic.WRITE_GRANTS["provision"])


def test_browser_pkce_state_and_token_exchange(installation):
    _, api, _ = installation
    observed = {}

    def browser(url):
        query = parse_qs(urlsplit(url).query)
        observed.update(query)
        redirect = query["redirect_uri"][0]
        assert urlsplit(redirect).hostname == "127.0.0.1"
        for invalid in (redirect + "?code=ignored&state=wrong",
                        redirect.replace("/oauth2/callback", "/wrong") + "?code=ignored"):
            with pytest.raises(HTTPError) as refused:
                urlopen(invalid, timeout=2)
            assert refused.value.code == 400
        with urlopen(redirect + "?" + urlencode({"state": query["state"][0], "code": "synthetic"}),
                     timeout=2) as response:
            assert response.status == 200

    grant = oauth.browser_grant(CLIENT, timeout=5, open_browser=browser)
    assert observed["code_challenge_method"] == ["S256"]
    challenge = urlsafe_b64encode(hashlib.sha256(grant["code_verifier"].encode()).digest()).rstrip(b"=")
    assert observed["code_challenge"] == [challenge.decode()]
    assert observed["scope"] == [SCOPE] and observed["access_type"] == ["offline"]
    assert oauth.exchange_token(api, CLIENT, grant)["scope"] == SCOPE


@pytest.mark.parametrize("target", ["/wrong?state=state&code=code", "//other/oauth2/callback?state=state&code=code",
                                   "/oauth2/callback?state=wrong&code=code",
                                   "/oauth2/callback?state=state&state=state&code=code"])
def test_invalid_callback(target):
    with pytest.raises(ValueError):
        oauth.callback_code(target, "state")


def test_timeout_and_denial():
    with pytest.raises(AuthorizationExpired):
        oauth.browser_grant(CLIENT, timeout=0.05, open_browser=lambda _: None)
    with pytest.raises(AuthorizationExpired):
        oauth.callback_code("/oauth2/callback?state=state&error=access_denied", "state")


def test_concurrent_expired_refresh_and_revocation(installation):
    store, api, run = installation
    authorize(run)
    state = store.load()
    state["token"]["expires"] = 0
    provider = oauth.TokenProvider(store, state, CLIENT, api, lambda _: None)
    with ThreadPoolExecutor(max_workers=8) as pool:
        assert set(pool.map(lambda _: provider(), range(16))) == {"synthetic-access"}
    assert api.refreshes == 1 and store.saved["token"]["refresh"] == "synthetic-refresh"
    api.token_error = "invalid_grant"
    provider.invalidate()
    with pytest.raises(AuthorizationExpired, match="invalid_grant"):
        provider()


TRANSIENT = [TimeoutError("synthetic timeout"), ConnectionError("synthetic reset"),
             ConnectionResetError("synthetic disconnect"), 408, 429, 500, 502, 503, 504]


def run_main(monkeypatch, store, api, admission, command):
    store.locked = nullcontext
    monkeypatch.setattr(diagnostic, "WindowsStore", lambda _root: store)
    monkeypatch.setattr(diagnostic, "Admission", lambda *_args, **_kwargs: admission)
    monkeypatch.setattr(diagnostic, "HttpsTransport", lambda: api)
    monkeypatch.setenv("LOCALAPPDATA", str(store.root))
    monkeypatch.setenv("SystemDrive", "C:")
    monkeypatch.setattr("sys.argv", ["diagnostic", command])
    return diagnostic.main()


@pytest.mark.parametrize("fault", TRANSIENT, ids=repr)
def test_transient_token_endpoint_keeps_grant_and_asks_retry(installation, monkeypatch, capsys, fault):
    store, api, run = installation
    provision(run)
    before = store.load()
    mutations = list(api.mutations)
    api.token_fault = fault
    with pytest.raises(oauth.TokenEndpointUnavailable):
        run("refresh")
    assert store.load() == before
    # An expiring grant on a read or write path must not be invalidated either.
    store.saved["token"]["expires"] = 0
    before = store.load()
    for command, grant in (("inspect", None), ("upload", diagnostic.WRITE_GRANTS["upload"])):
        with pytest.raises(oauth.TokenEndpointUnavailable) as raised:
            run(command, grant=grant)
        assert not isinstance(raised.value, AuthorizationExpired)
        assert store.load() == before and api.mutations == mutations
    admission = Admission(store.root, store.root, store.root, diagnostic.BUDGET, 0,
                          probe=lambda _: ("disk", 100_000_000_000))
    capsys.readouterr()
    assert run_main(monkeypatch, store, api, admission, "refresh") == diagnostic.TOKEN_ENDPOINT_RETRY_EXIT == 4
    err = capsys.readouterr().err
    assert err.strip() == "TOKEN_ENDPOINT_UNAVAILABLE_RETRY"
    assert store.load() == before and store.saved["token"]["refresh"] == "synthetic-refresh"
    api.token_fault = None
    assert run("refresh") == "REFRESH_VERIFIED"


def test_transient_initial_exchange_saves_nothing(installation):
    store, api, run = installation
    api.token_fault = TimeoutError("synthetic timeout")
    with pytest.raises(oauth.TokenEndpointUnavailable):
        authorize(run)
    assert store.saved == {}
    api.token_fault = None
    assert authorize(run) == "AUTHORIZATION_BOUND"


@pytest.mark.parametrize("status", [400, 401, 403])
def test_non_transient_token_refusal_still_requires_authorization(installation, status):
    store, api, run = installation
    authorize(run)
    before = store.load()
    api.token_fault = status
    with pytest.raises(AuthorizationExpired) as raised:
        run("refresh")
    assert not isinstance(raised.value, oauth.TokenEndpointUnavailable)
    assert store.load() == before


@pytest.mark.parametrize("status", [400, 500])
def test_invalid_grant_still_requires_reauthorization(installation, monkeypatch, capsys, status):
    store, api, run = installation
    authorize(run)
    before = store.load()
    api.token_error = "invalid_grant"
    if status != 400:
        original = api.__class__.__call__

        def invalid_grant_5xx(self, method, url, **kwargs):
            if url == oauth.TOKEN:
                return Response(status, {}, {"error": "invalid_grant"})
            return original(self, method, url, **kwargs)

        monkeypatch.setattr(Endpoint, "__call__", invalid_grant_5xx)
    with pytest.raises(AuthorizationExpired, match="invalid_grant"):
        run("refresh")
    assert store.load() == before
    admission = Admission(store.root, store.root, store.root, diagnostic.BUDGET, 0,
                          probe=lambda _: ("disk", 100_000_000_000))
    capsys.readouterr()
    assert run_main(monkeypatch, store, api, admission, "refresh") == 2
    err = capsys.readouterr().err
    assert err.strip() == "AUTHORIZATION_REQUIRED_OR_REFUSED"
    assert "TOKEN_ENDPOINT" not in err


@pytest.mark.parametrize("scope", ["", "https://www.googleapis.com/auth/drive", SCOPE + " openid"])
def test_wrong_scope(installation, scope):
    store, api, run = installation
    api.bad_scope = scope
    with pytest.raises(AuthorizationExpired):
        authorize(run)
    assert store.saved == {}


def test_changed_account_and_client_refused(installation):
    store, api, run = installation
    api.email = "other@invalid.test"
    with pytest.raises(RemoteError, match="account"):
        authorize(run)
    api.email = EMAIL
    authorize(run)
    before = store.load()
    api.owner = "different-permission-id"
    with pytest.raises(RemoteError, match="account"):
        run("reauthorize")
    assert store.load() == before
    store.configuration["installed"]["client_id"] = "other.apps.googleusercontent.com"
    with pytest.raises(RemoteError, match="Original OAuth client"):
        run("reauthorize")


@pytest.mark.parametrize("fault", ["shared", "wrong_folder", "owners_only"])
def test_invalid_folder_or_acl(installation, fault):
    _, api, run = installation
    provision(run)
    setattr(api, fault, not getattr(api, fault))
    before = list(api.mutations)
    with pytest.raises(RemoteError):
        run("upload", grant=diagnostic.WRITE_GRANTS["upload"])
    assert api.mutations == before


def test_read_only_and_missing_write_approval(installation):
    store, api, run = installation
    assert run("preflight") == "OFFLINE_PREFLIGHT_OK"
    assert provision(run) == "PRIVATE_ROOT_PINNED"
    before = list(api.mutations)
    assert run("inspect").startswith("READ_ONLY_OK")
    assert run("reconcile") == "READ_ONLY_RECONCILED"
    assert run("refresh") == "REFRESH_VERIFIED"
    with pytest.raises(RemoteError, match="authorization"):
        run("upload")
    guard = diagnostic.BoundDrive(DriveConfig(api.folder, lambda: "synthetic-access"), api, store.saved)
    for action in (guard.allocate, lambda: guard.request("POST", f"{API}/files"),
                   lambda: guard.request("PUT", f"{API}/files")):
        with pytest.raises(RemoteError, match="Read-only"):
            action()
    assert api.mutations == before


def test_capacity_reserves(installation):
    store, api, run = installation
    authorize(run)
    api.quota = 50_000_000_000
    with pytest.raises(StorageError, match="Cloud"):
        run("provision", grant=diagnostic.WRITE_GRANTS["provision"])
    assert not api.mutations
    low = Admission(store.root, store.root, store.root, diagnostic.BUDGET, 0,
                    probe=lambda _: ("disk", 19_000_000_000))
    with pytest.raises(StorageError, match="Per-volume"):
        diagnostic.run("preflight", store, None, low)


def test_provision_pins_parent_without_reading_my_drive_root(installation):
    # OA-NAT-01: on native Windows, files/root answered 404 under drive.file and provision crashed.
    store, api, run = installation
    assert provision(run) == "PRIVATE_ROOT_PINNED"
    assert api.root_reads == 0 and api.posts == 1 and api.posted_parents == [["root"]]
    assert store.saved["parent"] == "my-drive" and store.saved["folder"] == api.folder
    assert store.saved["pending_folder"] is None
    assert run("inspect").endswith("folder=verified")


def test_pending_folder_without_parent_reconciles_after_crash(installation, monkeypatch):
    # Crash after the folder POST but before the pin: the pending record has no parent yet.
    store, api, run = installation
    authorize(run)
    real = store.save

    def crash_on_pin(state):
        if state.get("folder") and state.get("pending_folder") is None:
            raise oauth.ProtectionError("Synthetic crash before pin")
        real(state)

    monkeypatch.setattr(store, "save", crash_on_pin)
    with pytest.raises(oauth.ProtectionError):
        run("provision", grant=diagnostic.WRITE_GRANTS["provision"])
    monkeypatch.setattr(store, "save", real)
    pending = store.saved["pending_folder"]
    assert "parent" not in pending and "folder" not in store.saved and api.posts == 1
    assert run("inspect").endswith("folder=pending")
    assert run("provision", grant=diagnostic.WRITE_GRANTS["provision"]) == "PRIVATE_ROOT_PINNED"
    assert api.posts == 1 and api.root_reads == 0
    assert store.saved["folder"] == pending["folder"] and store.saved["parent"] == "my-drive"


def test_pending_folder_parent_mismatch_refused(installation):
    store, api, run = installation
    authorize(run)
    state = store.load()
    store.save({**state, "pending_folder": {"folder": "pending-folder", "folder_anchor_id": "anchor",
                                            "parent": "elsewhere"}})
    with pytest.raises(RemoteError):
        run("provision", grant=diagnostic.WRITE_GRANTS["provision"])
    assert "folder" not in store.saved


@pytest.mark.parametrize("info", [None, {"id": "x"}, {"id": "f", "parents": []}, {"id": "f", "parents": ["a", "b"]},
                                  {"id": "f", "parents": ["root"]}, {"id": "f", "parents": ["bad id"]},
                                  {"id": "other", "parents": ["p"]}])
def test_folder_parent_refuses_ambiguous_metadata(info):
    with pytest.raises((RemoteError, ValueError)):
        diagnostic.folder_parent("f", info)


@pytest.mark.parametrize("failure", ["planned", "expired", "corrupt"])
def test_resume_preserves_identity_and_checks_full_sha(installation, failure):
    store, api, run = installation
    provision(run)
    if failure == "expired":
        api.reject_put = True
        with pytest.raises(AuthorizationExpired):
            run("upload", grant=diagnostic.WRITE_GRANTS["upload"])
    else:
        with pytest.raises(diagnostic.Interrupted):
            run("interrupt", grant=diagnostic.WRITE_GRANTS["interrupt"])
    plan = deepcopy(store.saved["plan"])
    allocated = api.next_id
    if failure == "corrupt":
        api.read_corruption = True
        with pytest.raises(RemoteError, match="SHA-256"):
            run("resume", grant=diagnostic.WRITE_GRANTS["resume"])
        api.read_corruption = False
    assert run("resume", grant=diagnostic.WRITE_GRANTS["resume"]) == "SYNTHETIC_SHA256_VERIFIED"
    assert api.next_id == allocated and store.saved["plan"] == plan
    assert set(api.objects) == set(plan["ids"].values()) | {store.saved["reservation"]["id"]}
    if failure == "expired":
        assert api.refreshes == 1
    with pytest.raises(RemoteError, match="already published"):
        run("resume", grant=diagnostic.WRITE_GRANTS["resume"])
    api.hide.add(plan["ids"]["multi-chunk"])
    with pytest.raises(RemoteError, match="missing"):
        run("reauthorize")
    assert api.next_id == allocated


def test_unexpected_duplicate_blocks_resume(installation):
    store, api, run = installation
    provision(run)
    with pytest.raises(diagnostic.Interrupted):
        run("interrupt", grant=diagnostic.WRITE_GRANTS["interrupt"])
    file_id = store.saved["plan"]["ids"]["empty"]
    meta, payload = api.objects[file_id]
    api.objects["duplicate"] = ({**meta, "id": "duplicate"}, payload)
    with pytest.raises(RemoteError, match="duplicate"):
        run("resume", grant=diagnostic.WRITE_GRANTS["resume"])


def test_atomic_token_failure_does_not_replace_grant(installation):
    store, api, run = installation
    authorize(run)
    before = store.load()
    store.fail = True
    with pytest.raises(oauth.ProtectionError):
        run("refresh")
    assert store.load() == before


def test_redaction_and_scan(monkeypatch, capsys, installation):
    store, _, _ = installation

    def fail(*_args, **_kwargs):
        raise RuntimeError("private fixture string")

    monkeypatch.setattr(diagnostic, "WindowsStore", fail)
    monkeypatch.setattr("sys.argv", ["diagnostic", "inspect"])
    monkeypatch.setenv("LOCALAPPDATA", str(store.root))
    assert diagnostic.main() == 2
    assert "private fixture string" not in capsys.readouterr().err
    assert findings(b"Authorization: Bearer " + b"x" * 30, b"")
    assert findings(b"{}", b"nested/client.oauth.json\0")
    assert findings(b"https://www.googleapis.com/upload/drive/v3/files?upload_id=" + b"x" * 20, b"")


# ENV-PWSH-01: the owner runs the runbook ACL block in Windows PowerShell 5.1; CI
# runners also have PowerShell 7. Select the host by capability, not by name: the
# block needs .NET ``::new()`` (PowerShell >= 5.0), DirectorySecurity and
# WindowsIdentity. XAUUSD_TEST_POWERSHELL pins one host (no fallback), so CI can
# prove each version separately. No capable host is a fixture error, never a skip.
POWERSHELL_PROBE = (
    "$PSVersionTable.PSVersion.Major; "
    "[void][System.Security.AccessControl.DirectorySecurity]::new(); "
    "[void][System.Security.Principal.WindowsIdentity]::GetCurrent().User; "
    "[void](Get-Command Set-Acl -ErrorAction Stop); "
    "'ACL-CAPABLE'"
)


def powershell_environment(environ):
    """Child environment without an inherited PSModulePath.

    A PowerShell 7 parent (e.g. a CI step) exports PS7 module directories; Windows
    PowerShell 5.1 started from it then fails to autoload Set-Acl (hosted run
    49059807454). Each host rebuilds its own default module path when it is unset.
    """
    return {key: value for key, value in environ.items() if key.upper() != "PSMODULEPATH"}


def powershell_candidates(environ):
    forced = environ.get("XAUUSD_TEST_POWERSHELL", "").strip()
    return [forced] if forced else ["pwsh.exe", "powershell.exe"]


def select_powershell(candidates, run):
    """Return ``(executable, major)`` of the first ACL-capable host, else raise."""
    attempts = []
    for executable in candidates:
        try:
            result = run([executable, "-NoProfile", "-NonInteractive", "-Command", POWERSHELL_PROBE])
        except FileNotFoundError:
            attempts.append(f"{executable}: not found")
            continue
        lines = [line.strip() for line in (result.stdout or "").splitlines() if line.strip()]
        if (result.returncode == 0 and len(lines) == 2 and lines[0].isdigit()
                and int(lines[0]) >= 5 and lines[1] == "ACL-CAPABLE"):
            return executable, int(lines[0])
        attempts.append(f"{executable}: exit {result.returncode}, output {lines[:2]!r}")
    raise RuntimeError("No ACL-capable PowerShell (>= 5.0) found: " + "; ".join(attempts))


class _Probe:
    def __init__(self, returncode, stdout):
        self.returncode, self.stdout = returncode, stdout


def test_powershell_environment_drops_inherited_module_path():
    child = powershell_environment({"PSModulePath": "C:\\pwsh7\\Modules", "Path": "x", "psmodulepath": "y"})
    assert child == {"Path": "x"}


def test_powershell_probe_requires_set_acl():
    assert "Get-Command Set-Acl -ErrorAction Stop" in POWERSHELL_PROBE


@pytest.mark.parametrize("environ, found, expected", [
    ({}, {"pwsh.exe": (0, "7\nACL-CAPABLE\n")}, ("pwsh.exe", 7)),
    ({}, {"powershell.exe": (0, "5\r\nACL-CAPABLE\r\n")}, ("powershell.exe", 5)),
    ({}, {"pwsh.exe": (1, ""), "powershell.exe": (0, "5\nACL-CAPABLE\n")}, ("powershell.exe", 5)),
    ({"XAUUSD_TEST_POWERSHELL": "powershell.exe"},
     {"pwsh.exe": (0, "7\nACL-CAPABLE\n"), "powershell.exe": (0, "5\nACL-CAPABLE\n")}, ("powershell.exe", 5)),
    ({}, {"powershell.exe": (0, "4\nACL-CAPABLE\n")}, None),
    ({}, {"powershell.exe": (0, "5\n")}, None),
    ({}, {}, None),
    ({"XAUUSD_TEST_POWERSHELL": "pwsh.exe"}, {"powershell.exe": (0, "5\nACL-CAPABLE\n")}, None),
])
def test_powershell_host_is_selected_by_capability(environ, found, expected):
    calls = []

    def run(argv):
        calls.append(argv[0])
        if argv[0] not in found:
            raise FileNotFoundError(argv[0])
        assert argv[1:4] == ["-NoProfile", "-NonInteractive", "-Command"]
        return _Probe(*found[argv[0]])

    candidates = powershell_candidates(environ)
    if expected is None:
        with pytest.raises(RuntimeError, match="No ACL-capable PowerShell"):
            select_powershell(candidates, run)
        assert calls == candidates
    else:
        assert select_powershell(candidates, run) == expected


@pytest.fixture
def windows_store(tmp_path, request):
    if os.name != "nt":
        pytest.skip("Windows current-user DPAPI and NTFS required")
    try:
        shell, major = select_powershell(
            powershell_candidates(os.environ),
            lambda argv: subprocess.run(argv, capture_output=True, text=True, timeout=60,
                                        env=powershell_environment(os.environ)))
    except RuntimeError as error:
        pytest.fail(f"ENV-PWSH-01: {error}", pytrace=False)
    request.node.user_properties.append(("powershell", f"{shell} {major}"))
    import win32api
    import win32con
    import win32security

    owner = oauth.current_user_sid()
    flags = win32con.TOKEN_QUERY | win32con.TOKEN_ADJUST_DEFAULT
    token = win32security.OpenProcessToken(win32api.GetCurrentProcess(), flags)
    try:
        default_owner = win32security.GetTokenInformation(token, win32security.TokenOwner)
        # Hosted elevated runners can default new objects to Administrators.
        # Mirror the ordinary owner process for this temporary fixture only.
        win32security.SetTokenInformation(token, win32security.TokenOwner, owner)
        try:
            root = tmp_path / "private"
            root.mkdir()
            # Execute the exact ACL setup block from the owner runbook.
            from pathlib import Path

            guide = Path(__file__).resolve().parents[2] / "reports/XAUUSD_GOOGLE_DRIVE_OAUTH_OWNER_RUNBOOK.md"
            setup = guide.read_text(encoding="utf-8").split("$sid = ", 1)[1].split('icacls "$priv"', 1)[0]
            acl = subprocess.run([shell, "-NoProfile", "-NonInteractive", "-Command",
                                  "$priv = $env:XAUUSD_TEST_PRIVATE_ROOT\n$sid = " + setup],
                                 env={**powershell_environment(os.environ),
                                      "XAUUSD_TEST_PRIVATE_ROOT": str(root)},
                                 capture_output=True, text=True, errors="replace")
            if acl.returncode:
                pytest.fail(f"Runbook ACL block failed under {shell} {major} (exit {acl.returncode}):\n"
                            f"{acl.stderr.strip()[-2000:]}", pytrace=False)
            yield oauth.WindowsStore(root)
        finally:
            win32security.SetTokenInformation(token, win32security.TokenOwner, default_owner)
    finally:
        token.Close()


def test_windows_dpapi_roundtrip_and_corruption(windows_store):
    marker = "synthetic-secret-evidence"
    windows_store.save({"token": marker, "session": marker})
    path = windows_store.root / "state.dpapi"
    assert marker.encode() not in path.read_bytes()
    assert windows_store.load() == {"token": marker, "session": marker}
    path.write_bytes(b"corrupt")
    with pytest.raises(oauth.ProtectionError, match="decrypted"):
        windows_store.load()
    path.unlink()
    with pytest.raises(oauth.ProtectionError, match="missing"):
        windows_store.load()


def test_windows_refuses_overbroad_acl(windows_store):
    windows_store.save({"token": "synthetic"})
    path = windows_store.root / "state.dpapi"
    subprocess.run(["icacls", str(path), "/grant", "*S-1-1-0:R"], check=True, capture_output=True)
    with pytest.raises(oauth.ProtectionError, match="permissions"):
        windows_store.load()


def test_windows_atomic_replace_failure(windows_store, monkeypatch):
    windows_store.save({"token": "before"})
    before = (windows_store.root / "state.dpapi").read_bytes()

    def refused(*_args):
        raise PermissionError("synthetic replacement failure")

    with monkeypatch.context() as patch:
        patch.setattr(os, "replace", refused)
        with pytest.raises(oauth.ProtectionError, match="persisted"):
            windows_store.save({"token": "after"})
    assert (windows_store.root / "state.dpapi").read_bytes() == before
    assert windows_store.load() == {"token": "before"}
    assert not list(windows_store.root.glob("*.part"))


def test_windows_installation_and_archive_locks_are_distinct(windows_store):
    from scripts.mt5_history_export import writer_lock

    with windows_store.locked():
        with pytest.raises(oauth.ProtectionError, match="installation lock"):
            with windows_store.locked():
                pytest.fail("Second installation lock succeeded")
        with writer_lock(windows_store.root):
            windows_store.save({"token": "synthetic"})
    with windows_store.locked():
        assert windows_store.load() == {"token": "synthetic"}


def test_windows_protected_archive_end_to_end(windows_store):
    import json

    store = windows_store
    (store.root / "client.oauth.json").write_text(json.dumps(CLIENT), encoding="utf-8")
    api = Endpoint()
    admission = Admission(store.root, store.root, store.root, diagnostic.BUDGET, 0,
                          probe=lambda _: ("disk", 100_000_000_000))

    def run(command, **kwargs):
        with store.locked():
            return diagnostic.run(command, store, api, admission, interactive=lambda _: GRANT, **kwargs)

    assert provision(run) == "PRIVATE_ROOT_PINNED"
    with pytest.raises(diagnostic.Interrupted):
        run("interrupt", grant=diagnostic.WRITE_GRANTS["interrupt"])
    state = store.load()
    sessions = [item["session"] for item in state["journal"]["objects"].values() if "session" in item]
    assert len(sessions) == 1
    raw = (store.root / "state.dpapi").read_bytes()
    assert sessions[0].encode() not in raw
    assert state["token"]["refresh"].encode() not in raw
    assert not list(store.root.glob("*.journal.json"))
    assert run("resume", grant=diagnostic.WRITE_GRANTS["resume"]) == "SYNTHETIC_SHA256_VERIFIED"
    assert store.load()["plan"] == state["plan"]
