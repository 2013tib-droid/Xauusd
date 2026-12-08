"""Engineering cases on the immutable independent warm journal fixture."""

import json
import sqlite3

from fastapi.testclient import TestClient

from test_iqa_realtime_v2 import BUY, US, fx, heartbeat, journal_copy, warm_db
from xauusd.realtime.api_v2 import create_v2_app
from xauusd.realtime.storage import Journal


def test_rolled_back_pending_projection_cannot_override_committed_validation(journal_copy):
    with Journal(journal_copy, fx.make_v2()) as journal:
        journal.append(heartbeat(BUY, 0))
        published = journal.processor.clock
        signal_id = journal.processor.entries["M5", "S01"].signal_id
        pending = journal.connection.execute("SELECT market FROM checkpoint").fetchone()[0]
        journal.append(fx.entry_quote(BUY, published, 1))
        assert journal.processor.entries["M5", "S01"].plan is not None

    with sqlite3.connect(journal_copy) as connection:
        checkpoint = json.loads(connection.execute("SELECT market FROM checkpoint").fetchone()[0])
        checkpoint["entries"][signal_id] = json.loads(pending)["entries"][signal_id]
        connection.execute("UPDATE checkpoint SET market = ?", (json.dumps(checkpoint),))

    with TestClient(create_v2_app(journal_copy, clock=lambda: published + 2 * US)) as client:
        assert client.get(fx.LATEST).status_code == 503
