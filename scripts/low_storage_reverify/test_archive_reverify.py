"""LS-IQA-01 (independensi backup) dan LS-IQA-03 (duplikat setelah journal hilang + lag search).

Setiap pengujian memakai kode publikasi kandidat tanpa perubahan. Reservasi dibuat lewat
`Archive.reserve` yang asli (bukan disuntikkan langsung ke double), kecuali bila disebut lain.
"""
import hashlib
import hmac
import time
import json
from types import SimpleNamespace

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
import pytest

import test_c_archive as tc
from iqa_drive import Crash, IQADrive
from scripts.low_storage.archive import Archive, BackupTrust
from scripts.low_storage.drive import Drive, DriveConfig, RemoteError, Response
from scripts.low_storage.storage import Admission, canonical

custody = tc.custody
small_chunks = tc.small_chunks
SIGNER = Ed25519PrivateKey.from_private_bytes(b"r" * 32)
TRUST = BackupTrust("arn:aws:s3:::reverify-vault", "123456789012", "aws-s3",
                    SIGNER.public_key().public_bytes_raw())
PRIMARY = "iqa-primary-account"           # permissionId yang dilaporkan double untuk akun primer


def sha(data):
    return hashlib.sha256(data).hexdigest()


class HonestListDrive(IQADrive):
    """Double yang juga menerapkan lag search pada listing folder (`verify_empty`).

    Double yang diadopsi kandidat mengembalikan semua file untuk query tanpa `appProperties`
    tanpa memperhitungkan `search_lag`; Drive sungguhan tidak menjamin konsistensi itu.
    """

    corrupt_reservation_reads = False
    reservation_id = None

    def handle(self, method, path, headers, params, document, data):
        if path == "/drive/v3/files" and method == "GET" and "appProperties" not in params["q"]:
            now = len(self.calls)
            visible = [fid for fid, f in sorted(self.files.items()) if now - f["t"] >= self.search_lag]
            size = int(params["pageSize"])
            return Response(200, {}, {"files": [{"id": fid} for fid in visible[:size]],
                                      **({"nextPageToken": "more"} if len(visible) > size else {})})
        response = super().handle(method, path, headers, params, document, data)
        if (self.corrupt_reservation_reads and params.get("alt") == "media"
                and path.endswith("/" + str(self.reservation_id)) and response.data):
            response = Response(response.status, response.headers, data=bytes([response.data[0] ^ 0x20])
                                + response.data[1:])
        return response


def archive_for(tmp_path, drive, *, name="state", reservation=None, trust=TRUST):
    state = tmp_path / name
    state.mkdir(exist_ok=True)
    client = Drive(DriveConfig(IQADrive.FOLDER, lambda: "tok"), drive)
    admission = Admission(tmp_path, state, tmp_path, 10**9, 10**9, tc.Probe({tmp_path: ("v", 500 * tc.GB)}))
    return Archive(client, state, admission, reservation=reservation, backup_trust=trust, wait=lambda _: None)


def provision(custody, tmp_path, drive=None):
    """Jalur provisioning asli: ID reservasi dari generateIds, lalu `reserve` pada folder kosong."""
    drive = drive or HonestListDrive()
    archive = archive_for(tmp_path, drive, name="provision")
    reservation_id = archive.drive.allocate()
    drive.folder_anchor = reservation_id
    pin = archive.reserve(custody.out, custody.entry, custody.roots, reservation_id=reservation_id,
                          fresh_folder=True)
    drive.reservation_id = reservation_id
    return drive, pin


def publish(archive, custody, **kw):
    return archive.publish(custody.out, custody.entry, custody.roots, **kw)


def keyed(drive):
    keys = {}
    for fid, item in drive.files.items():
        keys.setdefault(item["meta"]["appProperties"].get("archiveKey"), []).append(fid)
    return keys


def assert_no_duplicates(drive, result):
    keys = keyed(drive)
    assert all(len(ids) == 1 for ids in keys.values()), keys
    manifest = json.loads(drive.files[result["manifest"]["id"]]["data"])
    assert len(drive.files) == len(manifest["objects"]) + 2      # objek + manifest + reservasi
    for obj in manifest["objects"].values():
        assert sha(drive.files[obj["id"]]["data"]) == obj["sha256"]
    assert "DELETE" not in drive.methods()


def signed(receipt, key=SIGNER):
    return {"receipt": receipt, "ed25519": key.sign(canonical(receipt)).hex()}


def receipt(drive, pin_id, **changes):
    restored = {fid: {"bytes": len(f["data"]), "sha256": sha(f["data"])}
                for fid, f in drive.files.items() if fid != pin_id}
    now = int(time.time())
    value = {"schema": 2, "source_provider": "google-drive", "restored_at": now, "expires_at": now + 900, "destination_id": TRUST.destination_id, "account_id": TRUST.account_id,
             "failure_domain": TRUST.failure_domain, "provenance_ref": "reverify-custody-record",
             "restore_run_id": "reverify-restore-1", "source_account_id": PRIMARY,
             "source_destination_id": IQADrive.FOLDER, "primary_access_disabled": True, "restored": restored}
    value.update(changes)
    return value


def catalog(archive):
    return json.loads(next(archive.state.glob("*.published.json")).read_bytes())


# ================================================================= LS-IQA-01

@pytest.mark.parametrize("label", [None, "Google-Drive", "google drive", "gdrive-second-folder", "otherFolderId",
                                   "same-account-copy", "usb-ssd"])
def test_01_original_repro_same_account_restore_is_not_backup(custody, tmp_path, label):
    """Repro asli: restore yang dialirkan dari klien Drive yang sama, dengan label apa pun."""
    drive, pin = provision(custody, tmp_path)
    archive = archive_for(tmp_path, drive, reservation=pin)
    client = archive.drive
    result = publish(archive, custody, backup=SimpleNamespace(failure_domain=label,
                                                              restore=lambda r: client.blocks(r)))
    assert result["backup_verified"] is False and result["backup_status"] == "BACKUP_NOT_ESTABLISHED"
    stored = catalog(archive)
    assert stored["backup_verified"] is False and "backup_provenance" not in stored


def test_01_authenticated_receipt_is_recorded_as_provenance(custody, tmp_path):
    drive, pin = provision(custody, tmp_path)
    archive = archive_for(tmp_path, drive, reservation=pin)
    publish(archive, custody)
    value = receipt(drive, pin["id"])
    result = publish(archive, custody, backup=signed(value))
    assert result["backup_status"] == "BACKUP_VERIFIED" and result["local_eviction_enabled"] is False
    stored = catalog(archive)
    assert stored["backup_provenance"]["receipt_sha256"] == sha(canonical(value))
    assert stored["backup_provenance"]["destination_id"] == TRUST.destination_id
    with pytest.raises(PermissionError):
        archive.delete_source(custody.roots[0])


REFUSALS = {
    "wrong-key": lambda d, p: signed(receipt(d, p), Ed25519PrivateKey.from_private_bytes(b"x" * 32)),
    "tag-uppercase": lambda d, p: {**signed(receipt(d, p)),
                                   "ed25519": signed(receipt(d, p))["ed25519"].upper()},
    "primary-access-still-enabled": lambda d, p: signed(receipt(d, p, primary_access_disabled=False)),
    "primary-access-truthy-string": lambda d, p: signed(receipt(d, p, primary_access_disabled="true")),
    "legacy-schema": lambda d, p: signed(receipt(d, p, schema=1)),
    "other-source-account": lambda d, p: signed(receipt(d, p, source_account_id="someone-else")),
    "other-source-folder": lambda d, p: signed(receipt(d, p, source_destination_id="otherFolder")),
    "destination-not-pinned": lambda d, p: signed(receipt(d, p, destination_id="vault-device-2")),
    "padded-field": lambda d, p: signed(receipt(d, p, provenance_ref=" ref")),
    "empty-run-id": lambda d, p: signed(receipt(d, p, restore_run_id="")),
    "missing-object": lambda d, p: signed(receipt(d, p, restored=dict(list(receipt(d, p)["restored"].items())[1:]))),
    "extra-object": lambda d, p: signed(receipt(d, p, restored={**receipt(d, p)["restored"],
                                                                "extra": {"bytes": 1, "sha256": "0" * 64}})),
    "reservation-included": lambda d, p: signed(receipt(d, None)),
    "not-a-dict": lambda d, p: [signed(receipt(d, p))],
}


@pytest.mark.parametrize("case", sorted(REFUSALS))
def test_01_receipt_refusals(custody, tmp_path, case):
    drive, pin = provision(custody, tmp_path)
    archive = archive_for(tmp_path, drive, reservation=pin)
    publish(archive, custody)
    result = publish(archive, custody, backup=REFUSALS[case](drive, pin["id"]))
    assert result["backup_status"] == "BACKUP_NOT_ESTABLISHED" and result["backup_verified"] is False


@pytest.mark.parametrize("trust", [None, BackupTrust(TRUST.destination_id, TRUST.account_id, TRUST.failure_domain,
                                                    b"k" * 31)], ids=["no-trust", "short-key"])
def test_01_missing_or_weak_trust_refuses(custody, tmp_path, trust):
    drive, pin = provision(custody, tmp_path)
    archive = archive_for(tmp_path, drive, reservation=pin, trust=trust)
    publish(archive, custody)
    assert publish(archive, custody, backup=signed(receipt(drive, pin["id"])))["backup_verified"] is False


def test_01_unavailable_primary_identity_refuses(custody, tmp_path):
    drive, pin = provision(custody, tmp_path)
    archive = archive_for(tmp_path, drive, reservation=pin)
    publish(archive, custody)
    original = drive.handle
    drive.handle = lambda m, p, h, q, d, b: (Response(200, {}, {"user": {}})
                                             if q.get("fields") == "user(permissionId)" else original(m, p, h, q, d, b))
    assert publish(archive, custody, backup=signed(receipt(drive, pin["id"])))["backup_verified"] is False


@pytest.mark.parametrize(("account", "provider"), [
    ("owner@example.invalid", "Google Drive"),
    (PRIMARY, "google-drive"),
    ("OWNER@example.invalid", "aws-s3"),
    ("arn:aws:iam::123456789012:root", "aws-s3"),
    (" 123456789012", "aws-s3"),
    ("123456789012", "Google Drive"),
    ("123456789012", "google-drive"),
])
def test_01_residual_same_account_under_other_identifier_namespace(custody, tmp_path, account, provider):
    """The original same-Drive readback is refused even with a valid verifier signature."""
    trust = BackupTrust(TRUST.destination_id, account, provider, TRUST.public_key)
    drive, pin = provision(custody, tmp_path)
    archive = archive_for(tmp_path, drive, reservation=pin, trust=trust)
    publish(archive, custody)
    restored = {}
    for fid in drive.files:
        if fid == pin["id"]:
            continue
        meta = drive.files[fid]
        record = {"id": fid, "key": meta["meta"]["name"], "bytes": len(meta["data"]),
                  "sha256": sha(meta["data"])}
        data = b"".join(archive.drive.blocks(record))               # dibaca dari akun primer yang sama
        restored[fid] = {"bytes": len(data), "sha256": sha(data)}
    value = receipt(drive, pin["id"], destination_id=trust.destination_id, account_id=trust.account_id,
                    failure_domain=trust.failure_domain, restored=restored)
    result = publish(archive, custody, backup=signed(value))
    assert result["backup_status"] == "BACKUP_NOT_ESTABLISHED"
    legacy = {**value, "schema": 1, "destination_id": "gdrive-second-folder",
              "account_id": "owner@example.invalid", "failure_domain": "Google Drive"}
    key = b"reverify-key-0123456789abcdef!!!"
    envelope = {"receipt": legacy, "hmac_sha256": hmac.digest(key, canonical(legacy), "sha256").hex()}
    assert publish(archive, custody, backup=envelope)["backup_status"] == "BACKUP_NOT_ESTABLISHED"


# ================================================================= LS-IQA-03

def creation_calls(custody, tmp_path):
    """Nomor request (relatif terhadap awal publikasi) yang dapat membuat objek di server."""
    drive, pin = provision(custody, tmp_path)
    start = len(drive.calls)
    publish(archive_for(tmp_path, drive, reservation=pin), custody)
    def creates(call):
        if call[0] == "POST":
            return True
        rng = call[2].get("Content-Range", "")
        if call[0] != "PUT" or "*" in rng or "-" not in rng:
            return False
        span, size = rng.split(" ", 1)[1].split("/")
        return int(span.split("-")[1]) == int(size) - 1          # potongan terakhir menyelesaikan objek

    return [i - start + 1 for i, call in enumerate(drive.calls) if i >= start and creates(call)]


@pytest.mark.parametrize("action", ["crash-after", "lose"])
def test_03_original_repro_journal_loss_with_search_lag_sweep(custody, tmp_path, action):
    """Repro asli diperluas: fault di SETIAP request yang dapat membuat objek, lalu seluruh state
    lokal (journal, manifest lokal, katalog) dihapus dan search tidak pernah mengejar."""
    (tmp_path / "probe").mkdir()
    points = creation_calls(custody, tmp_path / "probe")
    assert len(points) >= 4
    for k, point in enumerate(points):
        base = tmp_path / f"p{k}"
        base.mkdir()
        drive, pin = provision(custody, base)
        first = archive_for(base, drive, reservation=pin)
        target = len(drive.calls) + point
        drive.rule = lambda n, *a, t=target: action if n == t else None
        try:
            publish(first, custody)
        except (Crash, ConnectionError, RemoteError):
            pass
        drive.rule = None
        for path in first.state.iterdir():
            path.unlink()
        drive.search_lag = 10**6
        result = publish(archive_for(base, drive, name="restart", reservation=pin), custody)
        assert_no_duplicates(drive, result)


def test_03_reservation_corrupted_on_read_stops_without_writes(custody, tmp_path):
    drive, pin = provision(custody, tmp_path)
    drive.corrupt_reservation_reads = True
    start = len(drive.calls)
    with pytest.raises(RemoteError, match="RECONCILIATION_REQUIRED"):
        publish(archive_for(tmp_path, drive, reservation=pin), custody)
    assert {c[0] for c in drive.calls[start:]} == {"GET"} and len(drive.files) == 1


@pytest.mark.parametrize("change", ["folder-id", "pin-id", "repeated", "scope", "missing-role"])
def test_03_out_of_scope_or_ambiguous_plan_refused(custody, tmp_path, change):
    """Rencana bertanda tangan digest yang benar tetapi isinya ambigu tetap ditolak sebelum menulis."""
    drive, pin = provision(custody, tmp_path)
    plan = json.loads(drive.files[pin["id"]]["data"])
    roles = sorted(plan["ids"])
    if change == "folder-id":
        plan["ids"][roles[0]] = IQADrive.FOLDER
    elif change == "pin-id":
        plan["ids"][roles[0]] = pin["id"]
    elif change == "repeated":
        plan["ids"][roles[0]] = plan["ids"][roles[1]]
    elif change == "scope":
        plan["scope"] = {**plan["scope"], "sha256": "0" * 64}
    else:
        plan["ids"].pop(roles[0])
    data = canonical(plan)
    drive.replace(pin["id"], data)
    forged = {**pin, "bytes": len(data), "sha256": sha(data), "version": str(drive.files[pin["id"]]["version"])}
    start = len(drive.calls)
    with pytest.raises(RemoteError, match="RECONCILIATION_REQUIRED"):
        publish(archive_for(tmp_path, drive, reservation=forged), custody)
    assert {c[0] for c in drive.calls[start:]} == {"GET"} and len(drive.files) == 1


def test_03_reprovision_refused_when_folder_listing_is_current(custody, tmp_path):
    drive, pin = provision(custody, tmp_path)
    publish(archive_for(tmp_path, drive, reservation=pin), custody)
    again = archive_for(tmp_path, drive, name="again")
    drive.files.pop(pin["id"])
    with pytest.raises(RemoteError, match="archive folder already populated"):
        again.reserve(custody.out, custody.entry, custody.roots, reservation_id=pin["id"],
                      fresh_folder=True)


def test_03_lost_pin_reprovision_under_search_lag_refused(custody, tmp_path):
    """A lagging folder listing cannot override the original anchor."""
    drive, pin = provision(custody, tmp_path)
    result = publish(archive_for(tmp_path, drive, reservation=pin), custody)
    drive.search_lag = 10**6
    again = archive_for(tmp_path, drive, name="again")
    replacement = again.drive.allocate()
    start = len(drive.calls)
    with pytest.raises(RemoteError, match="creation-time reservation anchor"):
        again.reserve(custody.out, custody.entry, custody.roots, reservation_id=replacement,
                      fresh_folder=True)
    assert {call[0] for call in drive.calls[start:]} == {"GET"}
    assert_no_duplicates(drive, result)


def test_03_reservation_read_altered_into_valid_plan_refused(custody, tmp_path):
    """Pembacaan reservasi yang diubah menjadi rencana JSON yang tetap sah (ID lain, scope sama),
    tanpa sha256Checksum dari server, hanya dapat ditangkap oleh digest pin."""
    drive, pin = provision(custody, tmp_path)
    drive.sha_field = False
    original = drive.handle

    def altered(method, path, headers, params, document, data):
        response = original(method, path, headers, params, document, data)
        if params.get("alt") == "media" and path.endswith("/" + pin["id"]):
            response = Response(response.status, response.headers, data=response.data.replace(b"iqaId", b"iqaJd"))
        return response

    drive.handle = altered
    start = len(drive.calls)
    with pytest.raises(RemoteError, match="RECONCILIATION_REQUIRED"):
        publish(archive_for(tmp_path, drive, reservation=pin), custody)
    assert {c[0] for c in drive.calls[start:]} == {"GET"} and len(drive.files) == 1


def test_03_published_manifest_removed_remotely_stops_without_writes(custody, tmp_path):
    """Katalog lokal ada tetapi objek manifest publikasi hilang di server: berhenti, jangan unggah ulang."""
    drive, pin = provision(custody, tmp_path)
    archive = archive_for(tmp_path, drive, reservation=pin)
    result = publish(archive, custody)
    drive.files.pop(result["manifest"]["id"])
    start = len(drive.calls)
    with pytest.raises(RemoteError, match="RECONCILIATION_REQUIRED"):
        publish(archive, custody)
    assert {c[0] for c in drive.calls[start:]} == {"GET"}
    assert result["manifest"]["id"] not in drive.files


def test_03_competing_object_under_key_refused_before_any_upload(custody, tmp_path):
    """Objek lain dengan archiveKey yang sama sudah terindeks: tolak sebelum ID cadangan peran itu ditulis."""
    drive, pin = provision(custody, tmp_path)
    plan = json.loads(drive.files[pin["id"]]["data"])
    window = plan["window"]
    role = sorted(plan["ids"])[0]
    key = hashlib.sha256(canonical([window, role])).hexdigest()
    drive.put_object("competitor01", key, b"other writer")
    drive.files["competitor01"]["t"] = -10**6
    with pytest.raises(RemoteError, match="identity conflict"):
        publish(archive_for(tmp_path, drive, reservation=pin), custody)
    assert plan["ids"][role] not in drive.files
    assert not [fid for fid in drive.files if fid == plan["ids"]["publication"]]


@pytest.mark.parametrize("condition", ["expired", "future", "too-long", "ambiguous-primary", "missing"])
def test_01_revalidation_clears_previous_attestation(custody, tmp_path, condition):
    drive, pin = provision(custody, tmp_path)
    archive = archive_for(tmp_path, drive, reservation=pin)
    publish(archive, custody)
    value = receipt(drive, pin["id"])
    assert publish(archive, custody, backup=signed(value))["backup_verified"] is True
    now = value["restored_at"]
    if condition == "expired":
        value.update(restored_at=now - 900, expires_at=now)
    elif condition == "future":
        value.update(restored_at=now + 60, expires_at=now + 900)
    elif condition == "too-long":
        value["expires_at"] += 1
    elif condition == "ambiguous-primary":
        original = drive.handle
        drive.handle = lambda m, p, h, q, d, b: (
            Response(200, {}, {"user": {"permissionId": PRIMARY, "emailAddress": "alias@example.invalid"}})
            if q.get("fields") == "user(permissionId)" else original(m, p, h, q, d, b))
    evidence = None if condition == "missing" else signed(value)
    assert publish(archive, custody, backup=evidence)["backup_status"] == "BACKUP_NOT_ESTABLISHED"
    assert "backup_provenance" not in catalog(archive)


def test_01_verifier_uses_sts_and_owner_bound_s3_readback():
    from io import BytesIO

    from scripts.low_storage.backup_attest import restore_receipt
    from scripts.low_storage.backup import verify_receipt

    records = [{"id": "object1", "bytes": 5, "sha256": sha(b"vault")}]
    request = {"source_account_id": PRIMARY, "source_destination_id": IQADrive.FOLDER,
               "objects": {"object1": {"bytes": 5, "sha256": sha(b"vault")}}}
    sts = SimpleNamespace(get_caller_identity=lambda: {"Account": TRUST.account_id})
    restored = b"vault"

    def fetch(**kwargs):
        assert kwargs == {"Bucket": "reverify-vault", "Key": f"{IQADrive.FOLDER}/object1",
                          "ExpectedBucketOwner": TRUST.account_id}
        return {"Body": BytesIO(restored)}

    s3 = SimpleNamespace(get_object=fetch)
    args = (sts, s3, SIGNER, request, "reverify-vault", TRUST.account_id, "isolated-run")
    evidence = restore_receipt(*args)
    assert verify_receipt(evidence, TRUST, PRIMARY, IQADrive.FOLDER, records)
    restored = b"wrong"
    with pytest.raises(ValueError, match="digest"):
        restore_receipt(*args)
    sts.get_caller_identity = lambda: {"Account": "999999999999"}
    with pytest.raises(ValueError, match="canonical AWS"):
        restore_receipt(*args)


def test_01_invalid_verifier_public_point_refuses_forged_signature(custody, tmp_path):
    drive, pin = provision(custody, tmp_path)
    identity_point = b"\x01" + bytes(31)
    trust = BackupTrust(TRUST.destination_id, TRUST.account_id, TRUST.failure_domain, identity_point)
    archive = archive_for(tmp_path, drive, reservation=pin, trust=trust)
    publish(archive, custody)
    forged = {"receipt": receipt(drive, pin["id"]), "ed25519": (identity_point + bytes(32)).hex()}
    assert publish(archive, custody, backup=forged)["backup_status"] == "BACKUP_NOT_ESTABLISHED"
