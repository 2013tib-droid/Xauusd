"""Run on the independent verifier after primary access has been disabled."""
import argparse
from contextlib import closing
import hashlib
import json
from pathlib import Path
import re
import time
import uuid

from .backup import PROVIDER, RECEIPT_TTL, SOURCE_PROVIDER, valid_destination
from .drive import identifier
from .storage import canonical


def restore_receipt(sts, s3, key, request, bucket, expected_account, provenance):
    account = sts.get_caller_identity()["Account"]
    destination = f"arn:aws:s3:::{bucket}"
    if account != expected_account or not valid_destination(destination, account, PROVIDER):
        raise ValueError("Unexpected canonical AWS restore account or bucket")
    primary = identifier(request["source_account_id"])
    folder = identifier(request["source_destination_id"])
    expected = request["objects"]
    if not isinstance(expected, dict) or not expected:
        raise ValueError("Expected restore inventory is missing")
    restored = {}
    for object_id, record in expected.items():
        identifier(object_id)
        if (type(record["bytes"]) is not int or record["bytes"] < 0
                or not re.fullmatch(r"[0-9a-f]{64}", record["sha256"])):
            raise ValueError("Invalid restore inventory")
        data = s3.get_object(Bucket=bucket, Key=f"{folder}/{object_id}", ExpectedBucketOwner=account)
        digest = hashlib.sha256()
        size = 0
        with closing(data["Body"]) as stream:
            while block := stream.read(1024 * 1024):
                size += len(block)
                if size > record["bytes"]:
                    raise ValueError("Restored object exceeds expected size")
                digest.update(block)
        restored[object_id] = {"bytes": size, "sha256": digest.hexdigest()}
        if restored[object_id] != record:
            raise ValueError("Restored object failed byte and digest verification")
    now = int(time.time())
    receipt = {"schema": 2, "source_provider": SOURCE_PROVIDER, "source_account_id": primary,
               "source_destination_id": folder, "primary_access_disabled": True,
               "destination_id": destination, "account_id": account, "failure_domain": PROVIDER,
               "provenance_ref": provenance, "restore_run_id": str(uuid.uuid4()), "restored": restored,
               "restored_at": now, "expires_at": now + RECEIPT_TTL}
    return {"receipt": receipt, "ed25519": key.sign(canonical(receipt)).hex()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inventory", type=Path, required=True)
    parser.add_argument("--bucket", required=True)
    parser.add_argument("--account", required=True)
    parser.add_argument("--region", required=True)
    parser.add_argument("--key", type=Path, required=True, help="Verifier-only raw Ed25519 private key")
    parser.add_argument("--primary-access-disabled-evidence", required=True)
    args = parser.parse_args()
    provenance = args.primary_access_disabled_evidence
    if not provenance or provenance.strip() != provenance:
        parser.error("A primary access isolation evidence reference is required")
    import boto3
    from botocore.config import Config
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

    session = boto3.Session(region_name=args.region)
    config = Config(ignore_configured_endpoint_urls=True)
    evidence = restore_receipt(session.client("sts", config=config), session.client("s3", config=config),
                               Ed25519PrivateKey.from_private_bytes(args.key.read_bytes()),
                               json.loads(args.inventory.read_bytes()), args.bucket, args.account, provenance)
    print(canonical(evidence).decode())


if __name__ == "__main__":
    main()
