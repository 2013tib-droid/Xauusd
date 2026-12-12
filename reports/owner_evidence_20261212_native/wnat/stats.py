import re, sys, glob, statistics as st
pat = re.compile(r"sdk_latency operation=(\w+) recovery=(\w+) dispatch_ns=(\d+) execution_ns=(\d+) serialization_ns=(\d+) ipc_ns=(\d+) scheduling_ns=(\d+) total_ns=(\d+)")
for tag in sys.argv[1:]:
    rows = []
    for f in sorted(glob.glob(f"{tag}-run*.log")):
        for line in open(f, encoding="utf-16", errors="replace"):
            m = pat.search(line)
            if m and m[2] == "True":
                rows.append([int(x) / 1e6 for x in m.groups()[2:]])
    if not rows:
        print(tag, "no recovery latency lines"); continue
    names = ["dispatch", "execution", "serialization", "ipc", "scheduling", "total"]
    print(f"{tag}: n={len(rows)} recovery calls (ms)")
    for i, n in enumerate(names):
        col = sorted(r[i] for r in rows)
        q = lambda p: col[min(len(col) - 1, int(p * len(col)))]
        print(f"  {n:13s} min={col[0]:7.2f} p50={q(.5):7.2f} p95={q(.95):7.2f} p99={q(.99):7.2f} max={col[-1]:7.2f}")
    tot = [r[5] for r in rows]
    print(f"  total>150ms: {sum(t > 150 for t in tot)}  total>140ms: {sum(t > 140 for t in tot)}  overhead(total-execution) max={max(r[5]-r[1] for r in rows):.2f} p99={sorted(r[5]-r[1] for r in rows)[int(.99*len(rows))]:.2f}")
