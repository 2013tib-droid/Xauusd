"""Synthetic desktop commitment fixtures for Python tests."""

from scripts.mt5_history_export import sha256


def desktop_scope(root):
    store = root.with_name(root.name + ".jforex-commitment")
    store.mkdir(exist_ok=True)
    (store / "scope").write_bytes((str(root) + "\n").encode() + (root / "request.txt").read_bytes())
    return store


def desktop_commit(raw):
    store = raw.parent.with_name(raw.parent.name + ".jforex-commitment")
    intent = store / (raw.stem + ".prepared")
    intent.write_bytes(raw.with_suffix(".sealed").read_bytes())
    chain = sorted(store.glob("*.committed"))
    head = sha256(chain[-1] if chain else store / "scope")
    record = f"{len(chain) + 1} {raw.stem} {head} {sha256(intent)}\n"
    (store / (raw.stem + ".committed")).write_bytes(record.encode())
