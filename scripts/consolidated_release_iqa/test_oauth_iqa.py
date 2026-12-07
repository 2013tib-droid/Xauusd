"""Independent adversarial probes for Drive OAuth candidate 81fde6f (Claude IQA).

Fixtures (synthetic endpoint and memory store) are reused from the implementer
suite; every assertion below is independently authored.
"""
from copy import deepcopy
import socket
import threading
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlencode, urlsplit
from urllib.request import Request, urlopen

import pytest

from scripts.low_storage import drive_diagnostic as diagnostic
from scripts.low_storage import oauth_windows as oauth
from scripts.low_storage.drive import SCOPE, AuthorizationExpired, RemoteError, Response
from scripts.low_storage.test_drive_diagnostic import (CLIENT, EMAIL, GRANT, Endpoint, MemoryStore,
                                                       installation)  # noqa: F401 (fixture)

SECRETS = ("synthetic-access", "synthetic-refresh")


def chain_text(error):
    seen, parts = set(), []
    while error is not None and id(error) not in seen:
        seen.add(id(error))
        parts += [str(error), repr(error), repr(getattr(error, "args", ""))]
        error = error.__cause__ or error.__context__
    return "\n".join(parts)


def authorize(run):
    return run("authorize", expected_email=EMAIL)


def provision(run):
    authorize(run)
    return run("provision", grant=diagnostic.WRITE_GRANTS["provision"])


# ---------------------------------------------------------------- callback
def test_unauthenticated_local_denial_cannot_cancel_and_bad_host_refused():
    """A local process without the state value must not end the flow."""
    observed = {}

    def browser(url):
        query = parse_qs(urlsplit(url).query)
        redirect = query["redirect_uri"][0]
        port = urlsplit(redirect).port
        observed["state"] = query["state"][0]
        for target in (redirect + "?error=access_denied",
                       redirect + "?error=access_denied&state=guess",
                       redirect + "?" + urlencode({"state": query["state"][0] + "x", "code": "c"})):
            with pytest.raises(HTTPError) as refused:
                urlopen(target, timeout=2)
            assert refused.value.code == 400
        # Valid state but wrong Host header (DNS-rebinding shape).
        bad = Request(redirect + "?" + urlencode({"state": query["state"][0], "code": "evil"}),
                      headers={"Host": f"localhost:{port}"})
        with pytest.raises(HTTPError):
            urlopen(bad, timeout=2)
        # Absolute-form request target with valid state is refused.
        with socket.create_connection(("127.0.0.1", port), timeout=2) as raw:
            raw.sendall((f"GET http://127.0.0.1:{port}/oauth2/callback?state={query['state'][0]}&code=evil "
                         f"HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\n\r\n").encode())
            assert b" 400 " in raw.recv(200)
        with urlopen(redirect + "?" + urlencode({"state": query["state"][0], "code": "genuine"}),
                     timeout=2) as ok:
            assert ok.status == 200

    grant = oauth.browser_grant(CLIENT, timeout=8, open_browser=browser)
    assert grant["code"] == "genuine"
    assert len(grant["code_verifier"]) >= 43


def test_listener_binds_loopback_only():
    bound = {}

    def browser(url):
        redirect = parse_qs(urlsplit(url).query)["redirect_uri"][0]
        bound["host"] = urlsplit(redirect).hostname
        bound["port"] = urlsplit(redirect).port
        # Not reachable via a non-loopback interface name of this host.
        addrs = {ai[4][0] for ai in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET)}
        for addr in addrs - {"127.0.0.1"}:
            with pytest.raises(OSError):
                socket.create_connection((addr, bound["port"]), timeout=1).close()

    with pytest.raises(AuthorizationExpired):
        oauth.browser_grant(CLIENT, timeout=1.5, open_browser=browser)
    assert bound["host"] == "127.0.0.1"


# ---------------------------------------------------------------- token exchange
class TokenOnly:
    def __init__(self, body, status=200):
        self.body, self.status, self.calls = body, status, []

    def __call__(self, method, url, *, headers, params, document, data):
        self.calls.append((method, url))
        if isinstance(self.body, Exception):
            raise self.body
        return Response(self.status, {}, deepcopy(self.body))


GOOD = {"access_token": "synthetic-access", "expires_in": 3600, "token_type": "Bearer",
        "refresh_token": "synthetic-refresh", "scope": SCOPE}
PREVIOUS = {"access": "old", "refresh": "synthetic-refresh", "scope": SCOPE, "expires": 0}


@pytest.mark.parametrize("mutate", [
    lambda b: b.pop("scope"),                       # initial grant must state scope
    lambda b: b.pop("refresh_token"),               # initial grant must carry refresh token
    lambda b: b.update(token_type="mac"),
    lambda b: b.update(expires_in=True),            # bool is not int
    lambda b: b.update(expires_in="3600"),
    lambda b: b.update(expires_in=0),
    lambda b: b.update(expires_in=86401),
    lambda b: b.update(access_token="a b"),
    lambda b: b.update(access_token="é"),
    lambda b: b.pop("access_token"),
    lambda b: b.update(scope=SCOPE + " https://www.googleapis.com/auth/drive"),
])
def test_initial_grant_rejections(mutate):
    body = deepcopy(GOOD)
    mutate(body)
    with pytest.raises(AuthorizationExpired) as err:
        oauth.exchange_token(TokenOnly(body), CLIENT, GRANT)
    assert not any(s in chain_text(err.value) for s in SECRETS)


def test_token_request_pinned_and_refresh_rules():
    endpoint = TokenOnly({k: GOOD[k] for k in ("access_token", "expires_in", "token_type")})
    token = oauth.exchange_token(endpoint, CLIENT, {"grant_type": "refresh_token", "refresh_token": "r"},
                                 PREVIOUS)
    assert endpoint.calls == [("POST", "https://oauth2.googleapis.com/token")]
    assert token["scope"] == SCOPE and token["refresh"] == "synthetic-refresh"
    rotated = TokenOnly({**GOOD, "refresh_token": "rotated-refresh"})
    assert oauth.exchange_token(rotated, CLIENT, GRANT, PREVIOUS)["refresh"] == "rotated-refresh"
    wider = TokenOnly({**GOOD, "scope": "https://www.googleapis.com/auth/drive"})
    with pytest.raises(AuthorizationExpired):
        oauth.exchange_token(wider, CLIENT, GRANT, PREVIOUS)


def test_refresh_network_failure_is_fail_closed_and_preserves_grant(installation):
    store, api, run = installation
    authorize(run)
    before = store.load()
    state = store.load()
    state["token"]["expires"] = 0
    provider = oauth.TokenProvider(store, state, CLIENT, TokenOnly(ConnectionError("down")), lambda _: None)
    with pytest.raises(AuthorizationExpired) as err:
        provider()
    assert store.load() == before
    assert not any(s in chain_text(err.value) for s in SECRETS)


def test_refresh_with_wrong_scope_keeps_previous_grant(installation):
    store, api, run = installation
    authorize(run)
    before = store.load()
    api.bad_scope = "https://www.googleapis.com/auth/drive"
    with pytest.raises(AuthorizationExpired):
        run("refresh")
    assert store.load() == before


def test_desktop_client_endpoint_pinning():
    for field, value in (("auth_uri", "https://evil.example/auth"),
                         ("token_uri", "https://evil.example/token"),
                         ("client_id", "x.evil.example"),
                         ("client_secret", "")):
        cfg = deepcopy(CLIENT)
        cfg["installed"][field] = value
        with pytest.raises(oauth.ProtectionError):
            oauth.desktop_client(cfg)
    with pytest.raises(oauth.ProtectionError):
        oauth.desktop_client({"web": CLIENT["installed"]})
    # Google's downloaded Desktop JSON carries extra informational keys.
    real = deepcopy(CLIENT)
    real["installed"].update(project_id="p", redirect_uris=["http://localhost"],
                             auth_provider_x509_cert_url="https://www.googleapis.com/oauth2/v1/certs")
    assert oauth.desktop_client(real) == CLIENT


# ---------------------------------------------------------------- bindings and read-only
def test_reauthorize_is_read_only_and_keeps_pins(installation):
    store, api, run = installation
    provision(run)
    with pytest.raises(diagnostic.Interrupted):
        run("interrupt", grant=diagnostic.WRITE_GRANTS["interrupt"])
    before_mut = list(api.mutations)
    pins = {k: store.saved[k] for k in ("client_id", "email", "owner", "folder", "parent", "plan",
                                         "reservation_id")}
    assert run("reauthorize") == "REAUTHORIZED_RECONCILED"
    assert api.mutations == before_mut
    assert {k: store.saved[k] for k in pins} == pins


def test_second_authorize_refused_and_email_case(installation):
    store, api, run = installation
    api.email = EMAIL.upper()
    assert authorize(run) == "AUTHORIZATION_BOUND"
    with pytest.raises(RemoteError, match="new installation"):
        authorize(run)
    for bad in ("", "no-at-sign", "a b@c"):
        fresh = MemoryStore(store.root)
        with pytest.raises(RemoteError):
            _authorize_fresh(fresh, api, bad)


def _authorize_fresh(store, api, email):
    from scripts.low_storage.storage import Admission
    adm = Admission(store.root, store.root, store.root, diagnostic.BUDGET, 0,
                    probe=lambda _: ("disk", 100_000_000_000))
    return diagnostic.run("authorize", store, api, adm, expected_email=email, interactive=lambda _: GRANT)


def test_every_write_command_requires_its_own_grant(installation):
    store, api, run = installation
    authorize(run)
    for command, grant in diagnostic.WRITE_GRANTS.items():
        for wrong in [None] + [g for g in diagnostic.WRITE_GRANTS.values() if g != grant]:
            with pytest.raises(RemoteError, match="authorization"):
                run(command, grant=wrong)
    assert api.mutations == []


# ---------------------------------------------------------------- credential routing
def test_tampered_session_url_never_receives_token(installation):
    store, api, run = installation
    provision(run)
    with pytest.raises(diagnostic.Interrupted):
        run("interrupt", grant=diagnostic.WRITE_GRANTS["interrupt"])
    seen = []
    original = api.__call__

    def spy(method, url, **kw):
        seen.append(urlsplit(url).netloc)
        return original(method, url, **kw)

    for forged in ("https://evil.example/upload/drive/v3/files?upload_id=abc",
                   "http://www.googleapis.com/upload/drive/v3/files?upload_id=abc",
                   "https://www.googleapis.com/drive/v3/files/x?upload_id=abc",
                   "https://www.googleapis.com/upload/drive/v3/files?upload_id=abc&callback=x"):
        tampered = deepcopy(store.saved)
        for item in tampered["journal"]["objects"].values():
            if "session" in item:
                item["session"] = forged
        store.saved = tampered
        hits = []
        wrapped = Endpoint.__call__

        def guarded(self, method, url, **kw):
            hits.append(url)
            return wrapped(self, method, url, **kw)

        with pytest.MonkeyPatch.context() as mp:
            mp.setattr(Endpoint, "__call__", guarded)
            with pytest.raises(RemoteError, match="Unexpected (Drive endpoint|resumable session endpoint)"):
                run("resume", grant=diagnostic.WRITE_GRANTS["resume"])
        assert not any(urlsplit(u).netloc != "www.googleapis.com" and u != oauth.TOKEN for u in hits)
        assert not any(u.startswith("http://") for u in hits)


def test_401_on_folder_create_invalidates_and_next_run_refreshes(installation):
    store, api, run = installation
    authorize(run)
    original = Endpoint.__call__
    state = {"armed": True}

    def once(self, method, url, **kw):
        if state["armed"] and method == "POST" and url.endswith("/drive/v3/files"):
            state["armed"] = False
            return Response(401, {})
        return original(self, method, url, **kw)

    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(Endpoint, "__call__", once)
        with pytest.raises(AuthorizationExpired):
            run("provision", grant=diagnostic.WRITE_GRANTS["provision"])
    assert store.saved["token"]["expires"] == 0
    assert store.saved.get("pending_folder") and not store.saved.get("folder")
    pending = store.saved["pending_folder"]["folder"]
    assert run("provision", grant=diagnostic.WRITE_GRANTS["provision"]) == "PRIVATE_ROOT_PINNED"
    assert store.saved["folder"] == pending and api.refreshes == 1


def test_failure_paths_do_not_leak_tokens(installation):
    store, api, run = installation
    provision(run)
    errors = []
    for fault in ("shared", "wrong_folder"):
        setattr(api, fault, True)
        try:
            run("upload", grant=diagnostic.WRITE_GRANTS["upload"])
        except Exception as error:  # noqa: BLE001
            errors.append(error)
        setattr(api, fault, False)
    api.token_error = "invalid_grant"
    try:
        run("refresh")
    except Exception as error:  # noqa: BLE001
        errors.append(error)
    assert len(errors) == 3
    for error in errors:
        assert not any(s in chain_text(error) for s in SECRETS)


def test_moved_folder_parent_refused(installation):
    store, api, run = installation
    provision(run)
    original = Endpoint.__call__

    def moved(self, method, url, **kw):
        result = original(self, method, url, **kw)
        if method == "GET" and urlsplit(url).path == f"/drive/v3/files/{self.folder}":
            result.document["parents"] = ["another-parent"]
        return result

    before = list(api.mutations)
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(Endpoint, "__call__", moved)
        with pytest.raises(RemoteError, match="identity or privacy"):
            run("upload", grant=diagnostic.WRITE_GRANTS["upload"])
    assert api.mutations == before


def test_concurrent_refresh_serialized_with_slow_endpoint(installation):
    import time
    from concurrent.futures import ThreadPoolExecutor
    store, api, run = installation
    authorize(run)
    state = store.load()
    state["token"]["expires"] = 0
    calls = []

    def slow(method, url, **kw):
        calls.append(url)
        time.sleep(0.05)  # force overlap if the lock is absent
        return Response(200, {}, {"access_token": "synthetic-access", "expires_in": 3600, "token_type": "Bearer"})

    provider = oauth.TokenProvider(store, state, CLIENT, slow, lambda _: None)
    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(lambda _: provider(), range(8)))
    assert len(calls) == 1
