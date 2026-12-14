"""External freshness authority for an observed SQLite stream."""

from hashlib import sha256
from typing import Protocol

from .models import encode
from .storage import ReconciliationError

GENESIS = "uninitialized"


class TrustedWatermark(Protocol):
    """A separately provisioned stream with durable, linearizable compare-and-set.

    GENESIS is an explicit provisioning state. A missing record is an error.
    Successful updates must survive every failure that can roll back the journal.
    """

    def read(self) -> str: ...

    def compare_and_set(self, expected: str, value: str) -> bool: ...


def durable_state(connection):
    writer = connection.execute("SELECT mode, epoch FROM v2_writer").fetchone()
    saved = connection.execute("SELECT event_id, config_hash, status, market FROM checkpoint").fetchone()
    tail = connection.execute(
        "SELECT id, event_key, fingerprint, payload FROM market_events ORDER BY id DESC LIMIT 1"
    ).fetchone()
    if saved is None or saved[0] != (tail[0] if tail else 0):
        raise ReconciliationError("v2 journal and checkpoint disagree")
    if writer is None:
        if tail is not None:
            raise ReconciliationError("nonempty v2 journal has no writer identity")
        return GENESIS
    receipt = connection.execute("SELECT event_id, checkpoint, session, receipts FROM v2_release").fetchone()
    return sha256(encode([tuple(writer), tuple(saved), tuple(tail) if tail else None,
                          tuple(receipt) if receipt else None]).encode()).hexdigest()


def verify_watermark(connection, store):
    expected = durable_state(connection)
    try:
        if store is not None and store.read() == expected:
            return expected
    except Exception as exc:
        raise ReconciliationError("v2 trusted watermark unreadable") from exc
    raise ReconciliationError("v2 trusted watermark missing or inconsistent")


def advance_watermark(connection, store, expected):
    value = durable_state(connection)
    try:
        if store.compare_and_set(expected, value):
            return
    except Exception as exc:
        raise ReconciliationError("v2 trusted watermark update failed") from exc
    raise ReconciliationError("v2 trusted watermark changed concurrently")
