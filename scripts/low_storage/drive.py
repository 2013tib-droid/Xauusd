"""Google Drive v3 protocol adapter. HTTP and authorization are injected."""
from contextlib import contextmanager
from dataclasses import dataclass
import hashlib
import os
from pathlib import Path
import re
import stat
from urllib.parse import urlsplit

from .storage import BLOCK, canonical, digest, sync_directory

API = "https://www.googleapis.com/drive/v3"
UPLOAD = "https://www.googleapis.com/upload/drive/v3/files"
SCOPE = "https://www.googleapis.com/auth/drive.file"
FIELDS = "id,name,parents,size,sha256Checksum,version,trashed,appProperties,mimeType"
CHUNK = 8 * BLOCK
# OA-NAT-03 (native 14 Dec 2026, lane A, 5/5 objects): Drive raises `version` of a newly
# written object from v to v+1 once, 0.4-2.2 s after the write response, with no write
# request and no change to size or checksum. An unpinned object is pinned only after its
# metadata has stayed unchanged for SETTLE_QUIET consecutive reads, SETTLE_INTERVAL seconds
# apart (>= 5 s of pauses, more than twice the slowest observed bump, before network time).
SETTLE_INTERVAL = 0.5
SETTLE_QUIET = 10
SETTLE_MAX_READS = 4 * SETTLE_QUIET
# Fields a settling object may not change at all. `version` may rise by one exactly once;
# `sha256Checksum` may only appear (absent -> the local SHA-256), never change or vanish.
SETTLE_FIXED = ("id", "name", "parents", "size", "trashed", "appProperties", "mimeType")


class RemoteError(IOError):
    pass


class Retryable(RemoteError):
    pass


class AuthorizationExpired(RemoteError):
    pass


class QuotaExceeded(RemoteError):
    pass


class SessionExpired(RemoteError):
    pass


class VersionChanged(RemoteError):
    """The object kept its archive identity but Drive reports another version than the pin.

    Still a refusal (fail closed, not retried). It is separate from an identity conflict so
    OA-NAT-03 evidence shows which of the two happened.
    """


@dataclass(frozen=True)
class DriveConfig:
    folder_id: str
    token_provider: object
    scope: str = SCOPE

    def __post_init__(self):
        identifier(self.folder_id)
        if self.scope != SCOPE or not callable(self.token_provider):
            raise ValueError("A scoped token provider is required")


@dataclass(frozen=True)
class Response:
    status: int
    headers: dict
    document: dict | None = None
    data: bytes = b""


def _decimal(value):
    return isinstance(value, str) and re.fullmatch(r"[0-9]+", value) is not None


def valid_journal_version(record):
    # An unfinished upload has no pin. A malformed pin must never become optional, and neither
    # may a malformed OA-NAT-03 settle anchor (the first version observed before the pin).
    return (("version" not in record or _decimal(record["version"]))
            and ("settle_base" not in record or _decimal(record["settle_base"])))


def identifier(value):
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_-]+", value):
        raise ValueError("Invalid Drive file identifier")
    return value


class Drive:
    def __init__(self, config, exchange):
        self.config = config
        self.exchange = exchange

    def request(self, method, url, allowed=(200,), *, headers=None, params=None, document=None, data=None):
        # Never forward credentials to a redirect or an unrecognized session origin.
        parsed = urlsplit(url)
        if (parsed.scheme, parsed.netloc) != ("https", "www.googleapis.com") or parsed.fragment:
            raise RemoteError("Unexpected Drive endpoint")
        token = self.config.token_provider()
        if not isinstance(token, str) or not token or any(c.isspace() for c in token):
            raise AuthorizationExpired("Drive authorization unavailable")
        try:
            result = self.exchange(method, url, headers={"Authorization": f"Bearer {token}", **(headers or {})},
                                   params=params, document=document, data=data)
        except (TimeoutError, ConnectionError):
            raise Retryable("Drive transfer interrupted") from None
        if result.status in allowed:
            return result
        reasons = {item.get("reason") for item in (result.document or {}).get("error", {}).get("errors", [])}
        if result.status == 401:
            raise AuthorizationExpired("Drive authorization expired")
        if reasons & {"storageQuotaExceeded", "dailyLimitExceeded", "quotaExceeded"}:
            raise QuotaExceeded("Drive quota exhausted")
        if result.status in {408, 429, 500, 502, 503, 504} or reasons & {"rateLimitExceeded", "userRateLimitExceeded"}:
            raise Retryable("Drive temporarily unavailable")
        raise RemoteError(f"Drive request refused ({result.status})")

    def usage(self):
        info = self.request("GET", f"{API}/about", params={"fields": "storageQuota(limit,usage)"}).document
        quota = info["storageQuota"]
        limit, used = int(quota["limit"]), int(quota["usage"])
        if not 0 <= used <= limit:
            raise RemoteError("Drive quota could not be verified")
        return limit - used

    def verify_private(self):
        folder = self.config.folder_id
        info = self.metadata(folder)
        if (not info or info.get("trashed") is not False
                or info.get("mimeType") != "application/vnd.google-apps.folder"):
            raise RemoteError("Private archive folder unavailable")
        self.owner_only(folder)

    def owner_identity(self):
        owner = self.request("GET", f"{API}/about", params={"fields": "user(permissionId)"}).document
        user = owner.get("user") if isinstance(owner, dict) else None
        if not isinstance(user, dict) or set(user) != {"permissionId"}:
            raise RemoteError("Canonical Drive account identity unavailable")
        return identifier(user["permissionId"])

    def verify_reservation_anchor(self, reservation_id):
        info = self.metadata(self.config.folder_id)
        properties = info.get("appProperties") if isinstance(info, dict) else None
        if (not isinstance(properties, dict) or info.get("id") != self.config.folder_id
                or properties.get("archiveReservationId") != identifier(reservation_id)):
            raise RemoteError("RECONCILIATION_REQUIRED: folder has no matching creation-time reservation anchor")

    def verify_empty(self):
        # This checks for visible contents as a second guard during explicit
        # provisioning. A list response cannot establish that a folder is fresh.
        data = self.request("GET", f"{API}/files", params={
            "q": f"'{self.config.folder_id}' in parents and trashed = false",
            "fields": "nextPageToken,files(id)", "pageSize": 1,
        }).document
        if data.get("nextPageToken") or data["files"]:
            raise RemoteError("RECONCILIATION_REQUIRED: archive folder already populated")

    def owner_only(self, file_id):
        permissions = self.request("GET", f"{API}/files/{identifier(file_id)}/permissions",
                                   params={"fields": "nextPageToken,permissions(type,role,deleted)"}).document
        entries = permissions["permissions"]
        if (permissions.get("nextPageToken") or len(entries) != 1
                or entries[0]["type"] != "user" or entries[0]["role"] != "owner"
                or entries[0].get("deleted", False)):
            raise RemoteError("Drive access must be owner-only")

    def allocate(self):
        info = self.request("GET", f"{API}/files/generateIds", params={"count": 1, "space": "drive"}).document
        return identifier(info["ids"][0])

    def metadata(self, file_id):
        result = self.request("GET", f"{API}/files/{identifier(file_id)}", (200, 404),
                              params={"fields": FIELDS})
        return result.document if result.status == 200 else None

    def find(self, key):
        # Archive keys are SHA-256 hex and cannot change the query grammar.
        if not re.fullmatch(r"[0-9a-f]{64}", key):
            raise ValueError("Invalid archive object key")
        folder = self.config.folder_id
        data = self.request("GET", f"{API}/files", params={
            "q": f"'{folder}' in parents and trashed = false and appProperties has {{ key='archiveKey' and value='{key}' }}",
            "fields": f"nextPageToken,files({FIELDS})", "pageSize": 2,
        }).document
        if data.get("nextPageToken") or len(data["files"]) > 1:
            raise RemoteError("Archive key has duplicate objects")
        return data["files"][0] if data["files"] else None

    def begin(self, record):
        response = self.request("POST", UPLOAD, (200, 201, 409), params={"uploadType": "resumable", "fields": FIELDS},
                                headers={"X-Upload-Content-Type": "application/octet-stream",
                                         "X-Upload-Content-Length": str(record["bytes"])},
                                document={"id": record["id"], "name": record["key"],
                                          "parents": [self.config.folder_id],
                                          "appProperties": {"archiveKey": record["key"]}})
        if response.status == 409:
            raise Retryable("Reserved Drive ID exists; reconcile by ID")
        return response.headers["location"]

    def empty(self, record):
        self.create_small(record, b"")

    def create_small(self, record, payload):
        # Use a delimiter absent from the source bytes.
        from uuid import uuid4

        boundary = uuid4().hex
        while boundary.encode() in payload:
            boundary = uuid4().hex
        metadata = {"id": record["id"], "name": record["key"], "parents": [self.config.folder_id],
                    "appProperties": {"archiveKey": record["key"]}}
        data = (f"--{boundary}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n".encode()
                + canonical(metadata)
                + f"\r\n--{boundary}\r\nContent-Type: application/octet-stream\r\n\r\n".encode()
                + payload + f"\r\n--{boundary}--\r\n".encode())
        self.request("POST", UPLOAD, (200, 201, 409), params={"uploadType": "multipart", "fields": FIELDS},
                     headers={"Content-Type": f"multipart/related; boundary={boundary}"}, data=data)

    def put(self, session, size, offset=None, data=None):
        content_range = f"bytes */{size}" if offset is None else f"bytes {offset}-{offset + len(data) - 1}/{size}"
        response = self.request("PUT", session, (200, 201, 308, 404, 409, 410), data=data or b"",
                                headers={"Content-Range": content_range, "Content-Length": str(len(data or b""))})
        if response.status == 409:
            raise Retryable("Reserved Drive ID exists; reconcile by ID")
        if response.status in {404, 410}:
            raise SessionExpired("Upload session expired")
        if response.status != 308:
            return size
        match = re.fullmatch(r"bytes=0-([0-9]+)", response.headers.get("range", ""))
        if not match and "range" in response.headers:
            raise RemoteError("Invalid server upload range")
        result = int(match[1]) + 1 if match else 0
        if result >= size:
            raise RemoteError("Invalid incomplete upload offset")
        return result

    def conflicts(self, record, info):
        if (info["id"] != record["id"] or info.get("trashed") is not False
                or info.get("parents") != [self.config.folder_id]
                or info.get("appProperties", {}).get("archiveKey") != record["key"]
                or int(info["size"]) != record["bytes"]
                or (info.get("sha256Checksum") is not None and info["sha256Checksum"] != record["sha256"])
                or not str(info.get("version", "")).isdigit()
                or (record.get("version") and record["version"] != info["version"])):
            return True
        return False

    def match(self, record):
        info = self.metadata(record["id"])
        if info is None:
            raise RemoteError("Expected archive object missing")
        if self.conflicts(record, info):
            if record.get("version") and not self.conflicts({**record, "version": None}, info):
                raise VersionChanged("Remote object version differs from the pinned version")
            raise RemoteError("Remote metadata conflicts with archive identity")
        self.owner_only(record["id"])
        return info

    def settle(self, record, wait, anchor=None):
        """Return the metadata to pin for a still unpinned object once Drive has stopped moving it.

        OA-NAT-03: only one asynchronous v -> v+1 step is accepted, and only before the first pin.
        Everything else stays refused: identity conflicts, a second step, a jump, a decrease, any
        change to a field in SETTLE_FIXED, a checksum that changes or disappears, and an object
        that does not settle within SETTLE_MAX_READS. A pinned record is never settled: after
        the pin every version change is VersionChanged, as before. `anchor(version)` persists the
        first observed version (journal `settle_base`); a later settle of the same record starts
        from that base, so a retry or crash cannot buy a second step. The bytes are still verified
        by the caller's full readback against the local SHA-256; settling proves nothing about
        content.
        """
        if record.get("version") is not None:
            raise RemoteError("A pinned archive object is never settled again")
        anchored = record.get("settle_base")
        if anchored is not None and not _decimal(anchored):
            raise RemoteError("Invalid persisted settle anchor")
        first = self.match(record)
        observed = int(first["version"])
        if anchored is None:
            base = observed
            # R-MAS-A-1: persist the first observed version before any further read, so a retry,
            # timeout or crash while settling resumes from the same base. The single v -> v+1
            # allowance then holds across runs and is never granted a second time.
            if anchor is not None:
                anchor(str(base))
        else:
            base = int(anchored)
            if observed not in (base, base + 1):
                raise VersionChanged("Remote object version moved beyond the persisted settle anchor")
        current, quiet, reads = first, 0, 1
        while quiet < SETTLE_QUIET:
            if reads >= SETTLE_MAX_READS:
                raise VersionChanged("Remote object version did not settle")
            wait(SETTLE_INTERVAL)
            info = self.metadata(record["id"])
            reads += 1
            if info is None or self.conflicts(record, info):
                raise RemoteError("Remote metadata conflicts with archive identity")
            if (any(info.get(name) != current.get(name) for name in SETTLE_FIXED)
                    or set(info) - {"sha256Checksum"} != set(current) - {"sha256Checksum"}
                    or (current.get("sha256Checksum") is not None
                        and info.get("sha256Checksum") != current["sha256Checksum"])):
                raise RemoteError("Remote metadata changed while settling")
            version = int(info["version"])
            if version == int(current["version"]):
                quiet += 1
            elif version == base + 1:
                # Only reachable from `base`: once stepped, `current` is base + 1 itself.
                quiet = 0
            else:
                raise VersionChanged("Remote object version changed more than once while settling")
            current = info
        self.owner_only(record["id"])
        return current

    def blocks(self, record, start=0):
        info = self.match(record)
        size = record["bytes"]
        for offset in range(start, size, CHUNK):
            end = min(offset + CHUNK, size) - 1
            response = self.request("GET", f"{API}/files/{identifier(record['id'])}", (206,),
                                    params={"alt": "media"}, headers={"Range": f"bytes={offset}-{end}"})
            if (response.headers.get("content-range") != f"bytes {offset}-{end}/{size}"
                    or len(response.data) != end - offset + 1):
                raise RemoteError("Remote byte range mismatch")
            yield response.data
        if self.match(record)["version"] != info["version"]:
            raise VersionChanged("Remote object changed during readback")

    def readback(self, record):
        verified = hashlib.sha256()
        for block in self.blocks(record):
            verified.update(block)
        if verified.hexdigest() != record["sha256"]:
            raise RemoteError("Remote SHA-256 readback mismatch")

    def download(self, record, target, admission, *, maximum):
        """Resume at the durable prefix on a dedicated, exclusively managed cache."""
        from scripts.mt5_history_export import writer_lock

        target = Path(target)
        if target.parent.resolve(strict=True) != admission.cache.resolve(strict=True):
            raise ValueError("Target is outside the admitted cache")
        with writer_lock(target.parent):
            return self._download(record, target, admission, maximum)

    @contextmanager
    def replay_cache(self, record, admission, *, maximum):
        """Hold one verified downloaded object and release only this cache copy."""
        from scripts.mt5_history_export import private_root, writer_lock

        root = private_root(admission.cache).resolve(strict=True)
        key = record["sha256"]
        if not re.fullmatch(r"[0-9a-f]{64}", key):
            raise ValueError("Invalid cache content key")
        target = root / key
        with writer_lock(root):
            existed = target.exists()
            path = self._download(record, target, admission, maximum)
            try:
                yield path
            finally:
                if not existed:
                    path.unlink()

    def _download(self, record, target, admission, maximum):
        if (not str(record.get("version", "")).isdigit() or record["bytes"] <= 0 or record["bytes"] > maximum
                or target.name != record["sha256"]):
            raise RemoteError("Download requires a pinned version and admitted content key")
        partial = target.with_name(f".{target.name}.{identifier(record['id'])}.{record['version']}.part")
        if target.is_symlink() or partial.is_symlink():
            raise RemoteError("Linked cache artifact")
        occupied = cache_bytes(target.parent)
        if target.exists():
            admission.check(0, cache_used=occupied)
            if target.stat().st_size != record["bytes"] or digest(target) != record["sha256"]:
                raise RemoteError("Cached data checksum mismatch")
            return target
        offset = partial.stat().st_size if partial.exists() else 0
        remaining = record["bytes"] - offset
        admission.check(0, remaining, cache_used=occupied)
        with partial.open("ab") as stream:
            for block in self.blocks(record, offset):
                admission.check(0, remaining, cache_used=occupied)
                stream.write(block)
                stream.flush()
                os.fsync(stream.fileno())
                remaining -= len(block)
                occupied += len(block)
        if partial.stat().st_size != record["bytes"] or digest(partial) != record["sha256"]:
            partial.unlink()
            raise RemoteError("Downloaded data checksum mismatch")
        os.replace(partial, target)
        # Make the verified cache entry durable before anyone relies on it; errors propagate.
        sync_directory(target.parent)
        return target


def cache_bytes(root):
    """Count the locked cache in constant space, without following links."""
    occupied = 0
    with os.scandir(root) as entries:
        for entry in entries:
            info = entry.stat(follow_symlinks=False)
            if not stat.S_ISREG(info.st_mode):
                raise RemoteError("Replay cache must contain regular files only")
            occupied += info.st_size
    return occupied
