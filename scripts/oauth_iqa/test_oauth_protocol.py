"""IQA OAuth: callback loopback, state, PKCE, pertukaran kode, pinning endpoint, scope, refresh."""
from base64 import urlsafe_b64encode
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
import hashlib
from http.server import BaseHTTPRequestHandler, HTTPServer
import socket
import socketserver
import threading
import time
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlencode, urlsplit
from urllib.request import urlopen

import pytest

from iqa_fixtures import CLIENT, CLIENT_ID, EMAIL, MISSING, SECRETS, IQAEndpoint, Installation, grant
from scripts.low_storage import drive_diagnostic as diagnostic
from scripts.low_storage import oauth_windows as oauth
from scripts.low_storage.drive import API, SCOPE, AuthorizationExpired, Drive, DriveConfig, RemoteError, Retryable
from scripts.low_storage.http_transport import HttpsTransport


def _redirect(url):
    return urlsplit(parse_qs(urlsplit(url).query)["redirect_uri"][0])


def _raw(redirect, request, *, read=True):
    with socket.create_connection((redirect.hostname, redirect.port), timeout=3) as connection:
        connection.sendall(request)
        if not read:
            return b""
        chunks = []
        while True:
            try:
                chunk = connection.recv(4096)
            except OSError:
                break
            if not chunk:
                break
            chunks.append(chunk)
        return b"".join(chunks)


# --- PKCE S256, URL otorisasi, state -------------------------------------------------

def test_authorization_url_pkce_s256_exact_scope_and_no_secret_leak():
    seen = {}

    def browser(url):
        seen["url"] = url
        query = parse_qs(urlsplit(url).query)
        redirect = _redirect(url)
        urlopen(f"{redirect.geturl()}?{urlencode({'state': query['state'][0], 'code': 'iqa-code'})}", timeout=3).close()

    result = oauth.browser_grant(CLIENT, timeout=5, open_browser=browser)
    url = seen["url"]
    parsed = urlsplit(url)
    query = parse_qs(parsed.query, strict_parsing=True)
    assert f"{parsed.scheme}://{parsed.netloc}{parsed.path}" == oauth.AUTH
    assert query["code_challenge_method"] == ["S256"]
    expected = urlsafe_b64encode(hashlib.sha256(result["code_verifier"].encode()).digest()).rstrip(b"=").decode()
    assert query["code_challenge"] == [expected]
    assert 43 <= len(result["code_verifier"]) <= 128
    assert result["code_verifier"] not in url and "client_secret" not in query
    assert CLIENT["installed"]["client_secret"] not in url
    assert query["scope"] == [SCOPE] and query["response_type"] == ["code"]
    assert query["access_type"] == ["offline"] and query["include_granted_scopes"] == ["false"]
    assert set(query["prompt"][0].split()) == {"consent", "select_account"}
    assert len(query["state"][0]) >= 43
    redirect = _redirect(url)
    assert redirect.scheme == "http" and redirect.hostname == "127.0.0.1" and redirect.path == "/oauth2/callback"
    assert result["redirect_uri"] == redirect.geturl() and result["code"] == "iqa-code"


def test_pkce_verifier_and_state_are_fresh_per_attempt():
    verifiers, states = set(), set()
    for _ in range(3):
        def browser(url):
            query = parse_qs(urlsplit(url).query)
            states.add(query["state"][0])
            urlopen(f"{_redirect(url).geturl()}?{urlencode({'state': query['state'][0], 'code': 'c'})}",
                    timeout=3).close()
        verifiers.add(oauth.browser_grant(CLIENT, timeout=5, open_browser=browser)["code_verifier"])
    assert len(verifiers) == 3 and len(states) == 3


def test_state_mismatch_is_rejected_and_does_not_end_the_wait():
    statuses = []

    def browser(url):
        query = parse_qs(urlsplit(url).query)
        base = _redirect(url).geturl()
        for state in ("x" * 43, query["state"][0][:-1], query["state"][0] + "A", ""):
            try:
                urlopen(f"{base}?{urlencode({'state': state, 'code': 'attacker'})}", timeout=3)
            except HTTPError as error:
                statuses.append(error.code)
        # Error injected without the right state must not cancel the owner's flow.
        try:
            urlopen(f"{base}?{urlencode({'state': 'wrong', 'error': 'access_denied'})}", timeout=3)
        except HTTPError as error:
            statuses.append(error.code)
        urlopen(f"{base}?{urlencode({'state': query['state'][0], 'code': 'owner'})}", timeout=3).close()

    assert oauth.browser_grant(CLIENT, timeout=5, open_browser=browser)["code"] == "owner"
    assert statuses == [400] * 5


def test_callback_replay_after_success_cannot_substitute_code():
    outcome = []

    def browser(url):
        query = parse_qs(urlsplit(url).query)
        base = _redirect(url).geturl()
        urlopen(f"{base}?{urlencode({'state': query['state'][0], 'code': 'first'})}", timeout=3).close()
        time.sleep(0.6)
        try:
            urlopen(f"{base}?{urlencode({'state': query['state'][0], 'code': 'replayed'})}", timeout=1)
            outcome.append("accepted")
        except (URLError, ConnectionError, OSError):
            outcome.append("closed")

    assert oauth.browser_grant(CLIENT, timeout=5, open_browser=browser)["code"] == "first"
    deadline = time.monotonic() + 3
    while not outcome and time.monotonic() < deadline:
        time.sleep(0.05)
    assert outcome == ["closed"]


@pytest.mark.parametrize("host", [None, "localhost:{port}", "127.0.0.1", "127.0.0.1:{port}\r\nHost: evil",
                                  "evil.example:{port}", "[::1]:{port}"])
def test_dns_rebinding_host_header_variants_refused(host):
    responses = []

    def browser(url):
        query = parse_qs(urlsplit(url).query)
        redirect = _redirect(url)
        target = f"/oauth2/callback?{urlencode({'state': query['state'][0], 'code': 'rebind'})}"
        header = "" if host is None else f"Host: {host.format(port=redirect.port)}\r\n"
        responses.append(_raw(redirect, f"GET {target} HTTP/1.1\r\n{header}Connection: close\r\n\r\n".encode()))

    with pytest.raises(AuthorizationExpired, match="timed out"):
        oauth.browser_grant(CLIENT, timeout=1.0, open_browser=browser)
    assert responses and responses[0].startswith(b"HTTP/1.0 400")


@pytest.mark.parametrize("target", [
    "http://127.0.0.1:{port}/oauth2/callback?state={state}&code=c",
    "/oauth2/callback/?state={state}&code=c",
    "/oauth2/callback?state={state}&code=c#frag",
    "/oauth2/callback?state={state}&code=" + "c" * 2049,
    "/oauth2/callback?state={state}&code=c%20d",
    "/oauth2/callback?state={state}&code=c%0d%0aX:1",
    "/oauth2/callback?state={state}&code=é",
    "/oauth2/callback?state={state}&code=c&" + "&".join(f"k{i}=v" for i in range(12)),
])
def test_malformed_callback_targets_refused(target):
    with pytest.raises((ValueError, UnicodeError)):
        oauth.callback_code(target.format(port=1, state="s"), "s")


@pytest.mark.parametrize("query", ["state=s&error=access_denied&code=c", "state=s&code=c&code=d", "state=s"])
def test_valid_state_without_single_code_cancels_without_code(query):
    with pytest.raises(AuthorizationExpired):
        oauth.callback_code(f"/oauth2/callback?{query}", "s")


def test_listener_binds_ipv4_loopback_only():
    observed = {}

    def browser(url):
        redirect = _redirect(url)
        probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            probe.connect(("192.0.2.1", 9))
            external = probe.getsockname()[0]
        finally:
            probe.close()
        observed["external"] = external
        if external.startswith("127."):
            return
        try:
            socket.create_connection((external, redirect.port), timeout=1).close()
            observed["reachable"] = True
        except OSError:
            observed["reachable"] = False

    with pytest.raises(AuthorizationExpired):
        oauth.browser_grant(CLIENT, timeout=1.5, open_browser=browser)
    if observed["external"].startswith("127."):
        pytest.skip("No non-loopback interface in this executor")
    assert observed["reachable"] is False


def test_trickle_flood_cannot_extend_absolute_deadline():
    def browser(url):
        redirect = _redirect(url)
        sockets = []
        for _ in range(6):
            try:
                connection = socket.create_connection((redirect.hostname, redirect.port), timeout=1)
                connection.sendall(b"GET /oauth2/callback?state=")
                sockets.append(connection)
            except OSError:
                pass
        stop = time.monotonic() + 6
        while time.monotonic() < stop:
            for connection in sockets:
                try:
                    connection.sendall(b"a")
                except OSError:
                    pass
            time.sleep(0.2)

    start = time.monotonic()
    with pytest.raises(AuthorizationExpired):
        oauth.browser_grant(CLIENT, timeout=1.0, open_browser=browser)
    assert time.monotonic() - start < 3.6


def test_cancel_and_browser_failure_are_bounded():
    start = time.monotonic()
    with pytest.raises(AuthorizationExpired):
        oauth.browser_grant(CLIENT, timeout=0.5, open_browser=lambda _url: (_ for _ in ()).throw(OSError("x")))
    assert time.monotonic() - start < 2


@pytest.mark.xfail(strict=True, reason="IQA-OAUTH-03: Listener mewarisi HTTPServer.allow_reuse_address=1")
def test_callback_listener_does_not_enable_address_reuse(monkeypatch):
    seen = []
    original = socketserver.TCPServer.server_bind

    def spy(self):
        original(self)
        seen.append(self.socket.getsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR))

    monkeypatch.setattr(socketserver.TCPServer, "server_bind", spy)
    with pytest.raises(AuthorizationExpired):
        oauth.browser_grant(CLIENT, timeout=0.1, open_browser=lambda _url: None)
    assert seen == [0]


# --- Pertukaran kode dan pinning endpoint -----------------------------------------------------

def test_code_exchange_payload_and_token_endpoint_pinned():
    api = IQAEndpoint()
    issued = oauth.exchange_token(api, CLIENT, grant())
    (args,) = api.token_posts
    assert args["grant_type"] == ["authorization_code"] and args["code"] == ["iqa-code"]
    assert args["code_verifier"] == ["v" * 64] and args["redirect_uri"] == [grant()["redirect_uri"]]
    assert args["client_id"] == [CLIENT_ID]
    assert issued["scope"] == SCOPE and issued["refresh"].startswith("iqa-refresh-")


@pytest.mark.parametrize("mutate", [
    lambda c: c["installed"].update(token_uri="https://evil.example/token"),
    lambda c: c["installed"].update(token_uri="http://oauth2.googleapis.com/token"),
    lambda c: c["installed"].update(token_uri=oauth.TOKEN + "/"),
    lambda c: c["installed"].update(auth_uri="https://accounts.google.com.evil/o/oauth2/auth"),
    lambda c: c["installed"].update(client_id="iqa-client.example.com"),
    lambda c: c["installed"].update(client_secret=""),
    lambda c: c["installed"].update(client_id=CLIENT_ID + " "),
    lambda c: c.update(web=c.pop("installed")),
    lambda c: c.update(extra={}),
])
def test_client_configuration_tamper_refused_before_network(tmp_path, mutate):
    inst = Installation(tmp_path)
    mutate(inst.store.configuration)
    with pytest.raises(oauth.ProtectionError):
        inst.run("authorize")
    assert inst.browser_launches == 0 and not inst.api.token_posts and not inst.api.requests


def test_desktop_client_rebuild_drops_unknown_fields():
    config = deepcopy(CLIENT)
    config["installed"]["redirect_uris"] = ["https://evil.example/cb"]
    config["installed"]["auth_provider_x509_cert_url"] = "https://evil.example"
    rebuilt = oauth.desktop_client(config)
    assert rebuilt == CLIENT


class _Redirector(BaseHTTPRequestHandler):
    hits = []

    def do_GET(self):
        self.hits.append((self.server.name, dict(self.headers)))
        if self.server.name == "first":
            self.send_response(302)
            self.send_header("Location", f"http://127.0.0.1:{self.server.target}/steal")
            self.end_headers()
        else:
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"{}")

    do_POST = do_GET

    def log_message(self, *_args):
        pass


@pytest.mark.parametrize("method", ["GET", "POST"])
def test_transport_refuses_redirect_and_never_forwards_credentials(monkeypatch, method):
    for name in ("HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy", "ALL_PROXY", "all_proxy"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("NO_PROXY", "*")
    _Redirector.hits = []
    servers = []
    for name in ("second", "first"):
        server = HTTPServer(("127.0.0.1", 0), _Redirector)
        server.name = name
        servers.append(server)
        threading.Thread(target=server.serve_forever, daemon=True).start()
    servers[1].target = servers[0].server_port
    try:
        response = HttpsTransport(timeout=3)(
            method, f"http://127.0.0.1:{servers[1].server_port}/token",
            headers={"Authorization": "Bearer iqa-access-1"}, params=None, document=None,
            data=b"client_secret=iqa-client-secret-value" if method == "POST" else None)
    finally:
        for server in servers:
            server.shutdown()
            server.server_close()
    assert response.status == 302
    assert [name for name, _ in _Redirector.hits] == ["first"]


def test_token_endpoint_redirect_is_a_refusal_not_a_follow():
    class Redirecting:
        def __call__(self, method, url, **_kwargs):
            from scripts.low_storage.drive import Response
            return Response(302, {"location": "https://evil.example/token"}, {})

    with pytest.raises(AuthorizationExpired) as raised:
        oauth.exchange_token(Redirecting(), CLIENT, grant())
    assert not SECRETS.search(str(raised.value))


@pytest.mark.parametrize("url", [
    "http://www.googleapis.com/drive/v3/about",
    "https://www.googleapis.com.evil.example/drive/v3/about",
    "https://www.googleapis.com@evil.example/drive/v3/about",
    "https://evil.example/upload/drive/v3/files?upload_id=x",
    "https://www.googleapis.com:443/drive/v3/about",
    "https://content.googleapis.com/upload/drive/v3/files?upload_id=x",
    "https://www.googleapis.com/drive/v3/about#x",
])
def test_drive_host_pinning_never_releases_token(url):
    calls = []
    drive = Drive(DriveConfig("root", lambda: calls.append("token") or "iqa-access-1"),
                  lambda *a, **k: calls.append("network"))
    with pytest.raises(RemoteError, match="endpoint"):
        drive.request("GET", url)
    assert "network" not in calls


@pytest.mark.parametrize("session", [
    "https://evil.example/upload/drive/v3/files?upload_id=x",
    "https://www.googleapis.com/upload/drive/v3/files/other?upload_id=x",
    "https://www.googleapis.com/upload/drive/v3/files?upload_id=x&cb=evil",
    "https://www.googleapis.com/upload/drive/v3/files",
    "https://www.googleapis.com/drive/v3/files/abc",
])
def test_resumable_session_url_pinning_on_bound_drive(tmp_path, session):
    inst = Installation(tmp_path).provisioned()
    state = inst.store.load()
    exchanged = []

    def spy(method, url, **kwargs):
        exchanged.append(url)
        return inst.api(method, url, **kwargs)

    bound = diagnostic.BoundDrive(DriveConfig(state["folder"], lambda: next(iter(inst.api.valid))),
                                  spy, state, write=True)
    with pytest.raises(RemoteError):
        bound.put(session, 10, 0, b"0123456789")
    assert all(urlsplit(url).netloc in {"www.googleapis.com", "oauth2.googleapis.com"} for url in exchanged)
    assert not [r for r in inst.api.requests if r[0] == "PUT"]


# --- Scope -----------------------------------------------------------------------------------------

@pytest.mark.parametrize("scope", [MISSING, "", SCOPE.upper(), SCOPE + " ", " " + SCOPE, f"{SCOPE} {SCOPE}",
                                   "https://www.googleapis.com/auth/drive",
                                   f"{SCOPE} https://www.googleapis.com/auth/drive.readonly",
                                   "openid email " + SCOPE, "https://www.googleapis.com/auth/drive.appdata"])
def test_initial_grant_requires_exact_drive_file_scope(tmp_path, scope):
    inst = Installation(tmp_path)
    inst.api.grant_scope = scope
    with pytest.raises(AuthorizationExpired):
        inst.run("authorize")
    assert inst.store.saved == {} and not inst.api.mutations


@pytest.mark.parametrize("scope", ["https://www.googleapis.com/auth/drive", "", SCOPE + " openid"])
def test_refresh_with_changed_scope_refused_and_state_unchanged(tmp_path, scope):
    inst = Installation(tmp_path).provisioned()
    before = deepcopy(inst.store.saved)
    inst.api.refresh_scope = scope
    with pytest.raises(AuthorizationExpired):
        inst.run("refresh")
    assert inst.store.saved == before


def test_refresh_may_omit_scope_only_after_exact_initial_grant(tmp_path):
    inst = Installation(tmp_path).provisioned()
    inst.api.refresh_scope = MISSING
    assert inst.run("refresh") == "REFRESH_VERIFIED"
    assert inst.store.saved["token"]["scope"] == SCOPE
    with pytest.raises(AuthorizationExpired):
        oauth.exchange_token(inst.api, CLIENT, {"grant_type": "refresh_token",
                                                "refresh_token": inst.api.refresh_token})


@pytest.mark.parametrize("token_type", ["mac", "", "Bearer "])
def test_non_bearer_tokens_refused(tmp_path, token_type):
    inst = Installation(tmp_path)
    inst.api.token_type = token_type
    with pytest.raises(AuthorizationExpired):
        inst.run("authorize")
    assert inst.store.saved == {}


# --- Refresh: kedaluwarsa, dicabut, konkuren, kegagalan transien -------------------------------

def test_revoked_refresh_token_preserves_state_and_never_opens_browser(tmp_path):
    inst = Installation(tmp_path).provisioned()
    inst.store.saved["token"]["expires"] = 0
    before = deepcopy(inst.store.saved)
    mutations = list(inst.api.mutations)
    inst.api.revoke()
    for command in ("inspect", "reconcile", "refresh", "upload"):
        with pytest.raises(AuthorizationExpired):
            inst.run(command)
        assert inst.store.saved["token"]["refresh"] == before["token"]["refresh"]
        assert {k: v for k, v in inst.store.saved.items() if k != "token"} == \
               {k: v for k, v in before.items() if k != "token"}
    assert inst.browser_launches == 1  # only the explicit initial authorize
    assert inst.api.mutations == mutations


def test_concurrent_refresh_single_exchange_single_persist(tmp_path):
    inst = Installation(tmp_path).provisioned()
    state = inst.store.load()
    state["token"]["expires"] = 0
    inst.api.token_delay = 0.2
    saves = inst.store.saves
    provider = oauth.TokenProvider(inst.store, state, oauth.desktop_client(CLIENT), inst.api, lambda _t: None)
    with ThreadPoolExecutor(max_workers=24) as pool:
        tokens = set(pool.map(lambda _i: provider(), range(48)))
    assert len(tokens) == 1 and inst.api.refreshes == 1 and inst.store.saves == saves + 1
    assert inst.store.saved["token"]["access"] in tokens


def test_access_token_not_exposed_before_durable_persistence(tmp_path):
    inst = Installation(tmp_path).provisioned()
    state = inst.store.load()
    state["token"]["expires"] = 0
    inst.store.fail = True
    provider = oauth.TokenProvider(inst.store, state, oauth.desktop_client(CLIENT), inst.api, lambda _t: None)
    with pytest.raises(oauth.ProtectionError):
        provider()
    assert state["token"]["expires"] == 0


def test_validation_failure_on_refresh_does_not_install_token(tmp_path):
    inst = Installation(tmp_path).provisioned()
    before = deepcopy(inst.store.saved)
    inst.api.owner = "someone-else"
    with pytest.raises(RemoteError, match="account"):
        inst.run("refresh")
    assert inst.store.saved == before


@pytest.mark.parametrize("failure", ["connection", "timeout", "503"])
def test_transient_token_endpoint_failure_is_fail_closed(tmp_path, failure):
    inst = Installation(tmp_path).provisioned()
    inst.store.saved["token"]["expires"] = 0
    before = deepcopy(inst.store.saved)
    if failure == "503":
        inst.api.token_status = 503
    else:
        inst.api.token_raise = ConnectionError("x") if failure == "connection" else TimeoutError("x")
    with pytest.raises(AuthorizationExpired):
        inst.run("inspect")
    assert inst.store.saved == before and inst.browser_launches == 1
    inst.api.token_status = inst.api.token_raise = None
    assert inst.run("inspect").startswith("READ_ONLY_OK")


def test_transient_drive_failure_is_retryable_and_leaves_state(tmp_path):
    inst = Installation(tmp_path).provisioned()
    before = deepcopy(inst.store.saved)
    inst.api.drive_raise = TimeoutError("x")
    with pytest.raises(Retryable):
        inst.run("inspect")
    assert inst.store.saved == before
    inst.api.drive_raise = None
    assert inst.run("inspect").startswith("READ_ONLY_OK")


def test_no_unattended_browser_on_any_non_interactive_command(tmp_path):
    inst = Installation(tmp_path).interrupted()
    inst.api.revoke()
    inst.store.saved["token"]["expires"] = 0
    for command in ("preflight", "inspect", "reconcile", "refresh", "resume", "upload", "provision", "interrupt"):
        try:
            inst.run(command)
        except AssertionError:
            raise
        except Exception:
            pass
    assert inst.browser_launches == 1


def test_authorize_on_existing_installation_refused_before_browser(tmp_path):
    inst = Installation(tmp_path).provisioned()
    with pytest.raises(RemoteError, match="new installation"):
        inst.run("authorize", interactive=lambda _c: pytest.fail("browser launched"))


def test_reauthorize_without_installation_refused_before_browser(tmp_path):
    inst = Installation(tmp_path)
    with pytest.raises(AuthorizationExpired):
        inst.run("reauthorize", interactive=lambda _c: pytest.fail("browser launched"))


def test_cli_requires_tty_for_browser_commands(monkeypatch, tmp_path, capsys):
    from contextlib import contextmanager

    class Fake:
        root = tmp_path

        def __init__(self, _root):
            pass

        @contextmanager
        def locked(self):
            yield

    launched = []
    monkeypatch.setattr(diagnostic, "WindowsStore", Fake)
    monkeypatch.setattr(diagnostic, "Admission", lambda *a, **k: None)
    monkeypatch.setattr(diagnostic, "run", lambda *a, **k: launched.append(a) or "X")
    monkeypatch.setattr(diagnostic, "HttpsTransport", lambda: None)
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    monkeypatch.setenv("SystemDrive", "C:")
    monkeypatch.setattr("sys.stdin.isatty", lambda: False)
    for command in ("authorize", "reauthorize"):
        monkeypatch.setattr("sys.argv", ["diagnostic", command])
        assert diagnostic.main() == 2
    assert not launched
    assert capsys.readouterr().err.count("AUTHORIZATION_REQUIRED_OR_REFUSED") == 2


def test_exchange_errors_do_not_carry_secrets():
    api = IQAEndpoint()
    api.grant_scope = "https://www.googleapis.com/auth/drive"
    with pytest.raises(AuthorizationExpired) as raised:
        oauth.exchange_token(api, CLIENT, grant())
    chain, item = [], raised.value
    while item is not None:
        chain.append(item)
        item = item.__cause__ or item.__context__
    text = " ".join(repr(e) + str(e) for e in chain) + repr(raised.value.args)
    assert not SECRETS.search(text)
    assert raised.value.__suppress_context__
