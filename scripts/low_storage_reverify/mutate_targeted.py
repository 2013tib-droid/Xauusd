"""Mutasi terarah untuk kode yang berubah pada remediasi LS-IQA-01–05.

    python scripts/low_storage_reverify/mutate_targeted.py <checkout kandidat> <output json> [--jobs N]

Bukan kampanye penuh: hanya lima mutan Java asli (J1–J5, temuan LS-IQA-05) dan mutan baru pada
agregasi volume Java, reservasi publikasi, dan verifikasi bukti backup. Setiap mutan diuji dengan
(a) suite independen yang diadopsi kandidat dan dijalankan CI hosted, dan (b) suite re-verifikasi ini.
Kontrol tanpa mutasi harus lulus di kedua suite, atau hasilnya tidak bermakna.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
AR, JV = "scripts/low_storage/archive.py", "scripts/JForexHistoryExport.java"

MUTANTS = [
    # Lima mutan Java asli dari siklus IQA (anchor identik dengan scripts/low_storage_iqa/mutate.py).
    ("J1", JV, "if (Math.addExact(staged, stagingGrowth) > stagingBytes || cacheUsed > cacheBytes) {",
     "if (false) {", "Java budget check removed"),
    ("J2", JV, "if (csvBytes > bounded.hourBytes) throw", "if (false) throw", "Java hourly byte cap removed"),
    ("J3", JV, '            expected += "system_path=" + systemPath',
     '            expected += ""; if (false) expected += "system_path=" + systemPath', "approval not bound to budgets"),
    ("J4", JV, "if (windows == null || !Paths.get(windows).toRealPath().equals(Paths.get(systemPath).toRealPath())) {",
     "if (false) {", "SystemRoot binding removed"),
    ("J5", JV, "|| cache.startsWith(directory.getParent()) || directory.getParent().startsWith(cache)) {",
     ") {", "cache/staging overlap allowed"),
    # LS-IQA-02: agregasi per volume yang baru.
    ("V1", JV, "available.merge(device, free[i], Math::min);", "available.merge(device, free[i], Math::max);",
     "alias uses max free reading"),
    ("V2", JV, "required.merge(device, claims[i], Math::addExact);", "required.merge(device, claims[i], Math::max);",
     "claims on one volume not summed"),
    ("V3", JV, "new long[]{stagingGrowth, spareCache, 20_000_000_000L}", "new long[]{stagingGrowth, spareCache, 0L}",
     "system reserve dropped"),
    ("V4", JV, "if (device instanceof Number && ((Number) device).longValue() != 0) return device;",
     "if (device instanceof Number && ((Number) device).longValue() != 0) return path.toString();",
     "identity per path, not per volume"),
    ("V5", JV, '        throw new IOException("BOUNDED_STORAGE_REFUSED");\n    }\n\n    private static void admitVolumes',
     '        return path.toString();\n    }\n\n    private static void admitVolumes', "unknown identity accepted"),
    ("V6", JV, "Path real = paths[i].toRealPath();", "Path real = paths[i];", "no real-path resolution"),
    # LS-IQA-03: reservasi ID publikasi.
    ("R1", AR, '            if drive_sha(encoded_plan) != pin["sha256"]:', "            if False:",
     "reservation digest ignored"),
    ("R2", AR, '                != (key, self.drive.config.folder_id, manifest_entry)',
     '                != (plan.get("window"), plan.get("folder"), plan.get("scope"))', "plan scope not checked"),
    ("R3", AR, '        if len(set(ids.values())) != len(roles) or set(ids.values()) & {self.drive.config.folder_id, pin["id"]}:',
     "        if False:", "reserved IDs not distinct"),
    ("R4", AR, "        if catalog.exists() and not committed:", "        if False:",
     "published manifest loss ignored"),
    ("R5", AR, '        if found and found["id"] != file_id:', "        if False:", "search hit with other ID ignored"),
    ("R6", AR, "            self.retry(self.drive.verify_empty)\n", "", "provisioning emptiness guard removed"),
    ("R7", AR, "            if self.retry(lambda: self.drive.metadata(reservation_id)) is not None:", "            if False:",
     "existing reservation ID overwritten"),
    # LS-IQA-01: asymmetric, provider-bound restore evidence.
    ("B1", "scripts/low_storage/backup.py",
     "        Ed25519PublicKey.from_public_bytes(trust.public_key).verify(bytes.fromhex(signature), encoded)",
     "        pass", "signature not verified"),
    ("B2", "scripts/low_storage/backup.py", ' or receipt["primary_access_disabled"] is not True', "",
     "primary access isolation not required"),
    ("B3", "scripts/low_storage/backup.py", "!= (trust.destination_id, trust.account_id, trust.failure_domain)",
     '!= (receipt["destination_id"], receipt["account_id"], receipt["failure_domain"])',
     "receipt not bound to pinned trust"),
    ("B4", "scripts/low_storage/backup.py", " or not 0 < expires_at - restored_at <= RECEIPT_TTL", "",
     "maximum receipt lifetime ignored"),
    ("B5", "scripts/low_storage/backup.py", "provider == PROVIDER", "True",
     "same-provider copies allowed"),
    ("B6", "scripts/low_storage/backup.py", 'if canonical(receipt["restored"]) != canonical(expected):',
     "if False:", "restored digests not compared"),
    ("B7", "scripts/low_storage/backup.py", ' or receipt["source_account_id"] != primary', "",
     "source account not bound"),
    ("B9", "scripts/low_storage/backup.py", " or not restored_at <= time.time() < expires_at", "",
     "receipt expiry ignored"),
    ("B10", "scripts/low_storage/backup.py",
     "if not crypto_core_ed25519_is_valid_point(trust.public_key):", "if False:",
     "invalid verifier public point accepted"),
    ("R8", AR, "            self.retry(lambda: self.drive.verify_reservation_anchor(reservation_id))\n",
     "", "creation-time reservation anchor ignored"),
    ("B8", AR, '"backup_verified": provenance is not None', '"backup_verified": True', "backup claimed without evidence"),
]


def apply(root, path, old, new):
    target = root / path
    text = target.read_text()
    if text.count(old) != 1:
        raise SystemExit(f"mutant anchor not unique in {path}: {old[:60]!r}")
    target.write_text(text.replace(old, new))


def pytest(root, tests):
    env = {**os.environ, "LSIQA_CANDIDATE": str(root), "PYTHONDONTWRITEBYTECODE": "1"}
    start = time.time()
    done = subprocess.run([sys.executable, "-m", "pytest", "-x", "-q", "-rf", "-p", "no:cacheprovider",
                           "-k", "not sweep", *tests], cwd=root, env=env, capture_output=True, text=True, timeout=1800)
    lines = [line for line in done.stdout.splitlines() if line.strip()]
    failed = [line.split("::", 1)[-1][:140] for line in lines if line.startswith("FAILED")]
    return {"passed": done.returncode == 0, "killed": done.returncode == 1 and bool(failed),
            "summary": (lines[-1:] or [""])[0][:160], "first_failure": failed[0] if failed else None,
            "seconds": round(time.time() - start, 1)}


def run_one(candidate, mutant):
    ident, path, old, new, label = mutant
    with tempfile.TemporaryDirectory(prefix=f"rv-{ident}-") as work:
        root = Path(work) / "c"
        shutil.copytree(candidate, root, ignore=shutil.ignore_patterns(".git", "__pycache__"))
        if old:
            apply(root, path, old, new)
        adopted = pytest(root, [str(root / "scripts" / "low_storage_iqa")])
        reverify = pytest(root, [str(HERE)])
    return {"id": ident, "file": path, "mutation": label, "adopted_ci_suite": adopted, "reverify_suite": reverify}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("candidate", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--jobs", type=int, default=3)
    parser.add_argument("--only", nargs="*")
    args = parser.parse_args()
    candidate = args.candidate.resolve()
    for ident, path, old, _, _ in MUTANTS:
        assert (candidate / path).read_text().count(old) == 1, ident
    control = run_one(candidate, ("CONTROL", AR, "", "", "unmutated copy"))
    if not control["adopted_ci_suite"]["passed"] or not control["reverify_suite"]["passed"]:
        raise SystemExit(f"control run failed; mutation results would be meaningless: {control}")
    with ThreadPoolExecutor(args.jobs) as pool:
        selected = [m for m in MUTANTS if not args.only or m[0] in args.only]
        results = list(pool.map(lambda m: run_one(candidate, m), selected))
    for r in results:
        print(r["id"], "ADOPTED", "KILLED" if r["adopted_ci_suite"]["killed"] else "SURVIVED",
              "REVERIFY", "KILLED" if r["reverify_suite"]["killed"] else "SURVIVED", "-", r["mutation"])
    args.output.write_text(json.dumps({"candidate": str(candidate), "control": control, "mutants": results},
                                      indent=2) + "\n")


if __name__ == "__main__":
    main()
