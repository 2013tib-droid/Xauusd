"""Ringkas A/B DC-IQA-01: baca JUnit + log (UTF-16 dari redirect PowerShell) per run."""
import csv, pathlib, re, sys
d = pathlib.Path(sys.argv[1])
rows = {r["run"]: r for r in csv.DictReader(open(d / "ringkasan.csv", encoding="utf-8-sig"))}
out = []
for arm in ("312", "313"):
    n = fail = to = 0
    for i in range(1, 11):
        tag = f"py{arm}-r{i}"
        x = (d / f"{tag}.xml").read_text(encoding="utf-8")
        f = int(re.search(r'failures="(\d+)"', x).group(1)) + int(re.search(r'errors="(\d+)"', x).group(1))
        t = float(re.search(r'<testcase[^>]*time="([\d.]+)"', x).group(1))
        raw = (d / f"{tag}.log").read_bytes()
        log = raw.decode("utf-16") if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else raw.decode("utf-8", "replace")
        k = log.count("recovery_degraded=SDK_TIMEOUT")
        lost = log.count("RECOVERY_SESSION_LOST")
        r = rows.get(tag, {})
        out.append(f"{tag:9} {'GAGAL' if f else 'lulus':5} t={t:6.1f}s SDK_TIMEOUT={k} SESSION_LOST={lost} "
                   f"mulai={r.get('start','?')} RAM_bebas={r.get('free_gib','?')}GiB CPU={r.get('cpu','?')}%")
        n += 1; fail += bool(f); to += k
    out.append(f"== py{arm}: {fail}/{n} run gagal, {to} SDK_TIMEOUT")
print("\n".join(out))
