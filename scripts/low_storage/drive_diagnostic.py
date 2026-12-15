"""Owner-operated Windows diagnostics with a fixed synthetic archive fixture."""
import argparse
import json
import os
from pathlib import Path
import re
import sys
import time
from urllib.parse import parse_qsl, urlsplit

from .archive import Archive
from .drive import (API, CHUNK, FIELDS, UPLOAD, AuthorizationExpired, Drive, DriveConfig, RemoteError, identifier,
                    valid_journal_version)
from .http_transport import HttpsTransport
from .oauth_windows import (ProtectionError, TokenEndpointUnavailable, TokenProvider, WindowsStore, browser_grant,
                            desktop_client, exchange_token)
from .storage import Admission, canonical, cloud_admit, digest, drive_sha, durable, sync_directory
from scripts.mt5_history_export import private_root

FOLDER = "application/vnd.google-apps.folder"
FIXTURE_BYTES = 25 * 1024 * 1024
BUDGET = 40 * 1024 * 1024
# Includes bounded allowance for reservations, manifests and other small objects.
TOTAL_REMOTE = FIXTURE_BYTES + 1024 * 1024
# Exit codes: 0 success, 2 refused (fail closed), 3 synthetic interruption,
# 4 token endpoint temporarily unavailable (saved grant kept; retry, do not reauthorize).
TOKEN_ENDPOINT_RETRY_EXIT = 4
WRITE_GRANTS = {"provision": "CREATE_PRIVATE_ROOT", "upload": "WRITE_SYNTHETIC",
                "interrupt": "INTERRUPT_SYNTHETIC", "resume": "RESUME_SYNTHETIC"}


class Interrupted(RemoteError):
    pass


def account(drive, expected_email, expected_id=None):
    user = drive.request("GET", f"{API}/about", params={"fields": "user(emailAddress,permissionId)"}).document["user"]
    permission_id = identifier(user["permissionId"])
    if user.get("emailAddress", "").casefold() != expected_email or (
            expected_id is not None and permission_id != expected_id):
        raise RemoteError("Google account binding mismatch")
    return permission_id


# Query keys of a resumable session URI as Google returns it (owner native evidence
# 11 Dec 2026, OA-NAT-02). Keys we sent must come back with the value we sent;
# Google's own keys are opaque but must be single, non-empty and printable.
SESSION_ECHOED = {"uploadType": "resumable", "fields": FIELDS}
SESSION_OPAQUE = {"upload_id", "session_crd", "upload_protocol"}
OPAQUE_VALUE = re.compile(r"[\x21-\x7e]{1,4096}")


def session_endpoint(url):
    """True only for a single-valued Drive upload session URI on the pinned origin."""
    parsed = urlsplit(url)
    if (parsed.scheme, parsed.netloc, parsed.path) != ("https", "www.googleapis.com", "/upload/drive/v3/files") \
            or parsed.fragment:
        return False
    try:
        pairs = parse_qsl(parsed.query, keep_blank_values=True, strict_parsing=True)
    except ValueError:
        return False
    query = dict(pairs)
    if len(query) != len(pairs) or "upload_id" not in query \
            or set(query) - SESSION_OPAQUE - set(SESSION_ECHOED):
        return False
    return all(query[key] == value for key, value in SESSION_ECHOED.items() if key in query) \
        and all(OPAQUE_VALUE.fullmatch(query[key]) for key in SESSION_OPAQUE if key in query)


class BoundDrive(Drive):
    def __init__(self, config, exchange, state, provider=None, *, write=False, interrupt=False):
        super().__init__(config, exchange)
        self.state, self.provider = state, provider
        self.write, self.interrupt = write, interrupt

    def request(self, method, url, allowed=(200,), **kwargs):
        allocation = url == f"{API}/files/generateIds"
        mutation = method != "GET" or allocation
        if mutation and not self.write:
            raise RemoteError("Read-only command refused a Drive mutation")
        if method == "PUT" and not session_endpoint(url):
            raise RemoteError("Unexpected resumable session endpoint")
        if method == "POST" and url not in (UPLOAD, f"{API}/files"):
            raise RemoteError("Unexpected diagnostic write endpoint")
        if mutation:
            # Refresh before checking these guards so they use the same grant.
            self.config.token_provider()
            account(self, self.state["email"], self.state["owner"])
            if self.state.get("folder"):
                self.verify_private()
        try:
            return super().request(method, url, allowed, **kwargs)
        except AuthorizationExpired:
            if self.provider is not None:
                self.provider.invalidate()
            raise

    def verify_private(self):
        folder = self.config.folder_id
        if folder != self.state.get("folder") or not self.state.get("parent"):
            raise RemoteError("Archive root binding mismatch")
        info = self.request("GET", f"{API}/files/{folder}", params={
            "fields": "id,parents,trashed,mimeType,ownedByMe,owners(permissionId),driveId,shared",
        }).document
        if (info.get("id") != folder or info.get("parents") != [self.state["parent"]]
                or info.get("trashed") is not False or info.get("mimeType") != FOLDER
                or info.get("ownedByMe") is not True or info.get("shared") is not False
                or info.get("driveId") or info.get("owners") != [{"permissionId": self.state["owner"]}]):
            raise RemoteError("Archive folder identity or privacy could not be verified")
        self.owner_only(folder)

    def owner_only(self, file_id):
        permissions = self.request("GET", f"{API}/files/{identifier(file_id)}/permissions",
                                   params={"fields": "nextPageToken,permissions(id,type,role,deleted)"}).document
        entries = permissions["permissions"]
        if (permissions.get("nextPageToken") or len(entries) != 1
                or entries[0].get("id") != self.state["owner"] or entries[0].get("type") != "user"
                or entries[0].get("role") != "owner" or entries[0].get("deleted", False)):
            raise RemoteError("Drive access must match the pinned owner only")

    def put(self, session, size, offset=None, data=None):
        confirmed = super().put(session, size, offset, data)
        if self.interrupt and offset is not None and confirmed == CHUNK < size:
            raise Interrupted("Synthetic transfer stopped after one confirmed chunk")
        return confirmed


def update(store, state, **fields):
    updated = {**state, **fields}
    store.save(updated)
    state.update(updated)


class DiagnosticArchive(Archive):
    def __init__(self, drive, store, state, admission, *, settle_wait=None):
        super().__init__(drive, store.root, admission, reservation=state.get("reservation"),
                         settle_wait=settle_wait)
        self.store, self.pins = store, state

    def _inputs(self, partition_root, manifest_entry, roots):
        # This entry point accepts no owner-supplied file or acquisition plan.
        fixtures = (("empty", 0), ("one-byte", 1), ("multi-chunk", FIXTURE_BYTES))
        items = []
        for role, size in fixtures:
            path = self.state / f"fixture-{role}.bin"
            items.append((role, path, {"bytes": size, "sha256": digest(path)}))
        return drive_sha(canonical(manifest_entry)), items

    def _load_journal(self, path, default):
        return self.pins.get("journal", default)

    def _save_journal(self, path, state):
        update(self.store, self.pins, journal=state)

    def _create_reservation(self, record, data):
        # Save both original IDs and exact plan before attempting the remote write.
        update(self.store, self.pins, pending_reservation=record, plan=json.loads(data))
        super()._create_reservation(record, data)

    def _anchor_reservation(self, record):
        update(self.store, self.pins, pending_reservation=dict(record))


FIXTURE = {"diagnostic": "xauusd-fixed-synthetic-v1"}


def folder_parent(folder, info):
    # The drive.file scope cannot read the My Drive root (files/root answers 404, OA-NAT-01).
    # Pin the single parent Drive reports for the folder this client created there.
    parents = info.get("parents") if isinstance(info, dict) else None
    if (not isinstance(info, dict) or info.get("id") != folder or not isinstance(parents, list)
            or len(parents) != 1 or parents[0] == "root"):
        raise RemoteError("Archive folder parent could not be pinned")
    return identifier(parents[0])


def provision(drive, store, state):
    if state.get("folder"):
        raise RemoteError("Archive root already pinned")
    cloud_admit(drive.usage(), TOTAL_REMOTE)
    pending = state.get("pending_folder")
    if not pending:
        pending = {"folder": drive.allocate(), "folder_anchor_id": drive.allocate()}
        update(store, state, pending_folder=pending)
    folder = pending["folder"]
    if not pending.get("folder_anchor_id"):
        raise RemoteError("RECONCILIATION_REQUIRED: legacy pending folder has no creation-time anchor")
    info = drive.metadata(folder)
    if info is None:
        drive.request("POST", f"{API}/files", (200, 201, 409), params={"fields": FIELDS},
                      document={"id": folder, "name": "XAUUSD QuantLab Synthetic Diagnostic",
                                "mimeType": FOLDER, "parents": [pending.get("parent") or "root"],
                                "appProperties": {"archiveReservationId": pending["folder_anchor_id"]}})
        info = drive.metadata(folder)
    # A legacy pending record keeps its original parent; verify_private refuses a mismatch.
    pending = {**pending, "parent": pending.get("parent") or folder_parent(folder, info)}
    bound = BoundDrive(DriveConfig(folder, drive.config.token_provider), drive.exchange, {**state, **pending})
    bound.verify_private()
    bound.verify_reservation_anchor(pending["folder_anchor_id"])
    bound.verify_empty()
    update(store, state, **pending, pending_folder=None)


def reconciliation(drive, state):
    if state.get("pending_folder"):
        candidate = state["pending_folder"]
        info = drive.metadata(candidate["folder"])
        if info is not None:
            candidate = {**candidate, "parent": candidate.get("parent") or folder_parent(candidate["folder"], info)}
            BoundDrive(DriveConfig(candidate["folder"], drive.config.token_provider),
                       drive.exchange, {**state, **candidate}).verify_private()
    if state.get("folder"):
        drive.verify_private()
    pin = state.get("reservation") or state.get("pending_reservation")
    if not pin:
        return
    listed_pin = drive.find(pin["key"])
    if listed_pin is not None and listed_pin["id"] != pin["id"]:
        raise RemoteError("Duplicate reservation identity")
    if state.get("reservation") or listed_pin is not None or drive.metadata(pin["id"]) is not None:
        drive.readback(pin)
    records = state.get("journal", {}).get("objects", {})
    key = drive_sha(canonical(FIXTURE))
    for role, file_id in state["plan"]["ids"].items():
        object_key = drive_sha(canonical([key, role]))
        record = records.get(object_key)
        info = drive.metadata(file_id)
        found = drive.find(object_key)
        if found is not None and found["id"] != file_id:
            raise RemoteError("Duplicate archive object identity")
        if record and (record["id"] != file_id or record["key"] != object_key):
            raise RemoteError("Archive custody record changed")
        if record and (info is not None or record.get("version")):
            drive.match(record)
        elif info is not None or found is not None:
            raise RemoteError("Unreconciled or duplicate archive object")


# Real pauses between OA-NAT-03 settle reads. Synthetic tests replace it; the CLI never does.
SETTLE_WAIT = time.sleep


def transfer(command, drive, store, state, admission):
    drive.verify_private()
    reservation = state.get("reservation")
    if command == "resume" and not state.get("reservation_id"):
        raise RemoteError("No original reservation to resume")
    if command != "resume" and state.get("reservation_id"):
        raise RemoteError("Existing synthetic window requires resume")
    if state.get("published"):
        raise RemoteError("Synthetic window already published")
    cloud_admit(drive.usage(), TOTAL_REMOTE)
    # Never read or replace arbitrary owner content, including links.
    for role, payload in (("empty", b""), ("one-byte", b"X"), ("multi-chunk", b"X" * FIXTURE_BYTES)):
        path = store.root / f"fixture-{role}.bin"
        if os.path.lexists(path):
            store.check(path)
        else:
            occupied = sum(item.stat().st_size for item in store.root.iterdir() if item.is_file())
            admission.check(len(payload) + 1024 * 1024, stage_used=occupied)
            durable(path, payload)
            store.check(path)
        if path.stat().st_size != len(payload) or digest(path) != drive_sha(payload):
            raise RemoteError("Fixed synthetic fixture changed")
    key = drive_sha(canonical(FIXTURE))
    for suffix in ("archive.json", "published.json"):
        path = store.root / f"{key}.{suffix}"
        if os.path.lexists(path):
            store.check(path)
    archive = DiagnosticArchive(drive, store, state, admission, settle_wait=SETTLE_WAIT)
    if not reservation:
        pending = state.get("pending_reservation")
        if pending:
            encoded = canonical(state["plan"])
            if (pending["id"] != state["reservation_id"] or len(encoded) != pending["bytes"]
                    or drive_sha(encoded) != pending["sha256"]):
                raise RemoteError("Original reservation plan changed")
            if not valid_journal_version(pending) or "version" in pending:
                raise RemoteError("Invalid pending reservation record")
            if drive.metadata(pending["id"]) is None:
                if pending.get("settle_base") is not None:
                    raise RemoteError("Previously observed reservation disappeared before its pin")
                drive.verify_reservation_anchor(pending["id"])
                drive.verify_empty()
                drive.create_small(pending, encoded)

            def anchor(version):
                pending["settle_base"] = version
                update(store, state, pending_reservation=dict(pending))
            reservation = {**pending, "version": drive.settle(pending, archive.settle_wait, anchor)["version"]}
            drive.readback(reservation)
        else:
            reservation_id = state.get("reservation_id") or state.get("folder_anchor_id")
            if not reservation_id:
                raise RemoteError("RECONCILIATION_REQUIRED: original reservation ID unavailable")
            drive.verify_reservation_anchor(reservation_id)
            update(store, state, reservation_id=reservation_id)
            reservation = archive.reserve(store.root, FIXTURE, (), reservation_id=reservation_id, fresh_folder=True)
        update(store, state, reservation=reservation)
        archive.reservation = reservation
    reconciliation(drive, state)
    archive.publish(store.root, FIXTURE, ())
    update(store, state, published=True)
    return "SYNTHETIC_SHA256_VERIFIED"


RESTORE_GRANT = "RESTORE_SYNTHETIC"
RESTORE_INCOMPLETE = "RESTORE_INCOMPLETE"


def restore(drive, store, state, target, admission):
    """Download the published synthetic window into a new directory and verify every byte.

    Drive stays read-only (the bound client refuses mutations). Nothing existing is
    replaced: the target must not exist and must sit outside the private store and outside
    any Git repository. Files are written to `<target>.RESTORE_INCOMPLETE` (created
    exclusively) and the directory takes the target name only after every byte is verified.
    """
    if not state.get("published"):
        raise RemoteError("Nothing published to restore")
    target = Path(target)
    if not target.is_absolute() or os.path.lexists(target):
        raise RemoteError("Restore target must be a new absolute directory")
    parent = private_root(target.parent.resolve(strict=True))
    root = store.root.resolve(strict=True)
    if parent == root or root in parent.parents:
        raise RemoteError("Restore target must be outside the private store")
    key = drive_sha(canonical(FIXTURE))
    records = state["journal"]["objects"]
    expected = [(role, store.root / f"fixture-{role}.bin") for role in ("empty", "one-byte", "multi-chunk")]
    expected.append(("publication", store.root / f"{key}.archive.json"))
    planned = []
    for role, local in expected:
        record = records.get(drive_sha(canonical([key, role])))
        store.check(local)
        if (not record or record["id"] != state["plan"]["ids"][role] or not str(record.get("version", "")).isdigit()
                or local.stat().st_size != record["bytes"] or digest(local) != record["sha256"]):
            raise RemoteError("Published custody record does not match the local fixture")
        planned.append((role, record))
    # C1-11: write into a sibling named as incomplete and give it the target name only after every
    # object is verified. A failure, timeout or killed process leaves no target at all, only the
    # explicitly named staging directory; nothing is deleted. A leftover one blocks reuse of the name.
    staging = target.with_name(f"{target.name}.{RESTORE_INCOMPLETE}")
    if os.path.lexists(staging):
        raise RemoteError("An earlier incomplete restore exists; choose a new target")
    staging.mkdir()
    admission = Admission(admission.system, store.root, staging, 0, BUDGET, probe=admission.probe)
    total = 0
    for role, record in planned:
        path = staging / record["sha256"]
        if record["bytes"] == 0:
            drive.match(record)
            with path.open("xb"):
                pass
        else:
            drive.download(record, path, admission, maximum=FIXTURE_BYTES)
        # Independent recomputation from the restored file, not from the download stream.
        if path.stat().st_size != record["bytes"] or digest(path) != record["sha256"]:
            raise RemoteError("Restored data checksum mismatch")
        total += record["bytes"]
    # Every verified entry must be durable before the directory takes the target name; a failed
    # flush raises and leaves only the explicitly incomplete staging directory.
    sync_directory(staging)
    if os.path.lexists(target):
        raise RemoteError("Restore target must be a new absolute directory")
    os.rename(staging, target)
    sync_directory(target.parent)
    return f"RESTORE_SHA256_VERIFIED files={len(planned)} bytes={total}"


def run(command, store, exchange, admission, *, grant=None, expected_email=None, interactive=browser_grant,
        target=None):
    if command in WRITE_GRANTS and grant != WRITE_GRANTS[command]:
        raise RemoteError("Separate explicit authorization required for this write")
    if command == "restore" and (grant != RESTORE_GRANT or target is None):
        raise RemoteError("Separate explicit authorization and a new target are required for restore")
    admission.check(0)
    state = store.load()
    if command == "preflight":
        return "OFFLINE_PREFLIGHT_OK"
    client = desktop_client(store.client())
    client_id = client["installed"]["client_id"]
    if state and state.get("client_id") != client_id:
        raise RemoteError("Original OAuth client required")
    if command == "authorize":
        if state or not expected_email or not re.fullmatch(r"[^\s@]+@[^\s@]+", expected_email):
            raise RemoteError("Initial authorization requires a new installation and expected account")
        state = {"client_id": client_id, "email": expected_email.casefold()}
    elif not state:
        raise AuthorizationExpired("Explicit initial authorization required")

    def bound(token_provider, **options):
        return BoundDrive(DriveConfig(state.get("folder") or "root", token_provider),
                          exchange, state, **options)

    def validate(token):
        drive = bound(lambda: token)
        owner = account(drive, state["email"], state.get("owner"))
        if "owner" not in state:
            state["owner"] = owner
        reconciliation(drive, state)

    provider = TokenProvider(store, state, client, exchange, validate)
    if command in {"authorize", "reauthorize"}:
        token = exchange_token(exchange, client, interactive(client))
        provider.install(token)
        return "AUTHORIZATION_BOUND" if command == "authorize" else "REAUTHORIZED_RECONCILED"

    if command == "refresh":
        provider(force=True)
        return "REFRESH_VERIFIED"
    drive = bound(provider, provider=provider, write=command in WRITE_GRANTS, interrupt=command == "interrupt")
    account(drive, state["email"], state["owner"])
    if command in {"inspect", "reconcile"}:
        reconciliation(drive, state)
        if command == "reconcile":
            return "READ_ONLY_RECONCILED"
        free = drive.usage()
        cloud_admit(free, TOTAL_REMOTE)
        return f"READ_ONLY_OK free_bytes={free} folder={'verified' if state.get('folder') else 'pending'}"
    if command == "provision":
        provision(drive, store, state)
        return "PRIVATE_ROOT_PINNED"
    if command == "restore":
        return restore(drive, store, state, target, admission)
    return transfer(command, drive, store, state, admission)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("preflight", "authorize", "inspect", "provision", "upload",
                                           "interrupt", "resume", "refresh", "reauthorize", "reconcile",
                                           "restore"))
    parser.add_argument("--approve", choices=(*WRITE_GRANTS.values(), RESTORE_GRANT))
    parser.add_argument("--target", help="restore only: new absolute directory outside the private store")
    args = parser.parse_args()
    try:
        if args.command in WRITE_GRANTS and args.approve != WRITE_GRANTS[args.command]:
            raise RemoteError("Separate explicit authorization required for this write")
        store = WindowsStore(Path(os.environ["LOCALAPPDATA"]) / "XAUUSD QuantLab" / "DriveOAuth")
        admission = Admission(Path(os.environ["SystemDrive"] + "\\"), store.root, store.root, BUDGET, 0)
        if args.command == "preflight":
            print(run(args.command, store, None, admission))
            return 0
        with store.locked():
            if args.command in {"authorize", "reauthorize"} and not sys.stdin.isatty():
                raise AuthorizationExpired("An interactive terminal is required")
            email = input("Expected Google account email (local only): ") if args.command == "authorize" else None
            print(run(args.command, store, HttpsTransport(), admission, grant=args.approve, expected_email=email,
                      target=args.target))
    except Interrupted:
        print("SYNTHETIC_INTERRUPTED_RUN_RESUME")
        return 3
    except TokenEndpointUnavailable:
        print("TOKEN_ENDPOINT_UNAVAILABLE_RETRY", file=sys.stderr)
        return TOKEN_ENDPOINT_RETRY_EXIT
    except AuthorizationExpired:
        print("AUTHORIZATION_REQUIRED_OR_REFUSED", file=sys.stderr)
        return 2
    except ProtectionError:
        print("CREDENTIAL_PROTECTION_REFUSED", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("CANCELLED", file=sys.stderr)
        return 2
    except Exception:
        # Endpoint payloads, request URLs, filesystem paths and identifiers stay private.
        print("DIAGNOSTIC_REFUSED_CHECK_CAPACITY_BINDING_AND_LOCAL_STATE", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
