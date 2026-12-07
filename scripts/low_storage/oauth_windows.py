"""Explicit Desktop authorization and current-user encrypted OAuth custody."""
import hmac
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import os
from pathlib import Path
import secrets
import socket
import stat
from threading import Lock, Thread, Timer
import time
from urllib.parse import parse_qs, urlencode, urlsplit
import webbrowser

from google_auth_oauthlib.flow import Flow

from scripts.mt5_history_export import private_root
from .drive import AuthorizationExpired, SCOPE
from .storage import canonical, durable

AUTH = "https://accounts.google.com/o/oauth2/auth"
TOKEN = "https://oauth2.googleapis.com/token"
MAX_STATE = 1024 * 1024


class ProtectionError(OSError):
    pass


def _check_path(path):
    for item in (path, *path.parents):
        info = item.lstat()
        if stat.S_ISLNK(info.st_mode) or info.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise ProtectionError("Credential path contains a link")


def current_user_sid():
    import win32api
    import win32con
    import win32security

    token = win32security.OpenProcessToken(win32api.GetCurrentProcess(), win32con.TOKEN_QUERY)
    try:
        return win32security.GetTokenInformation(token, win32security.TokenUser)[0]
    finally:
        token.Close()


class WindowsStore:
    """Require an owner-only NTFS directory provisioned by the local user."""

    def __init__(self, root):
        if os.name != "nt":
            raise ProtectionError("Windows DPAPI is required")
        import win32api
        import win32crypt
        import win32file
        import win32security

        self.security = win32security
        self.crypto = win32crypt
        self.owner = current_user_sid()
        self.root = Path(root).absolute()
        if (win32file.GetDriveType(self.root.anchor) != win32file.DRIVE_FIXED
                or win32api.GetVolumeInformation(self.root.anchor)[4] != "NTFS"):
            raise ProtectionError("Credential directory must be on local fixed NTFS")
        self.check(self.root, directory=True)
        if private_root(self.root) != self.root:
            raise ProtectionError("Credential directory must have a canonical path")

    def check(self, path, *, directory=False):
        try:
            _check_path(path)
            if directory != path.is_dir() or (not directory and
                                             (not path.is_file() or path.stat().st_nlink != 1)):
                raise ProtectionError("Invalid credential path")
            api = self.security
            sd = api.GetNamedSecurityInfo(str(path), api.SE_FILE_OBJECT,
                                          api.OWNER_SECURITY_INFORMATION | api.DACL_SECURITY_INFORMATION)
            acl = sd.GetSecurityDescriptorDacl()
            if sd.GetSecurityDescriptorOwner() != self.owner:
                raise ProtectionError("Credential path owner must be the signed-in user")
            if acl is None or acl.GetAceCount() != 1:
                raise ProtectionError("Credential path permissions must be owner-only")
            (kind, flags), mask, sid = acl.GetAce(0)
            inheritable = api.OBJECT_INHERIT_ACE | api.CONTAINER_INHERIT_ACE
            if (kind != api.ACCESS_ALLOWED_ACE_TYPE or sid != self.owner
                    or mask & 0x1F01FF != 0x1F01FF
                    or (directory and (flags & inheritable != inheritable
                                       or not sd.GetSecurityDescriptorControl()[0] & 0x1000))):
                raise ProtectionError("Credential path permissions or inheritance are invalid")
        except ProtectionError:
            raise
        except Exception:
            raise ProtectionError("Credential path or permissions could not be verified") from None

    @contextmanager
    def locked(self):
        import msvcrt

        # The Archive has its own capture lock. Use a separate byte-range lock
        # for the installation so reserve/publish can acquire the capture lock.
        self.check(self.root, directory=True)
        path = self.root / "installation.guard"
        if os.path.lexists(path):
            self.check(path)
        with path.open("a+b") as stream:
            self.check(path)
            capture = self.root / ".capture.lock"
            if os.path.lexists(capture):
                self.check(capture)
            stream.seek(0)
            try:
                msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
            except OSError:
                raise ProtectionError("Another diagnostic holds the installation lock") from None
            yield

    def client(self):
        path = self.root / "client.oauth.json"
        self.check(self.root, directory=True)
        self.check(path)
        with path.open("rb") as stream:
            return json.loads(stream.read(MAX_STATE + 1))

    def load(self):
        path = self.root / "state.dpapi"
        self.check(self.root, directory=True)
        if not os.path.lexists(path):
            if os.path.lexists(self.root / "installation.locked"):
                raise ProtectionError("Original protected state is missing")
            return {}
        self.check(path)
        self.check(self.root / "installation.locked")
        try:
            with path.open("rb") as stream:
                encoded = stream.read(MAX_STATE + 1)
            if len(encoded) > MAX_STATE:
                raise ValueError
            value = json.loads(self.crypto.CryptUnprotectData(encoded, None, None, None, 1)[1])
            if not isinstance(value, dict):
                raise ValueError
            return value
        except Exception:
            raise ProtectionError("Protected state could not be decrypted") from None

    def save(self, value):
        path = self.root / "state.dpapi"
        self.check(self.root, directory=True)
        if os.path.lexists(path):
            self.check(path)
        try:
            encrypted = self.crypto.CryptProtectData(canonical(value), None, None, None, None, 1)
            if len(encrypted) > MAX_STATE:
                raise ValueError
            marker = self.root / "installation.locked"
            if not os.path.lexists(marker):
                durable(marker, b"XAUUSD Drive diagnostic installation\n")
            self.check(marker)
            durable(path, encrypted)
            self.check(path)
        except Exception:
            raise ProtectionError("Protected state could not be persisted") from None


def desktop_client(config):
    try:
        item = config["installed"]
        client_id, secret = item["client_id"], item["client_secret"]
        if (set(config) != {"installed"} or item["auth_uri"] != AUTH or item["token_uri"] != TOKEN
                or not client_id.endswith(".apps.googleusercontent.com")
                or not secret or any(c.isspace() for c in client_id + secret)):
            raise ValueError
    except (KeyError, TypeError, ValueError, AttributeError):
        raise ProtectionError("Invalid Google Desktop client configuration") from None
    return {"installed": {"client_id": client_id, "client_secret": secret,
                          "auth_uri": AUTH, "token_uri": TOKEN}}


def callback_code(target, state):
    parsed = urlsplit(target)
    if parsed.scheme or parsed.netloc or parsed.path != "/oauth2/callback" or parsed.fragment:
        raise ValueError("Invalid callback")
    args = parse_qs(parsed.query, strict_parsing=True, max_num_fields=12)
    received = args.get("state", [])
    if (len(received) != 1 or not received[0].isascii()
            or not hmac.compare_digest(received[0], state)):
        raise ValueError("Invalid callback state")
    if "error" in args or len(args.get("code", [])) != 1:
        raise AuthorizationExpired("Authorization denied or cancelled")
    code = args["code"][0]
    if not 0 < len(code) <= 2048 or any(not 33 <= ord(char) <= 126 for char in code):
        raise ValueError("Invalid authorization code")
    return code


def browser_grant(client, *, timeout=180, open_browser=webbrowser.open):
    state = secrets.token_urlsafe(32)
    verifier = secrets.token_urlsafe(64)
    result = []
    deadline = time.monotonic() + timeout

    class Callback(BaseHTTPRequestHandler):
        def setup(self):
            self.request.settimeout(2)
            super().setup()

        def handle(self):
            # A per-read socket timeout alone permits an endless trickle.
            # Shutdown unblocks both buffered request reads and response writes.
            def close_at_deadline():
                try:
                    self.request.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass

            timer = Timer(max(0, min(2, deadline - time.monotonic())), close_at_deadline)
            timer.daemon = True
            timer.start()
            try:
                super().handle()
            finally:
                timer.cancel()

        def log_message(self, *_args):
            pass

        def do_GET(self):
            try:
                if (time.monotonic() >= deadline
                        or self.headers.get_all("Host") != [f"127.0.0.1:{self.server.server_port}"]):
                    raise ValueError("Invalid callback host")
                code = callback_code(self.path, state)
            except ValueError:
                self.send_response(400)
            except AuthorizationExpired:
                result.append(None)
                self.send_response(400)
            else:
                result.append(code)
                self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(b"Return to the XAUUSD diagnostic terminal.")

    class Listener(HTTPServer):
        def handle_error(self, request, address):
            pass

    try:
        with Listener(("127.0.0.1", 0), Callback) as server:
            redirect = f"http://127.0.0.1:{server.server_port}/oauth2/callback"
            flow = Flow.from_client_config(client, scopes=[SCOPE], redirect_uri=redirect,
                                           code_verifier=verifier, autogenerate_code_verifier=False)
            url, _ = flow.authorization_url(state=state, prompt="consent select_account",
                                            include_granted_scopes="false")
            # Some system browser launchers block until the browser exits.

            def launch():
                try:
                    open_browser(url)
                except Exception:
                    pass

            Thread(target=launch, daemon=True).start()
            while not result and (remaining := deadline - time.monotonic()) > 0:
                server.timeout = min(0.25, remaining)
                server.handle_request()
    except (OSError, KeyboardInterrupt):
        raise AuthorizationExpired("Local authorization cancelled or unavailable") from None
    if not result or not result[0]:
        raise AuthorizationExpired("Authorization timed out or was cancelled")
    return {"grant_type": "authorization_code", "code": result[0],
            "redirect_uri": redirect, "code_verifier": verifier}


def exchange_token(exchange, client, grant, previous=None, *, now=time.time):
    payload = {**grant, "client_id": client["installed"]["client_id"],
               "client_secret": client["installed"]["client_secret"]}
    try:
        response = exchange("POST", TOKEN, headers={"Content-Type": "application/x-www-form-urlencoded"},
                            params=None, document=None, data=urlencode(payload).encode())
        body = response.document or {}
        if response.status != 200:
            if body.get("error") == "invalid_grant":
                raise AuthorizationExpired("OAuth invalid_grant; explicit reauthorization required")
            raise AuthorizationExpired("OAuth token endpoint refused the request")
        # RFC 6749 permits omission when scope is unchanged. Initial grant evidence
        # is required here. Refresh can inherit only the previously verified scope.
        scope = body.get("scope", previous and previous.get("scope"))
        refresh = body.get("refresh_token", previous and previous.get("refresh"))
        access, seconds = body["access_token"], body["expires_in"]
        if (scope != SCOPE or body.get("token_type", "").lower() != "bearer"
                or type(seconds) is not int or not 0 < seconds <= 86400
                or any(not isinstance(token, str) or not token or not token.isascii()
                       or any(ord(c) < 33 or ord(c) > 126 for c in token)
                       for token in (access, refresh))):
            raise ValueError
        return {"access": access, "refresh": refresh, "scope": scope, "expires": now() + seconds}
    except AuthorizationExpired:
        raise
    except Exception:
        raise AuthorizationExpired("OAuth grant could not be verified") from None


class TokenProvider:
    """Serialize refresh and persist validated grants before exposing them."""

    def __init__(self, store, state, client, exchange, validate, *, now=time.time):
        self.store, self.state, self.client = store, state, client
        self.exchange, self.validate, self.now = exchange, validate, now
        self.lock = Lock()

    def install(self, token):
        self.validate(token["access"])
        updated = {**self.state, "token": token}
        self.store.save(updated)
        self.state.update(updated)

    def __call__(self, *, force=False):
        with self.lock:
            token = self.state.get("token")
            if not token or token.get("scope") != SCOPE:
                raise AuthorizationExpired("Explicit OAuth authorization required")
            if force or token["expires"] <= self.now() + 60:
                token = exchange_token(self.exchange, self.client,
                                       {"grant_type": "refresh_token", "refresh_token": token["refresh"]},
                                       token, now=self.now)
                self.install(token)
            return token["access"]

    def invalidate(self):
        with self.lock:
            token = {**self.state["token"], "expires": 0}
            updated = {**self.state, "token": token}
            self.store.save(updated)
            self.state.update(updated)
