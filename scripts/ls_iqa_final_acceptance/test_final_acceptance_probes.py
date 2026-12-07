"""Probe independen penerimaan final LS-IQA-01 (sintetis, tanpa jaringan, tanpa AWS/Google).

Dijalankan terhadap checkout kandidat yang dipin (6d2d79f), karena modul backup tidak ada di main:

    cd <checkout kandidat> && LSIQA_CANDIDATE=$PWD python -m pytest -q -p no:cacheprovider \
        <cabang QA>/scripts/ls_iqa_final_acceptance

Memakai fixture custody dan double Drive dari suite re-verifikasi kandidat; setiap probe di sini ditulis
untuk siklus ini.
"""
import os
import sys
import time
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace

CANDIDATE = Path(os.environ["LSIQA_CANDIDATE"]).resolve()
for p in (CANDIDATE, CANDIDATE / "scripts/low_storage_iqa", CANDIDATE / "scripts/low_storage_reverify"):
    sys.path.insert(0, str(p))

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

import test_archive_reverify as rv
from scripts.low_storage import backup as bk
from scripts.low_storage.backup import BackupTrust, verify_receipt
from scripts.low_storage.backup_attest import restore_receipt
from scripts.low_storage.drive import RemoteError, Response

custody = rv.custody
small_chunks = rv.small_chunks
TRUST, PRIMARY, FOLDER = rv.TRUST, rv.PRIMARY, rv.IQADrive.FOLDER


def setup(custody, tmp_path, trust=TRUST):
    drive, pin = rv.provision(custody, tmp_path)
    archive = rv.archive_for(tmp_path, drive, reservation=pin, trust=trust)
    rv.publish(archive, custody)
    return drive, pin, archive


def status(archive, custody, evidence):
    return rv.publish(archive, custody, backup=evidence)["backup_status"]


# ---------------------------------------------------------------- 1. identitas akun primer
@pytest.mark.parametrize("about", [
    {"user": {"permissionId": PRIMARY.upper()}},                   # beda huruf
    {"user": {"permissionId": PRIMARY + " "}},                     # padding
    {"user": {"permissionId": "owner@example.invalid"}},           # alias email
    {"user": [{"permissionId": PRIMARY}]},                         # bentuk ambigu
    {"user": {"permissionId": PRIMARY, "displayName": "x"}},       # metadata tambahan
    {},                                                            # tanpa user
    None,                                                          # dokumen kosong
])
def test_p1_identity_must_be_exact_provider_permission_id(custody, tmp_path, about):
    drive, pin, archive = setup(custody, tmp_path)
    original = drive.handle
    drive.handle = lambda m, p, h, q, d, b: (Response(200, {}, about)
                                             if q.get("fields") == "user(permissionId)" else original(m, p, h, q, d, b))
    assert status(archive, custody, rv.signed(rv.receipt(drive, pin["id"]))) == "BACKUP_NOT_ESTABLISHED"


def test_p1_identity_fetch_failure_does_not_abort_publication(custody, tmp_path):
    drive, pin, archive = setup(custody, tmp_path)
    original = drive.handle
    def handle(m, p, h, q, d, b):
        if q.get("fields") == "user(permissionId)":
            return Response(500, {}, {"error": {"errors": [{"reason": "backendError"}]}})
        return original(m, p, h, q, d, b)
    drive.handle = handle
    assert status(archive, custody, rv.signed(rv.receipt(drive, pin["id"]))) == "BACKUP_NOT_ESTABLISHED"


# ---------------------------------------------------------------- 2. klasifikasi independensi
@pytest.mark.parametrize("trust", [
    BackupTrust("arn:aws-us-gov:s3:::reverify-vault", "123456789012", "aws-s3", TRUST.public_key),
    BackupTrust("arn:aws-cn:s3:::reverify-vault", "123456789012", "aws-s3", TRUST.public_key),
    BackupTrust("arn:aws:s3:::reverify-vault/prefix", "123456789012", "aws-s3", TRUST.public_key),
    BackupTrust("arn:aws:s3:::Reverify-Vault", "123456789012", "aws-s3", TRUST.public_key),
    BackupTrust("arn:aws:s3:::reverify-vault", "12345678901", "aws-s3", TRUST.public_key),
    BackupTrust("arn:aws:s3:::reverify-vault", "1234567890123", "aws-s3", TRUST.public_key),
    BackupTrust("arn:aws:s3:::reverify-vault", "123456789012", "AWS-S3", TRUST.public_key),
    BackupTrust("arn:aws:s3:::reverify-vault", "123456789012", "gcs", TRUST.public_key),
    BackupTrust("arn:aws:s3:::reverify-vault", "123456789012", "usb-ssd", TRUST.public_key),
    BackupTrust("arn:aws:s3:::reverify-vault", "123456789012", "aws-s3", bytes(32)),
    BackupTrust("arn:aws:s3:::reverify-vault", "123456789012", "aws-s3", TRUST.public_key.hex()),
    ("arn:aws:s3:::reverify-vault", "123456789012", "aws-s3", TRUST.public_key),   # bukan BackupTrust
], ids=lambda t: "trust")
def test_p2_unqualified_trust_never_verifies(custody, tmp_path, trust):
    drive, pin, archive = setup(custody, tmp_path, trust=trust)
    value = rv.receipt(drive, pin["id"])
    if isinstance(trust, BackupTrust) and isinstance(trust.destination_id, str):
        value.update(destination_id=trust.destination_id, account_id=trust.account_id,
                     failure_domain=trust.failure_domain)
    assert status(archive, custody, rv.signed(value)) == "BACKUP_NOT_ESTABLISHED"


@pytest.mark.parametrize("change", [
    {"primary_access_disabled": 1}, {"schema": True}, {"schema": 2.0}, {"source_provider": "Google-Drive"},
    {"source_provider": "aws-s3"}, {"account_id": "999999999999"},
    {"restored_at": "now"}, {"expires_at": True},
])
def test_p2_type_confusion_refused(custody, tmp_path, change):
    drive, pin, archive = setup(custody, tmp_path)
    value = rv.receipt(drive, pin["id"])
    value.update(change)
    assert status(archive, custody, rv.signed(value)) == "BACKUP_NOT_ESTABLISHED"


def test_p2_extra_or_missing_envelope_fields_refused(custody, tmp_path):
    drive, pin, archive = setup(custody, tmp_path)
    good = rv.signed(rv.receipt(drive, pin["id"]))
    assert status(archive, custody, {**good, "note": "x"}) == "BACKUP_NOT_ESTABLISHED"
    bad = rv.receipt(drive, pin["id"]); bad["extra"] = 1
    assert status(archive, custody, rv.signed(bad)) == "BACKUP_NOT_ESTABLISHED"
    gone = rv.receipt(drive, pin["id"]); gone.pop("provenance_ref")
    assert status(archive, custody, rv.signed(gone)) == "BACKUP_NOT_ESTABLISHED"
    assert status(archive, custody, good) == "BACKUP_VERIFIED"           # kontrol


def test_p2_signature_by_publisher_side_key_refused(custody, tmp_path):
    """Kunci yang dipegang publisher (bukan verifier) tidak bisa menghasilkan bukti sah."""
    drive, pin, archive = setup(custody, tmp_path)
    rogue = Ed25519PrivateKey.generate()
    assert status(archive, custody, rv.signed(rv.receipt(drive, pin["id"]), rogue)) == "BACKUP_NOT_ESTABLISHED"


# ---------------------------------------------------------------- 3. masa berlaku & revalidasi
@pytest.mark.parametrize(("restored_off", "ttl", "ok"), [
    (0, 900, True), (-899, 900, True), (-900, 900, False), (-901, 900, False),
    (0, 901, False), (0, 0, False), (0, -1, False), (5, 900, False), (-10, 1, False),
])
def test_p3_validity_window_boundaries(custody, tmp_path, monkeypatch, restored_off, ttl, ok):
    drive, pin, archive = setup(custody, tmp_path)
    now = 2_000_000_000
    monkeypatch.setattr(bk.time, "time", lambda: float(now))
    value = rv.receipt(drive, pin["id"], restored_at=now + restored_off, expires_at=now + restored_off + ttl)
    expected = "BACKUP_VERIFIED" if ok else "BACKUP_NOT_ESTABLISHED"
    assert status(archive, custody, rv.signed(value)) == expected


def test_p3_receipt_reuse_within_window_then_expiry_clears(custody, tmp_path, monkeypatch):
    drive, pin, archive = setup(custody, tmp_path)
    now = [2_000_000_000.0]
    monkeypatch.setattr(bk.time, "time", lambda: now[0])
    evidence = rv.signed(rv.receipt(drive, pin["id"], restored_at=int(now[0]), expires_at=int(now[0]) + 900))
    assert status(archive, custody, evidence) == "BACKUP_VERIFIED"
    now[0] += 600
    assert status(archive, custody, evidence) == "BACKUP_VERIFIED"       # reuse dalam masa berlaku (didokumentasikan)
    now[0] += 300
    assert status(archive, custody, evidence) == "BACKUP_NOT_ESTABLISHED"
    assert "backup_provenance" not in rv.catalog(archive)


def test_p3_receipt_not_transferable_to_changed_object(custody, tmp_path):
    drive, pin, archive = setup(custody, tmp_path)
    value = rv.receipt(drive, pin["id"])
    first = next(iter(value["restored"]))
    value["restored"][first] = {**value["restored"][first], "sha256": "0" * 64}
    assert status(archive, custody, rv.signed(value)) == "BACKUP_NOT_ESTABLISHED"


# ---------------------------------------------------------------- 4. bukti tak lengkap
def test_p4_missing_crypto_dependency_fails_closed(custody, tmp_path, monkeypatch):
    drive, pin, archive = setup(custody, tmp_path)
    monkeypatch.setitem(sys.modules, "nacl.bindings", None)
    assert status(archive, custody, rv.signed(rv.receipt(drive, pin["id"]))) == "BACKUP_NOT_ESTABLISHED"


@pytest.mark.parametrize("evidence", [None, {}, {"receipt": {}, "ed25519": ""}, "receipt", 0,
                                      {"receipt": None, "ed25519": "0" * 128}])
def test_p4_incomplete_evidence_never_verified(custody, tmp_path, evidence):
    drive, pin, archive = setup(custody, tmp_path)
    result = rv.publish(archive, custody, backup=evidence)
    assert result["backup_status"] == "BACKUP_NOT_ESTABLISHED" and result["local_eviction_enabled"] is False


# ---------------------------------------------------------------- verifier sisi S3
def verifier_args(body=b"vault", account="123456789012", expected="123456789012", objects=None, bucket="reverify-vault"):
    sts = SimpleNamespace(get_caller_identity=lambda: {"Account": account})
    calls = []
    def get_object(**kw):
        calls.append(kw)
        return {"Body": BytesIO(body)}
    request = {"source_account_id": PRIMARY, "source_destination_id": FOLDER,
               "objects": objects if objects is not None else {"object1": {"bytes": 5, "sha256": rv.sha(b"vault")}}}
    return (sts, SimpleNamespace(get_object=get_object), rv.SIGNER, request, bucket, expected, "iso"), calls


@pytest.mark.parametrize("kw", [
    {"body": b"vault+extra"}, {"body": b"vau"}, {"account": "123456789013"}, {"objects": {}},
    {"bucket": "Bad_Bucket"}, {"bucket": "a"},
    {"objects": {"../x": {"bytes": 5, "sha256": rv.sha(b"vault")}}},
    {"objects": {"object1": {"bytes": "5", "sha256": rv.sha(b"vault")}}},
    {"objects": {"object1": {"bytes": 5, "sha256": rv.sha(b"vault").upper()}}},
])
def test_p5_verifier_refuses(kw):
    args, _ = verifier_args(**kw)
    with pytest.raises((ValueError, TypeError, KeyError)):
        restore_receipt(*args)


def test_p5_verifier_output_accepted_and_bound_to_owner():
    args, calls = verifier_args()
    evidence = restore_receipt(*args)
    assert all(c["ExpectedBucketOwner"] == "123456789012" for c in calls)
    records = [{"id": "object1", "bytes": 5, "sha256": rv.sha(b"vault")}]
    assert verify_receipt(evidence, TRUST, PRIMARY, FOLDER, records)
    assert not verify_receipt(evidence, TRUST, "other-primary", FOLDER, records)
    assert not verify_receipt(evidence, TRUST, PRIMARY, "otherFolder", records)
    assert evidence["receipt"]["expires_at"] - evidence["receipt"]["restored_at"] == bk.RECEIPT_TTL
