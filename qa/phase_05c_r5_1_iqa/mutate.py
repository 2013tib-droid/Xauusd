"""Apply one named mutation to a disposable copy of tick_journal.py or tick_capture.py.

Used only by run_mutations.sh against a `git archive` copy; never on the working tree.
"""
import sys, re
path, name = sys.argv[1], sys.argv[2]
s = open(path).read()
M = {
 "no_pre_begin_check": ("        with self.db:\n            check_capture_deadline(deadline_ns, timer_ns)\n", "        with self.db:\n"),
 "no_lock_held_check": ("                raise\n            check_capture_deadline(deadline_ns, timer_ns)\n", "                raise\n"),
 "no_pre_commit_check": ("                self.db.execute(\"INSERT INTO capture_publication_pending VALUES (?)\", (input_id,))\n                check_capture_deadline(deadline_ns, timer_ns)\n", "                self.db.execute(\"INSERT INTO capture_publication_pending VALUES (?)\", (input_id,))\n"),
 "no_post_commit_check": ("                if timer_ns() >= deadline_ns:\n                    raise CaptureDeadlineExpired(committed=True)\n", ""),
 "marker_after_commit": ("                self.db.execute(\"INSERT INTO capture_publication_pending VALUES (?)\", (input_id,))\n                check_capture_deadline(deadline_ns, timer_ns)\n                self.db.commit()\n", "                check_capture_deadline(deadline_ns, timer_ns)\n                self.db.commit()\n                self.db.execute(\"INSERT INTO capture_publication_pending VALUES (?)\", (input_id,))\n                self.db.commit()\n"),
 "unguarded_views": ("                WHERE NOT EXISTS (SELECT 1 FROM capture_publication_pending)\n            \"\"\")", "            \"\"\")"),
 "no_replay_check": ("            if _publication_pending(db):\n                raise ValueError(\"CAPTURE_PUBLICATION_UNCONFIRMED\")\n", ""),
 "no_input_trigger": ("            WHEN new.kind != 'FAULT' AND EXISTS", "            WHEN 0 AND EXISTS"),
 "deadline_strict_gt": ("    if deadline_ns is not None and timer_ns() >= deadline_ns:", "    if deadline_ns is not None and timer_ns() > deadline_ns:"),
}
C = {
 "capture_no_deadline": ("journal.ingest(pages, available, checkpoint, deadline_ns=capture_deadline(),\n                                           timer_ns=timer_ns)", "journal.ingest(pages, available, checkpoint)"),
 "capture_grace_anchor": ("        anchor = capture_started_ns if last_capture_ns is None else last_capture_ns\n", "        anchor = capture_started_ns\n"),
 "capture_no_ack_overrun": ("                    if operational and capture_stale(committed_ns):\n                        return safe_stop(\"CAPTURE_ACK_OVERRUN\", available)\n", ""),
}
M.update(C)
old, new = M[name]
assert s.count(old) == 1, (name, s.count(old))
open(path, "w").write(s.replace(old, new))
