# Phase 05C-R2 batch replay durability

Replay holds one SQLite read snapshot of the source, including committed WAL
content, and reconstructs its logged inputs in order. The output database is
created inside a private random sibling directory on the destination filesystem.
Replay checks reconstructed input count, last input ID, capture state and SQLite
integrity. It records completion, truncates the WAL, switches to DELETE
journal mode, closes SQLite and synchronizes the staged database file before
publishing it. Published artifacts are standalone SQLite files.

Default publication atomically creates a hard link at the final filename.
Concurrent attempts for the same new output have one winner and the other
fails with a collision. `--replace` requires a completed replay in DELETE
mode with no live sidecars. SQLite exclusive locking and a destination identity
check guard replacement before atomic rename. Use read-only consumers and keep
the destination directory private. On platforms that prohibit replacing an
open file, replacement can fail with the prior output intact.

A failed build, validation, file flush or destination lock before publication
leaves the previous final filename intact. A hard kill can leave an orphan
staging directory. Supported batch paths reject this reserved namespace.
Remove orphans after their producing processes have exited. Restart uses a
fresh staging directory and the source snapshot available to that attempt.

The final directory is synchronized on POSIX after publication. A directory
sync error can occur after the name has changed. At that point the new artifact
is complete, but persistence of the directory entry after power loss is
uncertain. Hard links, atomic rename and directory sync depend on the local
filesystem. Power loss, hardware/controller write caches, network filesystems
and actual Windows replacement behavior were outside the exercised Linux
environment. The tests cover hard process death, file flush failure injection,
SQLite locking, and concurrent first publication.

Compare logical tables for deterministic replay. SQLite binary layout and
physical page reuse are outside that invariant. Replaying legacy inputs
derives current ambiguity and coverage metadata. The original source journal
and its published candles remain intact.
