"""Independent, deterministic Drive v3 double with fault injection. In-process only; no network."""
import hashlib
import json
import re
from urllib.parse import urlsplit

from scripts.low_storage.drive import Response


class Crash(BaseException):
    """Simulated process death; deliberately not an Exception subclass."""


class IQADrive:
    FOLDER = "iqaFolder01"

    def __init__(self, limit=200 * 10**9):
        self.limit = limit
        self.files = {}          # id -> {"meta": {...}, "data": bytes, "version": int, "t": call}
        self.sessions = {}       # path -> {"meta", "buf": bytearray, "size": int}
        self.calls = []
        self.faults = {}         # call number -> action
        self.rule = None         # callable(n, method, path, headers, params) -> action or None
        self.accept = None       # max bytes persisted per PUT
        self.search_lag = 0      # objects younger than this many calls are invisible to list
        self.sha_field = True
        self.corrupt_store = False
        self.corrupt_reads = False
        self.range_lie = False
        self.unlimited = False
        self.extra_permissions = {}
        self.ids = 0
        self.folder_anchor = "reservation"

    # ------------------------------------------------------------------ helpers for tests
    def put_object(self, file_id, key, data, folder=None, version=1):
        meta = {"id": file_id, "name": key, "parents": [folder or self.FOLDER],
                "appProperties": {"archiveKey": key}, "mimeType": "application/octet-stream"}
        self.files[file_id] = {"meta": meta, "data": bytes(data), "version": version, "t": len(self.calls)}

    def replace(self, file_id, data, bump=True):
        item = self.files[file_id]
        item["data"] = bytes(data)
        if bump:
            item["version"] += 1

    def objects_for(self, key):
        return [f for f in self.files.values() if f["meta"]["appProperties"].get("archiveKey") == key]

    def methods(self):
        return {c[0] for c in self.calls}

    # ------------------------------------------------------------------ protocol
    def __call__(self, method, url, *, headers, params, document, data):
        parts = urlsplit(url)
        params = params or {}
        self.calls.append((method, parts.path, dict(headers), dict(params)))
        n = len(self.calls)
        action = self.faults.get(n) or (self.rule(n, method, parts.path, headers, params) if self.rule else None)
        if action == "crash":
            raise Crash(f"crash before call {n}")
        if action == "timeout":
            raise TimeoutError()
        if action == "401":
            return Response(401, {}, {"error": {"errors": [{"reason": "authError"}]}})
        if action == "quota":
            return Response(403, {}, {"error": {"errors": [{"reason": "storageQuotaExceeded"}]}})
        if action == "429":
            return Response(429, {}, {"error": {"errors": [{"reason": "rateLimitExceeded"}]}})
        response = self.handle(method, parts.path, headers, params, document, data)
        if action == "lose":
            raise ConnectionError("response lost after server-side effect")
        if action == "crash-after":
            raise Crash(f"crash after call {n}")
        return response

    def meta(self, file_id):
        item = self.files[file_id]
        out = {**item["meta"], "size": str(len(item["data"])), "version": str(item["version"]), "trashed":
               item["meta"].get("trashed", False)}
        if self.sha_field:
            out["sha256Checksum"] = hashlib.sha256(item["data"]).hexdigest()
        return json.loads(json.dumps(out))

    def handle(self, method, path, headers, params, document, data):
        if path == "/drive/v3/about":
            if params["fields"] == "user(permissionId)":
                return Response(200, {}, {"user": {"permissionId": "iqa-primary-account"}})
            used = sum(len(f["data"]) for f in self.files.values())
            quota = {"usage": str(used)} if self.unlimited else {"limit": str(self.limit), "usage": str(used)}
            return Response(200, {}, {"storageQuota": quota})
        if path == "/drive/v3/files/generateIds":
            self.ids += 1
            return Response(200, {}, {"ids": [f"iqaId{self.ids:06d}"]})
        if path.endswith("/permissions"):
            file_id = path.split("/")[-2]
            perms = [{"type": "user", "role": "owner"}] + self.extra_permissions.get(file_id, [])
            return Response(200, {}, {"permissions": perms})
        if path == "/drive/v3/files" and method == "GET":
            if "appProperties" not in params["q"]:
                return Response(200, {}, {"files": [{"id": fid} for fid in self.files]})
            match = re.fullmatch(r"'(\w+)' in parents and trashed = false and appProperties has "
                                 r"\{ key='archiveKey' and value='([0-9a-f]{64})' \}", params["q"])
            assert match, params["q"]
            folder, key = match.groups()
            now = len(self.calls)
            found = [self.meta(i) for i, f in sorted(self.files.items())
                     if f["meta"]["parents"] == [folder] and not f["meta"].get("trashed")
                     and f["meta"]["appProperties"].get("archiveKey") == key and now - f["t"] >= self.search_lag]
            return Response(200, {}, {"files": found[:int(params["pageSize"])],
                                      **({"nextPageToken": "more"} if len(found) > int(params["pageSize"]) else {})})
        if path == "/upload/drive/v3/files" and method == "POST":
            if params["uploadType"] == "multipart":
                head = data.split(b"\r\n\r\n", 1)[1].split(b"\r\n--", 1)[0]
                meta = json.loads(head)
                if meta["id"] in self.files:
                    return Response(409, {})
                boundary = headers["Content-Type"].split("boundary=", 1)[1].encode()
                payload = data.split(b"\r\n--" + boundary)[1].split(b"\r\n\r\n", 1)[1]
                self.store(meta, payload, reservation=meta["id"] == "reservation")
                return Response(200, {}, self.meta(meta["id"]))
            if document["id"] in self.files:
                return Response(409, {}, {"error": {"errors": [{"reason": "duplicate"}]}})
            session = f"/upload/drive/v3/files/session-{len(self.calls)}"
            self.sessions[session] = {"meta": document, "buf": bytearray(),
                                      "size": int(headers["X-Upload-Content-Length"])}
            return Response(200, {"location": "https://www.googleapis.com" + session})
        if path in self.sessions and method == "PUT":
            state = self.sessions[path]
            span = headers["Content-Range"]
            if span.startswith("bytes */"):
                if state["meta"]["id"] in self.files:
                    return Response(200, {}, self.meta(state["meta"]["id"]))
                return self.incomplete(state)
            lo, hi, size = map(int, re.fullmatch(r"bytes (\d+)-(\d+)/(\d+)", span).groups())
            if lo != len(state["buf"]) or hi - lo + 1 != len(data) or size != state["size"]:
                return Response(400, {})
            take = data if self.accept is None else data[:self.accept]
            state["buf"].extend(take)
            if len(state["buf"]) == size:
                if state["meta"]["id"] in self.files:
                    return Response(409, {})
                self.store(state["meta"], bytes(state["buf"]))
                return Response(200, {}, self.meta(state["meta"]["id"]))
            return self.incomplete(state)
        if path.startswith("/upload/drive/v3/files/session-") and method == "PUT":
            return Response(404, {})
        if path.startswith("/drive/v3/files/") and method == "GET":
            file_id = path.rsplit("/", 1)[1]
            if file_id == self.FOLDER:
                return Response(200, {}, {"id": file_id, "trashed": False,
                                          "mimeType": "application/vnd.google-apps.folder",
                                          "appProperties": {"archiveReservationId": self.folder_anchor}})
            if file_id not in self.files:
                return Response(404, {})
            if params.get("alt") == "media":
                lo, hi = map(int, re.fullmatch(r"bytes=(\d+)-(\d+)", headers["Range"]).groups())
                payload = self.files[file_id]["data"]
                block = payload[lo:hi + 1]
                if self.corrupt_reads and block and file_id != "reservation":
                    block = bytes([block[0] ^ 0x20]) + block[1:]
                span = f"bytes {lo}-{min(hi, len(payload) - 1)}/{len(payload)}"
                if self.range_lie and file_id != "reservation":
                    span = f"bytes {lo + 1}-{hi}/{len(payload)}"
                return Response(206, {"content-range": span}, data=block)
            return Response(200, {}, self.meta(file_id))
        raise AssertionError(f"unexpected {method} {path}")

    def store(self, meta, data, *, reservation=False):
        if self.corrupt_store and data and not reservation:
            data = bytes([data[0] ^ 0x01]) + data[1:]
        self.files[meta["id"]] = {"meta": dict(meta), "data": data, "version": 1, "t": len(self.calls)}

    @staticmethod
    def incomplete(state):
        n = len(state["buf"])
        return Response(308, {"range": f"bytes=0-{n - 1}"} if n else {})
