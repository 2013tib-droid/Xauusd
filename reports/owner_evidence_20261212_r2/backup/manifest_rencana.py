"""Planning manifest for the B7 actual backup — LOCAL, READ-ONLY, NO UPLOAD.

This is NOT a dry-run of the archive system (scripts/low_storage has no dry-run for owner datasets; its
Archive class only publishes admitted collector partitions). It lists what WOULD be in scope, with SHA-256,
so the owner and an independent reviewer can approve an exact byte set before any transfer.

Arsip ronde 2. Eksekusi diblokir selama cakupan memuat G1-SEALED.
"""
import hashlib, json, os, re, sys
from datetime import datetime, timezone
from pathlib import Path

HOME = Path(os.environ["USERPROFILE"])
REPO_DATA = HOME / "Documents" / "COWORK OS" / "XAUUSD" / "data"
GROUPS = [
    # (id, root, glob, class, note)
    ("G1-DEV", REPO_DATA, "XAUUSD_*_2020_2022.csv", "WAJIB", "export MT5 development 2020–2022"),
    ("G1-SEALED", REPO_DATA, "XAUUSD_M15.csv", "WAJIB-TERSEGEL",
     "berisi holdout 2025-01-01..2026-12-01; dicadangkan utuh sebagai blob, tidak dipecah/dibaca; restore hanya ke lokasi terpisah"),
    ("G2-CEKDATA", REPO_DATA, "cek_data*.txt", "WAJIB", "laporan cekdata (bukti provenance)"),
    ("G3-EVIDENCE", HOME / "xauusd_evidence", "**/*", "WAJIB", "bukti lokal owner yang tidak di-commit"),
]
# Exclusion rules are checked on every candidate; a hit aborts (fail-closed) instead of silently skipping.
EXCLUDE = re.compile(r"(?i)(\.dpapi$|client\.oauth\.json$|client_secret|token\.json$|\.env$|installation\.(guard|locked)$"
                     r"|\\MetaQuotes\\|accounts\.dat$|servers\.dat$|common\.ini$|\\\.venv\\|\\\.git\\|pytest-of-|\.lock$)")
SECRET = re.compile(rb"GOCSPX-[\w-]{12,}|ya29\.[\w.-]{12,}|1//[\w-]{16,}|(?i:refresh_token|client_secret|code_verifier)")


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main(out):
    if any(group[0] == "G1-SEALED" for group in GROUPS):
        raise SystemExit("D-01: G1-SEALED dilarang dalam manifest transfer")
    entries, totals = [], {}
    for gid, root, pattern, klass, note in GROUPS:
        for p in sorted(root.glob(pattern)):
            if not p.is_file():
                continue
            if EXCLUDE.search(str(p)):
                raise SystemExit(f"ABORT: excluded path inside scope group {gid}")
            if p.stat().st_size < 5_000_000 and SECRET.search(p.read_bytes()):
                raise SystemExit(f"ABORT: secret pattern inside scope group {gid}")
            size = p.stat().st_size
            entries.append({"group": gid, "class": klass, "path": str(p.relative_to(root)).replace("\\", "/"),
                            "root": "<" + ("REPO_DATA" if root == REPO_DATA else "USERPROFILE/xauusd_evidence") + ">",
                            "bytes": size, "sha256": sha256(p),
                            "mtime_local": datetime.fromtimestamp(p.stat().st_mtime).isoformat(timespec="seconds")})
            t = totals.setdefault(gid, {"class": klass, "note": note, "files": 0, "bytes": 0})
            t["files"] += 1; t["bytes"] += size
    doc = {"kind": "B7_PLANNING_MANIFEST", "upload": False, "approved": False,
           "created_local_clock": datetime.now(timezone.utc).isoformat(timespec="seconds"),
           "hash": "sha256", "groups": totals, "total_files": len(entries),
           "total_bytes": sum(e["bytes"] for e in entries), "entries": entries}
    body = json.dumps(doc, indent=1, ensure_ascii=False, sort_keys=False)
    Path(out).write_text(body + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({k: doc[k] for k in ("groups", "total_files", "total_bytes")}, indent=1))


if __name__ == "__main__":
    main(sys.argv[1])
