"""In-process, deterministic Drive v3 protocol fixture. It has no network client."""
import re
from urllib.parse import urlsplit

from .drive import Response
from .storage import drive_sha


class MockDrive:
    def __init__(self, quota=390_190_000_000):
        self.quota = quota
        self.objects = {}
        self.sessions = {}
        self.calls = []
        self.next_id = 0
        self.folder_anchor = "mock-1"
        self.owners_only = True
        self.hook = lambda *_: None
        self.read_corruption = False

    def __call__(self, method, url, *, headers, params, document, data):
        path = urlsplit(url).path
        params = params or {}
        self.calls.append((method, path, headers.get("Range"), headers.get("Content-Range")))
        fault = self.hook(method, path, headers)
        if fault is not None:
            return fault
        if path.endswith("/about"):
            return Response(200, {}, {"storageQuota": {"limit": str(self.quota),
                                  "usage": str(sum(len(item[1]) for item in self.objects.values()))}})
        if path.endswith("/generateIds"):
            self.next_id += 1
            return Response(200, {}, {"ids": [f"mock-{self.next_id}"]})
        if path.endswith("/permissions"):
            permissions = [{"role": "owner", "type": "user"}]
            if not self.owners_only:
                permissions.append({"role": "reader", "type": "anyone"})
            return Response(200, {}, {"permissions": permissions})
        if path == "/drive/v3/files":
            if "appProperties" not in params["q"]:
                return Response(200, {}, {"files": [{"id": fid} for fid in self.objects]})
            key = re.search(r"value='([0-9a-f]+)'", params["q"])[1]
            return Response(200, {}, {"files": [meta.copy() for meta, _ in self.objects.values()
                                               if meta["appProperties"]["archiveKey"] == key]})
        if path == "/upload/drive/v3/files":
            if params["uploadType"] == "multipart":
                import json

                payload = data.split(b"\r\n\r\n")[1].split(b"\r\n--")[0]
                meta = json.loads(payload)
                if meta["id"] in self.objects:
                    return Response(409, {})
                boundary = headers["Content-Type"].split("boundary=", 1)[1].encode()
                payload = data.split(b"\r\n--" + boundary)[1].split(b"\r\n\r\n", 1)[1]
                return self.finish(meta, payload)
            session = f"https://www.googleapis.com/mock-session/{len(self.calls)}"
            self.sessions[urlsplit(session).path] = (document, bytearray())
            return Response(200, {"location": session})
        if path.startswith("/mock-session/"):
            if path not in self.sessions:
                return Response(404, {})
            meta, received = self.sessions[path]
            span = headers["Content-Range"]
            if span.startswith("bytes */"):
                if meta["id"] in self.objects:
                    return Response(200, {}, self.objects[meta["id"]][0].copy())
                return self.partial(received)
            start, stop, size = map(int, re.fullmatch(r"bytes (\d+)-(\d+)/(\d+)", span).groups())
            assert start == len(received) and stop + 1 == start + len(data)
            received.extend(data)
            if len(received) == size:
                return self.finish(meta, bytes(received))
            return self.partial(received)
        file_id = path.rsplit("/", 1)[-1]
        if file_id == "private":
            return Response(200, {}, {"id": file_id, "trashed": False,
                                      "mimeType": "application/vnd.google-apps.folder",
                                      "appProperties": {"archiveReservationId": self.folder_anchor}})
        if file_id not in self.objects:
            return Response(404, {})
        meta, payload = self.objects[file_id]
        if params.get("alt") == "media":
            start, stop = map(int, re.fullmatch(r"bytes=(\d+)-(\d+)", headers["Range"]).groups())
            block = payload[start:stop + 1]
            if block and self.read_corruption:
                block = bytes([block[0] ^ 1]) + block[1:]
            return Response(206, {"content-range": f"bytes {start}-{stop}/{len(payload)}"}, data=block)
        return Response(200, {}, meta.copy())

    def finish(self, meta, data):
        meta = {**meta, "sha256Checksum": drive_sha(data), "size": str(len(data)),
                "version": "1", "trashed": False}
        self.objects[meta["id"]] = (meta, bytes(data))
        return Response(201, {}, meta.copy())

    @staticmethod
    def partial(data):
        return Response(308, {"range": f"bytes=0-{len(data) - 1}"} if data else {})
