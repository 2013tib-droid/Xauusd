"""Fixture IQA independen: endpoint OAuth/Drive sintetis dan penyimpanan state.

Tidak ada klien jaringan. Semua token, ID dan URL adalah nilai sintetis.
Endpoint ini sengaja ditulis ulang (tidak memakai `Endpoint` milik engineering)
agar perilaku Google yang dimodelkan tidak sekadar mencerminkan asumsi kandidat.
"""
from copy import deepcopy
import itertools
import re
import threading
import time
from urllib.parse import parse_qs, urlsplit

from scripts.low_storage import drive_diagnostic as diagnostic
from scripts.low_storage import oauth_windows as oauth
from scripts.low_storage.drive import SCOPE, Response
from scripts.low_storage.mock_drive import MockDrive
from scripts.low_storage.storage import Admission

CLIENT_ID = "iqa-client.apps.googleusercontent.com"
CLIENT = {"installed": {"client_id": CLIENT_ID, "client_secret": "iqa-client-secret-value",
                        "auth_uri": oauth.AUTH, "token_uri": oauth.TOKEN}}
EMAIL = "owner@iqa.invalid"
OWNER = "iqa-permission-owner"
ROOT = "iqa-my-drive-root"
MISSING = object()
GRANTS = diagnostic.WRITE_GRANTS


class Crash(BaseException):
    """Simulasi proses mati: lolos dari semua `except Exception`."""


class IQAStore:
    """Pengganti WindowsStore hanya untuk logika Linux; menghitung dan bisa menggagalkan save."""

    def __init__(self, root):
        self.root = root
        self.saved = {}
        self.history = []
        self.configuration = deepcopy(CLIENT)
        self.crash_at = None      # nomor save (1-based) yang dibuat crash
        self.crash_mode = "before"  # before: tidak tersimpan; after: tersimpan lalu crash
        self.fail = False
        self.saves = 0

    def load(self):
        return deepcopy(self.saved)

    def save(self, state):
        self.saves += 1
        if self.fail:
            raise oauth.ProtectionError("IQA persistence refused")
        if self.crash_at == self.saves and self.crash_mode == "before":
            raise Crash("crash before durable save")
        self.saved = deepcopy(state)
        self.history.append(deepcopy(state))
        if self.crash_at == self.saves and self.crash_mode == "after":
            raise Crash("crash after durable save")

    def client(self):
        return deepcopy(self.configuration)

    def check(self, path, *, directory=False):
        assert not path.is_symlink() and (path.is_dir() if directory else path.is_file())


class IQAEndpoint(MockDrive):
    """Model Google OAuth + Drive v3 yang dapat disuntik kegagalan."""

    def __init__(self):
        super().__init__()
        self.email, self.owner = EMAIL, OWNER
        self.counter = itertools.count(1)
        self.lock = threading.Lock()
        self.valid = set()
        self.refresh_token = None
        self.revoked = False
        self.refreshes = 0
        self.token_posts = []
        self.token_delay = 0
        self.token_raise = None
        self.token_status = None
        self.grant_scope = SCOPE
        self.refresh_scope = MISSING
        self.token_type = "Bearer"
        self.folder_meta = None
        self.folder_override = {}
        self.permissions = {}
        self.mutations = []
        self.requests = []
        self.fail_401 = None
        self.drive_raise = None
        self.corrupt = None
        self.strip_checksum = False
        self.crash_before = None
        self.crash_after = None

    # -- OAuth token endpoint -------------------------------------------------
    def _issue(self):
        token = f"iqa-access-{next(self.counter)}"
        self.valid.add(token)
        return token

    def token(self, method, url, headers, params, document, data):
        assert url == oauth.TOKEN and method == "POST" and params is None and document is None
        assert "Authorization" not in headers
        args = parse_qs(data.decode(), strict_parsing=True)
        self.token_posts.append(args)
        if self.token_raise is not None:
            raise self.token_raise
        if self.token_status is not None:
            return Response(self.token_status, {}, {"error": "temporarily_unavailable"})
        if args.get("client_id") != [CLIENT_ID]:
            return Response(401, {}, {"error": "invalid_client"})
        kind = args["grant_type"][0]
        if kind == "authorization_code":
            if args.get("code") != ["iqa-code"] or not args.get("code_verifier"):
                return Response(400, {}, {"error": "invalid_grant"})
            self.revoked = False
            self.refresh_token = f"iqa-refresh-{next(self.counter)}"
            body = {"access_token": self._issue(), "expires_in": 3599, "token_type": self.token_type,
                    "refresh_token": self.refresh_token}
            if self.grant_scope is not MISSING:
                body["scope"] = self.grant_scope
            return Response(200, {}, body)
        if kind == "refresh_token":
            if self.revoked or args.get("refresh_token") != [self.refresh_token]:
                return Response(400, {}, {"error": "invalid_grant"})
            if self.token_delay:
                time.sleep(self.token_delay)
            with self.lock:
                self.refreshes += 1
            body = {"access_token": self._issue(), "expires_in": 3599, "token_type": self.token_type}
            if self.refresh_scope is not MISSING:
                body["scope"] = self.refresh_scope
            return Response(200, {}, body)
        return Response(400, {}, {"error": "unsupported_grant_type"})

    def revoke(self):
        self.revoked = True
        self.valid.clear()

    # -- Drive ------------------------------------------------------------------
    def __call__(self, method, url, *, headers, params, document, data):
        if url == oauth.TOKEN:
            return self.token(method, url, headers, params, document, data)
        parsed = urlsplit(url)
        assert (parsed.scheme, parsed.netloc) == ("https", "www.googleapis.com"), url
        path = parsed.path
        mutation = method != "GET" or path.endswith("/generateIds")
        self.requests.append((method, url, headers.get("Range")))
        if self.crash_before and self.crash_before(method, path):
            self.crash_before = None
            raise Crash("crash before remote request")
        if self.drive_raise is not None:
            raise self.drive_raise
        auth = headers.get("Authorization", "")
        if not auth.startswith("Bearer ") or auth[7:] not in self.valid:
            return Response(401, {}, {"error": {"errors": [{"reason": "authError"}]}})
        if self.fail_401 and self.fail_401(method, path):
            self.fail_401 = None
            self.valid.discard(auth[7:])
            return Response(401, {}, {"error": {"errors": [{"reason": "authError"}]}})
        if mutation:
            self.mutations.append((method, path))
        response = self._drive(method, url, path, headers, params or {}, document, data)
        if self.crash_after and self.crash_after(method, path):
            self.crash_after = None
            raise Crash("response lost after remote commit")
        return response

    def _drive(self, method, url, path, headers, params, document, data):
        if path.endswith("/about") and "user" in params.get("fields", ""):
            return Response(200, {}, {"user": {"emailAddress": self.email, "permissionId": self.owner}})
        if path == "/drive/v3/files/root":
            return Response(200, {}, {"id": ROOT})
        if path == "/drive/v3/files" and method == "POST":
            if self.folder_meta and self.folder_meta["id"] == document["id"]:
                return Response(409, {})
            self.folder_meta = {"id": document["id"], "name": document["name"], "parents": document["parents"],
                                "trashed": False, "mimeType": document["mimeType"], "ownedByMe": True,
                                "shared": False, "owners": [{"permissionId": self.owner}]}
            return Response(200, {}, deepcopy(self.folder_meta))
        if path.endswith("/permissions"):
            file_id = path.split("/")[-2]
            listed = self.permissions.get(file_id, {"permissions": [
                {"id": self.owner, "type": "user", "role": "owner"}]})
            return Response(200, {}, deepcopy(listed))
        if self.folder_meta and path == f"/drive/v3/files/{self.folder_meta['id']}":
            return Response(200, {}, {**self.folder_meta, **self.folder_override})
        if method == "PUT":
            query = parse_qs(urlsplit(url).query)
            url = f"https://www.googleapis.com/mock-session/{query['upload_id'][0]}"
        response = MockDrive.__call__(self, method, url, headers=headers, params=params,
                                      document=document, data=data)
        if "location" in response.headers:
            session = response.headers["location"].rsplit("/", 1)[-1]
            response.headers["location"] = (
                f"https://www.googleapis.com/upload/drive/v3/files?uploadType=resumable&upload_id={session}")
        if response.document and self.strip_checksum:
            response.document.pop("sha256Checksum", None)
        if response.status == 206 and self.corrupt and self.corrupt(path, headers.get("Range")):
            block = response.data
            response = Response(206, response.headers, data=block[:-1] + bytes([block[-1] ^ 0x80]))
        return response

    def drive_mutations(self):
        return list(self.mutations)


def grant():
    return {"grant_type": "authorization_code", "code": "iqa-code",
            "redirect_uri": "http://127.0.0.1:1/oauth2/callback", "code_verifier": "v" * 64}


def no_browser(_client):
    raise AssertionError("Browser/interactive authorization launched without an explicit command")


class Installation:
    def __init__(self, tmp_path, free_local=100_000_000_000):
        self.store = IQAStore(tmp_path)
        self.api = IQAEndpoint()
        self.free_local = free_local
        self.browser_launches = 0
        self.admission = Admission(tmp_path, tmp_path, tmp_path, diagnostic.BUDGET, 0,
                                   probe=lambda _: ("disk", self.free_local))

    def interactive(self, client):
        self.browser_launches += 1
        return grant()

    def run(self, command, *, grant=MISSING, email=MISSING, interactive=None):
        if grant is MISSING:
            grant = GRANTS.get(command)
        if email is MISSING:
            email = EMAIL if command == "authorize" else None
        if interactive is None:
            interactive = self.interactive if command in {"authorize", "reauthorize"} else no_browser
        return diagnostic.run(command, self.store, self.api, self.admission, grant=grant,
                              expected_email=email, interactive=interactive)

    def provisioned(self):
        assert self.run("authorize") == "AUTHORIZATION_BOUND"
        assert self.run("provision") == "PRIVATE_ROOT_PINNED"
        return self

    def interrupted(self):
        self.provisioned()
        try:
            self.run("interrupt")
        except diagnostic.Interrupted:
            return self
        raise AssertionError("interrupt did not stop after one confirmed chunk")


SECRETS = re.compile(r"iqa-(access|refresh)-\d+|iqa-client-secret-value|iqa-code|upload_id=|vvvvvvvv")
