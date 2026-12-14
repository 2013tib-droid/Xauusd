"""Synthetic Drive tests never sleep for real between OA-NAT-03 settle reads.

The settle rule counts reads, not wall time, so a recording pause keeps it exact. Production
(`drive_diagnostic` CLI and `Archive` without an injected `wait`) keeps `time.sleep`;
`test_oa_nat_03_settle.py` checks that default.
"""
import time

import pytest

from scripts.low_storage import drive_diagnostic

PRODUCTION_SETTLE_WAIT = drive_diagnostic.SETTLE_WAIT


@pytest.fixture(autouse=True)
def settle_pauses(monkeypatch):
    pauses = []
    monkeypatch.setattr(drive_diagnostic, "SETTLE_WAIT", pauses.append)
    return pauses


assert PRODUCTION_SETTLE_WAIT is time.sleep
