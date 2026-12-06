"""Private archive publication and independent restore verification."""
import hashlib
import json
from pathlib import Path
import time

from scripts.mt5_history_export import private_root, writer_lock
from .drive import CHUNK, RemoteError, Retryable, SessionExpired
from .storage import canonical, cloud_admit, digest, drive_sha, durable, private_file


class Archive:
    def __init__(self, drive, state, admission, *, wait=time.sleep):
        self.drive = drive
        self.state = private_root(Path(state)).resolve(strict=True)
        self.admission = admission
        self.wait = wait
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

    def _put(self, path, key, size, sha, save, records):
        if path.stat().st_size != size or digest(path) != sha:
            raise RemoteError("Local artifact digest mismatch")
        record = records.get(key)
        found = self.retry(lambda: self.drive.find(key))
        if record is None:
            record = {"key": key, "bytes": size, "sha256": sha,
                      "id": found["id"] if found else self.retry(self.drive.allocate)}
            records[key] = record
            save()
        if (record["bytes"], record["sha256"]) != (size, sha) or found and found["id"] != record["id"]:
            raise RemoteError("Archive object identity conflict")

        def transfer():
            if self.drive.metadata(record["id"]) is not None:
                return
            if record.get("version"):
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

    def publish(self, partition_root, manifest_entry, roots, *, backup=None):
        """Publish a pinned, verified window. Preserve all local custody."""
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
        with writer_lock(self.state):
            return self._publish_locked(key, manifest_entry, items, backup)

    def _publish_locked(self, key, manifest_entry, items, backup):
        journal = self.state / f"{key}.journal.json"
        catalog = self.state / f"{key}.published.json"
        manifest_path = self.state / f"{key}.archive.json"
        if any(p.is_symlink() for p in (journal, catalog, manifest_path)):
            raise RemoteError("Linked archive state")
        state = json.loads(journal.read_bytes()) if journal.exists() else {
            "scope": manifest_entry, "folder": self.drive.config.folder_id, "objects": {}}
        if state["scope"] != manifest_entry or state["folder"] != self.drive.config.folder_id:
            raise RemoteError("Archive publication scope changed")
        save = lambda: self._write(journal, state)
        self.admission.check(0)
        self.retry(self.drive.verify_private)
        records = state["objects"]
        objects = {}
        for role, path, item in items:
            if role in objects:
                raise RemoteError("Duplicate publication role")
            objects[role] = self._put(path, drive_sha(canonical([key, role])),
                                      item["bytes"], item["sha256"], save, records)
        value = {"schema": 1, "window": key, "partition_manifest": manifest_entry, "objects": objects}
        encoded = self._write(manifest_path, value)
        manifest_key = drive_sha(canonical([key, "publication"]))
        self.retry(self.drive.verify_private)
        remote = self._put(manifest_path, manifest_key, len(encoded), drive_sha(encoded), save, records)
        verified_backup = False
        if backup is not None:
            if backup.failure_domain in {"", self.drive.config.folder_id, "google-drive"}:
                raise RemoteError("Independent backup failure domain required")
            for record in [*objects.values(), remote]:
                restored = hashlib.sha256()
                size = 0
                for block in backup.restore(record):
                    restored.update(block)
                    size += len(block)
                    if size > record["bytes"]:
                        raise RemoteError("Independent backup restore exceeds expected size")
                if size != record["bytes"] or restored.hexdigest() != record["sha256"]:
                    raise RemoteError("Independent backup restore verification failed")
            verified_backup = True
        result = {"manifest": remote, "backup_verified": verified_backup, "local_eviction_enabled": False}
        self._write(catalog, result)
        return result

    def delete_source(self, _path):
        raise PermissionError("This archive workflow never deletes source artifacts")
