"""Private archive publication and independent restore verification."""
from dataclasses import dataclass
import hmac
import json
from pathlib import Path
import time

from scripts.mt5_history_export import private_root, writer_lock
from .drive import CHUNK, RemoteError, Retryable, SessionExpired, identifier
from .storage import canonical, cloud_admit, digest, drive_sha, durable, private_file

RESERVATION_LIMIT = 1024 * 1024


@dataclass(frozen=True)
class BackupTrust:
    """Owner-pinned identity and credential for a qualified restore verifier."""
    destination_id: str
    account_id: str
    failure_domain: str
    key: bytes


class Archive:
    def __init__(self, drive, state, admission, *, reservation=None, backup_trust=None, wait=time.sleep):
        self.drive = drive
        self.state = private_root(Path(state)).resolve(strict=True)
        self.admission = admission
        self.wait = wait
        # Supply these through trusted deployment configuration, outside the journal.
        self.reservation = json.loads(canonical(reservation))
        self.backup_trust = backup_trust
        if self.state != admission.staging.resolve(strict=True):
            raise ValueError("Archive journal must be in the admitted staging directory")

    def retry(self, operation):
        for attempt in range(3):
            try:
                return operation()
            except Retryable:
                if attempt == 2:
                    raise
                self.wait(2**attempt)

    def _put(self, path, key, size, sha, save, records, file_id, *, committed=False):
        if path.stat().st_size != size or digest(path) != sha:
            raise RemoteError("Local artifact digest mismatch")
        record = records.get(key)
        found = self.retry(lambda: self.drive.find(key))
        if record is None:
            record = {"key": key, "bytes": size, "sha256": sha,
                      "id": file_id}
            records[key] = record
            save()
        if (record["bytes"], record["sha256"], record["id"]) != (size, sha, file_id):
            raise RemoteError("Archive journal conflicts with publication plan")
        if found and found["id"] != file_id:
            raise RemoteError("Archive object identity conflict")

        def transfer():
            if self.drive.metadata(record["id"]) is not None:
                return
            if committed or record.get("version"):
                raise RemoteError("Previously verified object disappeared")
            cloud_admit(self.drive.usage(), size)
            if size == 0:
                self.drive.empty(record)
                return
            if record.get("session"):
                try:
                    offset = self.drive.put(record["session"], size)
                except SessionExpired:
                    # A lost final response can be followed by an expired session.
                    if self.drive.metadata(record["id"]) is not None:
                        return
                    record.pop("session")
                    save()
                    raise Retryable("Retry with a fresh upload session") from None
            else:
                record["session"] = self.drive.begin(record)
                save()
                offset = 0
            with path.open("rb") as stream:
                while offset < size:
                    stream.seek(offset)
                    block = stream.read(min(CHUNK, size - offset))
                    if not block:
                        raise RemoteError("Local source changed during upload")
                    confirmed = self.drive.put(record["session"], size, offset, block)
                    if not offset < confirmed <= offset + len(block):
                        raise Retryable("Upload range did not advance")
                    offset = confirmed
        self.retry(transfer)
        if path.stat().st_size != size or digest(path) != sha:
            raise RemoteError("Local source changed during upload")
        record["version"] = self.retry(lambda: self.drive.match(record))["version"]
        self.retry(lambda: self.drive.readback(record))
        unique = self.retry(lambda: self.drive.find(key))
        if unique is not None and unique["id"] != record["id"]:
            raise RemoteError("Archive key conflicts with verified object")
        record.pop("session", None)
        save()
        return {name: record[name] for name in ("id", "key", "bytes", "sha256", "version")}

    def _write(self, path, value):
        data = canonical(value)
        used = sum(p.stat().st_size for p in self.state.iterdir() if p.is_file())
        self.admission.check(len(data), stage_used=used)
        durable(path, data)
        return data

    def _load_journal(self, path, default):
        return json.loads(path.read_bytes()) if path.exists() else default

    def _save_journal(self, path, state):
        self._write(path, state)

    def _create_reservation(self, record, data):
        self.retry(lambda: self.drive.create_small(record, data))

    def _inputs(self, partition_root, manifest_entry, roots):
        from .partition import load_partition

        manifest, partition = load_partition(partition_root, manifest_entry)
        if manifest["coverage_qualified"] is not False:
            raise RemoteError("Only diagnostic partitions are supported")
        sources = {}
        for root in roots:
            root = Path(root).resolve(strict=True)
            if root.name in sources:
                raise ValueError("Duplicate custody root")
            sources[root.name] = root
        items = []
        for item in manifest["custody"]:
            root, relative = item["path"].split("/", 1)
            items.append(("custody/" + item["path"], private_file(sources[root], relative), item))
        items += [("partition/" + partition.name, partition, manifest["partition"]),
                  ("partition/" + manifest_entry["path"], private_file(partition_root, manifest_entry["path"]),
                   {"sha256": manifest_entry["sha256"],
                    "bytes": private_file(partition_root, manifest_entry["path"]).stat().st_size})]
        identity = [manifest["feed"], manifest["instrument"], manifest["day"]]
        key = drive_sha(canonical(identity))
        return key, items

    @staticmethod
    def _reservation_key(key):
        return drive_sha(canonical([key, "reservation"]))

    def reserve(self, partition_root, manifest_entry, roots, *, reservation_id, fresh_folder=False):
        """Provision once in a dedicated, independently confirmed unused folder.

        Assign one Drive-generated reservation ID to the folder before calling.
        Persist the returned pin in trusted configuration before publishing.
        Recover a lost pin by direct ID inspection under operator reconciliation.
        """
        if fresh_folder is not True or self.reservation is not None:
            raise RemoteError("RECONCILIATION_REQUIRED: fresh archive provisioning required")
        key, items = self._inputs(partition_root, manifest_entry, roots)
        with writer_lock(self.state):
            self.retry(self.drive.verify_private)
            reservation_id = identifier(reservation_id)
            if self.retry(lambda: self.drive.metadata(reservation_id)) is not None:
                raise RemoteError("RECONCILIATION_REQUIRED: reservation already exists")
            self.retry(self.drive.verify_empty)
            roles = [role for role, _, _ in items] + ["publication"]
            plan = {"window": key, "folder": self.drive.config.folder_id, "scope": manifest_entry,
                    "ids": {role: self.retry(self.drive.allocate) for role in roles}}
            data = canonical(plan)
            if len(data) > RESERVATION_LIMIT:
                raise RemoteError("Archive reservation exceeds the single-request limit")
            record = {"id": reservation_id, "key": self._reservation_key(key),
                      "bytes": len(data), "sha256": drive_sha(data)}
            cloud_admit(self.retry(self.drive.usage), len(data))
            self._create_reservation(record, data)
            record["version"] = self.retry(lambda: self.drive.match(record))["version"]
            self.retry(lambda: self.drive.readback(record))
            return record

    def publish(self, partition_root, manifest_entry, roots, *, backup=None):
        """Publish using the original, externally retained Drive ID reservation."""
        key, items = self._inputs(partition_root, manifest_entry, roots)
        with writer_lock(self.state):
            return self._publish_locked(key, manifest_entry, items, backup)

    def _publish_locked(self, key, manifest_entry, items, backup):
        journal = self.state / f"{key}.journal.json"
        catalog = self.state / f"{key}.published.json"
        manifest_path = self.state / f"{key}.archive.json"
        if any(p.is_symlink() for p in (journal, catalog, manifest_path)):
            raise RemoteError("Linked archive state")
        self.admission.check(0)
        self.retry(self.drive.verify_private)
        pin = self.reservation
        if (not isinstance(pin, dict) or pin.get("key") != self._reservation_key(key)
                or not str(pin.get("version", "")).isdigit()
                or type(pin.get("bytes")) is not int or not 0 < pin["bytes"] <= RESERVATION_LIMIT):
            raise RemoteError("RECONCILIATION_REQUIRED: original publication reservation unavailable")
        try:
            encoded_plan = self.retry(lambda: b"".join(self.drive.blocks(pin)))
            if drive_sha(encoded_plan) != pin["sha256"]:
                raise RemoteError("Reservation SHA-256 readback mismatch")
            plan = json.loads(encoded_plan)
        except (ValueError, KeyError, RemoteError) as error:
            raise RemoteError(f"RECONCILIATION_REQUIRED: publication reservation could not be verified: {error}") from error
        roles = {role for role, _, _ in items} | {"publication"}
        if (not isinstance(plan, dict)
                or (plan.get("window"), plan.get("folder"), plan.get("scope"))
                != (key, self.drive.config.folder_id, manifest_entry)
                or not isinstance(plan.get("ids"), dict) or set(plan["ids"]) != roles):
            raise RemoteError("RECONCILIATION_REQUIRED: original publication plan unavailable or out of scope")
        try:
            ids = {role: identifier(value) for role, value in plan["ids"].items()}
        except ValueError as error:
            raise RemoteError("RECONCILIATION_REQUIRED: invalid reserved Drive ID") from error
        if len(set(ids.values())) != len(roles) or set(ids.values()) & {self.drive.config.folder_id, pin["id"]}:
            raise RemoteError("RECONCILIATION_REQUIRED: reserved Drive IDs are not distinct")
        state = self._load_journal(journal, {
            "scope": manifest_entry, "folder": self.drive.config.folder_id, "objects": {}})
        if state["scope"] != manifest_entry or state["folder"] != self.drive.config.folder_id:
            raise RemoteError("Archive publication scope changed")
        save = lambda: self._save_journal(journal, state)
        records = state["objects"]
        committed = self.retry(lambda: self.drive.metadata(ids["publication"])) is not None
        if catalog.exists() and not committed:
            raise RemoteError("RECONCILIATION_REQUIRED: published manifest disappeared")
        objects = {}
        for role, path, item in items:
            if role in objects:
                raise RemoteError("Duplicate publication role")
            objects[role] = self._put(path, drive_sha(canonical([key, role])),
                                      item["bytes"], item["sha256"], save, records,
                                      ids[role], committed=committed)
        value = {"schema": 1, "window": key, "partition_manifest": manifest_entry, "objects": objects}
        encoded = self._write(manifest_path, value)
        manifest_key = drive_sha(canonical([key, "publication"]))
        self.retry(self.drive.verify_private)
        remote = self._put(manifest_path, manifest_key, len(encoded), drive_sha(encoded), save, records,
                           ids["publication"], committed=committed)
        provenance = self._backup_provenance(backup, [*objects.values(), remote])
        result = {"manifest": remote, "backup_verified": provenance is not None,
                  "backup_status": "BACKUP_VERIFIED" if provenance else "BACKUP_NOT_ESTABLISHED",
                  "local_eviction_enabled": False}
        if provenance:
            result["backup_provenance"] = provenance
        self._write(catalog, result)
        return result

    def _backup_provenance(self, backup, records):
        """Authenticate the independent verifier's restore evidence before accepting it."""
        trust = self.backup_trust
        if (not isinstance(backup, dict) or not isinstance(trust, BackupTrust)
                or not isinstance(trust.key, bytes) or len(trust.key) < 32):
            return None
        receipt, tag = backup.get("receipt"), backup.get("hmac_sha256")
        if not isinstance(receipt, dict) or not isinstance(tag, str) or not tag.isascii():
            return None
        try:
            encoded = canonical(receipt)
        except (TypeError, ValueError):
            return None
        if not hmac.compare_digest(hmac.digest(trust.key, encoded, "sha256").hex(), tag):
            return None
        try:
            primary = self.retry(self.drive.owner_identity)
        except (RemoteError, ValueError):
            return None
        evidence_fields = ("destination_id", "account_id", "failure_domain", "provenance_ref", "restore_run_id")
        if any(not isinstance(receipt.get(field), str) or not receipt[field].strip()
               or receipt[field] != receipt[field].strip() for field in evidence_fields):
            return None
        if (receipt.get("schema") != 1 or receipt.get("source_account_id") != primary
                or receipt.get("source_destination_id") != self.drive.config.folder_id
                or receipt.get("primary_access_disabled") is not True
                or (receipt["destination_id"], receipt["account_id"], receipt["failure_domain"])
                != (trust.destination_id, trust.account_id, trust.failure_domain)
                or receipt["destination_id"].casefold() == self.drive.config.folder_id.casefold()
                or receipt["account_id"].casefold() == primary.casefold()
                or receipt["failure_domain"].casefold() == "google-drive"):
            return None
        expected = {r["id"]: {"bytes": r["bytes"], "sha256": r["sha256"]} for r in records}
        if canonical(receipt.get("restored")) != canonical(expected):
            return None
        return {**{field: receipt[field] for field in evidence_fields}, "receipt_sha256": drive_sha(encoded)}

    def delete_source(self, _path):
        raise PermissionError("This archive workflow never deletes source artifacts")
