"""Gabungan R5.2: encoding payload ringkas (temuan A) bersama re-attestation berkala (temuan B).

Kedua perbaikan dikerjakan terpisah. Tes ini mengunci interaksinya: journal pilot yang berisi
BATCH terkompresi dan beberapa CLOCK_ATTESTED renewal harus di-replay ke state turunan yang
identik, dan renewal tidak boleh ikut dikompresi.
"""

from contextlib import closing
import json
import sqlite3

from test_phase_05c_r3_iqa_delta import SimFeed, SimStop
from test_phase_05c_r5_2_clock import Reference, drifting, epoch
from test_phase_05c_r5_2_storage import page
from xauusd.realtime.market_data import tick_capture
from xauusd.realtime.market_data.storage_limits import MIB, StorageLimits
from xauusd.realtime.market_data.tick_journal import replay_ticks

DERIVED = ("ticks", "candles", "quality", "corrections", "coverage_intervals", "state")


class TickingFeed(SimFeed):
    """Feed simulasi jam R5.2 yang benar-benar membawa tick, supaya kodek ringkas terpakai."""

    def pages(self, low, high, *, timer_ns, read_clock, recovery_timeout=None):
        read_clock.sample()
        self.reads.append((low, high))
        received, _ = read_clock.sample()
        return (page(low, high, received),)


def run(path, sim, reference, polls, *, reattest_s):
    return tick_capture._collect(TickingFeed(sim), path, SimStop(sim, polls), timer_ns=sim.timer,
                                 reference_provider=reference, reattest_ns=int(reattest_s * 1_000_000_000),
                                 storage_limits=StorageLimits(0, 512 * MIB))


def snapshot(path):
    with closing(sqlite3.connect(path)) as db:
        return {table: db.execute(f"SELECT * FROM {table} ORDER BY 1, 2").fetchall()
                for table in DERIVED}


def test_compressed_pilot_journal_with_renewals_replays_identically(tmp_path):
    source = tmp_path / "pilot.db"
    sim = drifting(12, 40)
    reference = Reference(sim)
    run(source, sim, reference, 12, reattest_s=4)

    with closing(sqlite3.connect(source)) as db:
        rows = [(kind, json.loads(payload)) for kind, payload in
                db.execute("SELECT kind, payload FROM inputs ORDER BY id")]
        trust = db.execute("SELECT status FROM clock_trust").fetchone()[0]
    assert trust == "TRUSTED" and epoch(source) == 1
    batches = [p for kind, p in rows if kind == "BATCH"]
    renewals = [p for kind, p in rows if kind == "CLOCK_ATTESTED" and p.get("renewal")]
    assert batches and len(renewals) >= 2
    # Ada BATCH yang benar-benar memakai kodek baru; renewal tetap JSON polos yang terbaca.
    assert any(isinstance(p, dict) and p.get("pages_codec") == "zlib-b64-json/1" for p in batches)
    assert all("pages_codec" not in p and p["quorum"] == 2 for p in renewals)

    output = tmp_path / "replay.db"
    replay_ticks(source, output)
    assert snapshot(output) == snapshot(source)
    assert snapshot(output)["ticks"]
