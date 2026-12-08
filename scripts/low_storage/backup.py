"""Publisher-side verification of independent AWS S3 restore receipts."""
from dataclasses import dataclass
import re
import time

from .storage import canonical, drive_sha

RECEIPT_TTL = 900
PROVIDER = "aws-s3"
SOURCE_PROVIDER = "google-drive"


@dataclass(frozen=True)
class BackupTrust:
    """Owner-pinned bucket ARN, STS account ID, provider and verifier public key."""
    destination_id: str
    account_id: str
    failure_domain: str
    public_key: bytes


def valid_destination(destination, account, provider):
    return (provider == PROVIDER
            and isinstance(account, str) and re.fullmatch(r"[0-9]{12}", account)
            and isinstance(destination, str)
            and re.fullmatch(r"arn:aws:s3:::[a-z0-9][a-z0-9-]{1,61}[a-z0-9]", destination))


def verify_receipt(backup, trust, primary, folder, records):
    if (not isinstance(trust, BackupTrust)
            or not valid_destination(trust.destination_id, trust.account_id, trust.failure_domain)
            or not isinstance(trust.public_key, bytes) or len(trust.public_key) != 32
            or not isinstance(backup, dict) or set(backup) != {"receipt", "ed25519"}):
        return None
    receipt, signature = backup["receipt"], backup["ed25519"]
    fields = ("destination_id", "account_id", "failure_domain", "provenance_ref", "restore_run_id")
    if (not isinstance(receipt, dict)
            or set(receipt) != {*fields, "schema", "source_provider", "source_account_id",
                                "source_destination_id", "primary_access_disabled", "restored",
                                "restored_at", "expires_at"}
            or not isinstance(signature, str) or not re.fullmatch(r"[0-9a-f]{128}", signature)
            or any(not isinstance(receipt[field], str) or not receipt[field].strip()
                   or receipt[field] != receipt[field].strip() for field in fields)):
        return None
    # Only S3 in the commercial AWS partition is qualified by this protocol.
    # Google Drive copies, including copies under any alternate Google identifier, are refused.
    if (type(receipt["schema"]) is not int or receipt["schema"] != 2
            or receipt["source_provider"] != SOURCE_PROVIDER or receipt["source_account_id"] != primary
            or receipt["source_destination_id"] != folder or receipt["primary_access_disabled"] is not True
            or (receipt["destination_id"], receipt["account_id"], receipt["failure_domain"])
            != (trust.destination_id, trust.account_id, trust.failure_domain)):
        return None
    restored_at, expires_at = receipt["restored_at"], receipt["expires_at"]
    if (type(restored_at) is not int or type(expires_at) is not int
            or not restored_at <= time.time() < expires_at
            or not 0 < expires_at - restored_at <= RECEIPT_TTL):
        return None
    expected = {r["id"]: {"bytes": r["bytes"], "sha256": r["sha256"]} for r in records}
    try:
        from cryptography.exceptions import InvalidSignature, UnsupportedAlgorithm
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
        from nacl.bindings import crypto_core_ed25519_is_valid_point
    except ImportError:
        return None
    try:
        if not crypto_core_ed25519_is_valid_point(trust.public_key):
            return None
        encoded = canonical(receipt)
        if canonical(receipt["restored"]) != canonical(expected):
            return None
        Ed25519PublicKey.from_public_bytes(trust.public_key).verify(bytes.fromhex(signature), encoded)
    except (InvalidSignature, UnsupportedAlgorithm, TypeError, ValueError, OverflowError, RecursionError):
        return None
    return {**{field: receipt[field] for field in fields}, "receipt_sha256": drive_sha(encoded),
            "restored_at": restored_at, "expires_at": expires_at}
