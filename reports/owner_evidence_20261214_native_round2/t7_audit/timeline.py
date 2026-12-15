"""Timeline versi Drive per peran dari trace a1-a4 (bukti v1.74). Hanya membaca JSONL."""
import json, sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

root = Path(sys.argv[1])
rows = []
for name in ("a1", "a2", "a3", "a4"):
    lines = [json.loads(l) for l in (root / f"{name}.jsonl").open(encoding="utf-8")]
    start = next(l for l in lines if l["kind"] == "start")
    t0 = datetime.strptime(start["utc"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    for l in lines:
        l["trace"], l["abs"] = name, t0 + timedelta(milliseconds=l["t_ms"])
        rows.append(l)

writes = {"POST", "PUT", "PATCH", "DELETE"}
print("## Penulisan (method tulis) per trace")
for r in rows:
    if r.get("method") in writes:
        print(f"{r['trace']} t={r['t_ms']:>6} {r['abs']:%H:%M:%S.%f}"[:-3], r["kind"], r.get("role"), r["method"], r["status"])

print("\n## Pembacaan metadata objek (peran selain folder/other)")
by_role = {}
for r in rows:
    if r["kind"] == "metadata" and r.get("role") not in (None, "folder", "other") and r["status"] == 200:
        by_role.setdefault(r["role"], []).append(r)
for role, rs in by_role.items():
    print(f"\n### {role}: {len(rs)} baca")
    prev = None
    for r in rs:
        key = (r["version"], r["size"], r["sha256_prefix"], r["trashed"])
        if key != prev:
            print(f"  {r['trace']} t={r['t_ms']:>6} {r['abs']:%H:%M:%S.%f}"[:-3],
                  f"version={r['version']} size={r['size']} sha={r['sha256_prefix']} trashed={r['trashed']}")
        prev = key
    print("  nilai unik: version", sorted({r['version'] for r in rs}), "| size", sorted({str(r['size']) for r in rs}),
          "| sha", sorted({str(r['sha256_prefix']) for r in rs}), "| trashed", sorted({str(r['trashed']) for r in rs}))
    print("  baca terakhir:", rs[-1]["trace"], f"{rs[-1]['abs']:%H:%M:%S}", "version", rs[-1]["version"])

print("\n## Folder: nilai version unik", sorted({str(r['version']) for r in rows if r['kind']=='metadata' and r.get('role')=='folder'}))
print("## Status non-2xx:", sorted({(r['kind'], r.get('role'), r['status']) for r in rows if r.get('status') and not 200 <= r['status'] < 300}))
print("## Field yang direkam pada metadata:", sorted({k for r in rows if r['kind']=='metadata' for k in r}))
