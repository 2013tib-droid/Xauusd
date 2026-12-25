"""Penilai bukti L8 (V3) dan recovery fail-closed (V4, B8/B13) — read-only, stdlib saja.

Membaca folder bukti ``l8_<stamp>`` hasil ``uji_l8_native.ps1`` (dan, bila diberikan, folder
pembungkus ``l8run_<stamp>`` hasil ``l8_tanpa_agen.ps1``) lalu menilai ulang dari bahan mentah,
tanpa mempercayai ``ringkasan.txt``:

* integritas: setiap berkas di ``SHA256SUMS.txt`` cocok, dan tidak ada berkas bukti yang tidak tercatat;
* kelengkapan: 1a lifecycle, 1b spawn 3x, 1c DC-IQA-01 tepat ``--ulang`` run (gate 30, tidak bisa
  dikurangi lewat argumen), L1/L2 5x bila langkah 2 dijalankan;
* hasil per run dari JUnit XML (bukan exit code yang dilaporkan);
* V4: setiap run DC-IQA-01 yang gagal wajib memuat ``SDK_TIMEOUT`` dan
  ``collector_stopped reason=RECOVERY_SESSION_LOST`` di log, dan 0 worker yatim;
* konsistensi: angka yang dihitung ulang dibandingkan dengan baris ``ringkasan.txt``;
* pemantauan: marker galat_pemantau membuat bukti tidak dapat dinilai meski semua run lulus;
* pembungkus (opsional): tidak ada kontaminasi proses terlarang selama run (L8-WRAP-01).

Keluaran tertinggi adalah ``KANDIDAT_LULUS_MENUNGGU_IQA``. Skrip ini tidak pernah menyatakan L8, B8
atau B13 PASS: penutupan hanya lewat review independen atas bukti + keputusan owner. Ambang tidak
bisa dilonggarkan: 1c harus 0 gagal dari 30.

    python tools/owner/nilai_bukti_l8.py <folder l8_*> [--pembungkus <folder l8run_*>] [--json out.json]

Mode ``--vps`` mewajibkan V1b asli. ``V1b-MB`` (pelonggaran owner khusus B22d) tetap ditolak kecuali
ketujuh opsi ``--mb-*`` diberikan. Opsi itu hanya untuk dipakai sesudah keputusan tertulis owner atas
hasil B22d, dan baris snapshot diterima hanya sebagai salinan yang terikat hash ke hasil formalnya.
"""

import argparse
import hashlib
import json
import re
import sys
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

GATE_ULANG = 30
MONITOR_ERROR = re.compile(r"\bgalat_pemantau\b")
L8_LOG = re.compile(r"^\d+ xauusd\.")
# Syarat owner untuk L8 di bawah V1b-MB (#206, komentar 7993346494).
MB_BOOT_MIN_S = 600.0
MB_OFFSET_MAX_S = 0.1
MB_LABEL = "V1b-MB, bukan PASS V1b"
MB_MANUAL = (
    "disposisi IQA dan keputusan owner benar isinya, dan keputusan owner dibuat sesudah hasil ada",
    "SHA validator dan config snapshot memang yang dipakai (snapshot tidak mencatatnya)",
    "pernyataan owner tanpa resync manual",
)
KOMENTAR = re.compile(r"https://github\.com/2013tib-droid/Xauusd/(?:pull|issues)/\d+#issuecomment-\d+")
UTC = re.compile(r"(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)(\.\d{1,7})?(?:Z|\+00:00)")


def read_text(path):
    """Log ``*> $log`` PowerShell 5.1 = UTF-16 LE ber-BOM (L8-ANL-01); lainnya UTF-8."""
    data = Path(path).read_bytes()
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return data.decode("utf-16", errors="replace")
    return data.decode("utf-8-sig", errors="replace")


def check_sums(folder, manifest="SHA256SUMS.txt"):
    sums = folder / manifest
    if not sums.is_file():
        return [f"{manifest} tidak ada"]
    problems, listed = [], set()
    for line in read_text(sums).splitlines():
        if not line.strip():
            continue
        match = re.fullmatch(r"([0-9a-fA-F]{64})\s+\*?(.+)", line.strip())
        if not match:
            problems.append(f"baris SHA256SUMS tidak sah: {line!r}")
            continue
        digest, name = match.group(1).lower(), match.group(2)
        listed.add(name)
        target = folder / name
        if not target.is_file():
            problems.append(f"berkas tercatat tidak ada: {name}")
        elif hashlib.sha256(target.read_bytes()).hexdigest() != digest:
            problems.append(f"hash berbeda: {name}")
    for path in folder.iterdir():
        if path.is_file() and path.name != manifest and path.name not in listed:
            problems.append(f"berkas tidak tercatat di SHA256SUMS: {path.name}")
    return problems


def junit(path):
    """(tests, failures+errors) dari JUnit pytest; None bila XML tidak ada/rusak."""
    try:
        root = ET.parse(path).getroot()
    except (ET.ParseError, OSError):
        return None
    suites = [root] if root.tag == "testsuite" else list(root.iter("testsuite"))
    tests = sum(int(s.get("tests", 0)) for s in suites)
    bad = sum(int(s.get("failures", 0)) + int(s.get("errors", 0)) for s in suites)
    return tests, bad


def run_record(folder, tag):
    xml, log = folder / f"{tag}.xml", folder / f"{tag}.log"
    record = {"tag": tag, "ada": xml.is_file() and log.is_file()}
    if not record["ada"]:
        return record
    result = junit(xml)
    text = read_text(log)
    live = [line for line in text.splitlines() if L8_LOG.match(line)]
    record.update({
        "junit": None if result is None else {"tests": result[0], "gagal": result[1]},
        "lulus": result is not None and result[0] > 0 and result[1] == 0,
        "sdk_timeout": sum("SDK_TIMEOUT" in line for line in text.splitlines()),
        # Semantik sama dengan ringkasan (Select-String atas seluruh log, termasuk "Captured log").
        "session_lost": sum("collector_stopped reason=RECOVERY_SESSION_LOST" in line for line in text.splitlines()),
        "sdk_deadline": sum(" sdk_deadline " in line for line in live),
    })
    return record


def parse_summary(folder):
    path = folder / "ringkasan.txt"
    runs, orphans, lines = {}, {}, []
    if not path.is_file():
        return None
    for line in read_text(path).splitlines():
        lines.append(line)
        match = re.match(r"^(\S+) \d\d:\d\d:\d\d exit=(-?\d+) .*session_lost=(\d+) orphans=(\d+)", line)
        if match:
            runs[match.group(1)] = {"exit": int(match.group(2)), "session_lost": int(match.group(3))}
            orphans[match.group(1)] = int(match.group(4))
    return {"runs": runs, "orphans": orphans, "lines": lines}


def assess_wrapper(folder, l8_folder):
    """L8-WRAP-01: run hanya sah bila tidak terkontaminasi, merujuk review/izin, dan menunjuk folder ini."""
    meta = folder / "pembungkus.txt"
    if not meta.is_file():
        return {"masalah": ["pembungkus.txt tidak ada"]}
    text = read_text(meta)
    problems = [f"integritas pembungkus: {p}" for p in check_sums(folder)]
    if MONITOR_ERROR.search(text):
        problems.append("pembungkus.txt memuat galat_pemantau, pemantauan proses tidak lengkap")
    for match in re.finditer(r"proses_terlarang_(\w+)=\[([^\]]*)\]", text):
        if match.group(2).strip():
            problems.append(f"proses terlarang tahap {match.group(1)}: {match.group(2)}")
    if "TERKONTAMINASI" in text or re.search(r"exit_pembungkus=4\b", text):
        problems.append("pembungkus melaporkan run TERKONTAMINASI (exit 4)")
    if "uji_kering=True" in text:
        problems.append("uji kering, bukan run L8")
    refs = re.search(r"review_ref=\[([^\]]*)\] edr_l8_01_ref=\[([^\]]*)\]", text)
    if not refs or not refs.group(1).strip() or not refs.group(2).strip():
        problems.append("review_ref atau edr_l8_01_ref kosong (run tanpa rujukan review/izin)")
    linked = re.search(r"folder_bukti_paket=\[([^\]]*)\]", text)
    if not linked or l8_folder.name not in [x.strip() for x in linked.group(1).split(",")]:
        problems.append(f"pembungkus tidak menunjuk folder {l8_folder.name}")
    return {"masalah": problems}


def assess(folder, ulang=GATE_ULANG, wrapper=None):
    folder = Path(folder)
    if ulang < GATE_ULANG:
        raise ValueError(f"gate 1c adalah {GATE_ULANG} run; nilai lebih kecil tidak dapat dinilai")
    problems = [f"integritas: {p}" for p in check_sums(folder)]
    summary = parse_summary(folder)
    if summary is None:
        problems.append("ringkasan.txt tidak ada")
        summary = {"runs": {}, "orphans": {}, "lines": []}

    if any(MONITOR_ERROR.search(line) for line in summary["lines"]):
        problems.append("ringkasan.txt memuat galat_pemantau, pemantauan proses tidak lengkap")

    tags = {"1a": ["idle-lifecycle"], "1b": [f"idle-spawn-{i}" for i in range(1, 4)],
            "1c": [f"idle-dciqa-{i}" for i in range(1, ulang + 1)]}
    load = sorted({p.stem for p in folder.glob("L[12]-dciqa-*.xml")})
    if load:
        tags["L"] = [f"{arm}-dciqa-{i}" for arm in ("L1", "L2") for i in range(1, 6)]
    records = {group: [run_record(folder, tag) for tag in group_tags] for group, group_tags in tags.items()}

    for group, recs in records.items():
        for rec in recs:
            if not rec["ada"]:
                problems.append(f"{group}: run {rec['tag']} tidak lengkap (xml/log hilang)")
                continue
            orphans = summary["orphans"].get(rec["tag"])
            rec["orphans"] = orphans
            if orphans is None:
                problems.append(f"{group}: {rec['tag']} tidak ada di ringkasan (worker yatim tidak dapat dinilai)")
            elif orphans:
                problems.append(f"YATIM: {rec['tag']} meninggalkan {orphans} worker yatim")
            reported = summary["runs"].get(rec["tag"])
            if reported is not None and (reported["exit"] == 0) != rec["lulus"]:
                problems.append(f"konsistensi: {rec['tag']} exit ringkasan {reported['exit']} vs JUnit lulus={rec['lulus']}")
            if reported is not None and reported["session_lost"] != rec["session_lost"]:
                problems.append(f"konsistensi: {rec['tag']} session_lost ringkasan {reported['session_lost']} vs log {rec['session_lost']}")
            if group in ("1c", "L") and not rec["lulus"]:
                # V4: kegagalan hanya sah bila fail-closed.
                if rec["sdk_timeout"] == 0 or rec["session_lost"] == 0:
                    problems.append(f"V4: {rec['tag']} gagal tanpa SDK_TIMEOUT + RECOVERY_SESSION_LOST (bukan fail-closed)")

    def ok(group):
        return all(r["ada"] and r["lulus"] and r.get("orphans") == 0 for r in records.get(group, []))

    fails_1c = sum(1 for r in records["1c"] if not (r["ada"] and r["lulus"] and r.get("orphans") == 0))
    v3 = {"1a": ok("1a"), "1b": ok("1b"), "1c_gagal": fails_1c, "1c_n": ulang}
    v4_violations = [p for p in problems if p.startswith("V4:")]
    wrapper_result = assess_wrapper(Path(wrapper), folder) if wrapper else None
    if wrapper_result:
        problems += [f"pembungkus: {p}" for p in wrapper_result["masalah"]]

    blocking = [p for p in problems if not p.startswith(("V4:", "YATIM:"))]
    if blocking:
        verdict = "TIDAK_DAPAT_DINILAI"
    elif v3["1a"] and v3["1b"] and fails_1c == 0 and not problems:
        verdict = "KANDIDAT_LULUS_MENUNGGU_IQA"
    else:
        verdict = "GAGAL"
    return {"folder": str(folder), "verdict": verdict, "v3": v3,
            "v4": {"pelanggaran": v4_violations, "run_gagal_fail_closed": sum(
                1 for g in ("1c", "L") for r in records.get(g, [])
                if r.get("ada") and not r["lulus"] and r["sdk_timeout"] and r["session_lost"])},
            "masalah": problems, "runs": records}


def render(result):
    v3 = result["v3"]
    out = [f"Folder: {result['folder']}",
           f"V3 1a lifecycle: {'OK' if v3['1a'] else 'GAGAL'}",
           f"V3 1b spawn 3x: {'OK' if v3['1b'] else 'GAGAL'}",
           f"V3 1c DC-IQA-01: {v3['1c_gagal']}/{v3['1c_n']} gagal (gate 0/{GATE_ULANG})",
           f"V4 kegagalan fail-closed: {result['v4']['run_gagal_fail_closed']}; pelanggaran: {len(result['v4']['pelanggaran'])}"]
    mb = result.get("vps", {}).get("v1b_mb")
    if mb:
        out.append(f"V1: {mb['label']}. {mb['detik_sejak_boot']:.0f} s sesudah boot, offset {mb['offset_s']:+.6f} s")
        out.append(f"  pra-registrasi {mb['pra_registrasi_sha256']}; IQA {mb['disposisi_iqa']}; owner {mb['keputusan_owner']}")
        out += [f"  - wajib diperiksa manual: {item}" for item in mb["wajib_manual"]]
    out += [f"  - {p}" for p in result["masalah"]]
    out.append(f"VERDICT: {result['verdict']}")
    out.append("Bukan penerimaan. L8/B8/B13 PASS hanya lewat review independen + keputusan owner.")
    return "\n".join(out)


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def parse_utc(text):
    match = UTC.fullmatch(text)
    if not match:
        raise ValueError(f"waktu UTC tidak sah: {text!r}")
    return datetime.fromisoformat(match.group(1) + (match.group(2) or ".0")[:7].ljust(7, "0") + "+00:00")


def psd1_time(path):
    """Isi blok ``Time`` config deployment sebagai dict. Bentuk lain ditolak, bukan ditebak."""
    blocks = re.findall(r"(?m)^[ \t]*Time[ \t]*=[ \t]*@\{[ \t]*\n((?:(?![ \t]*\}).*\n)*)[ \t]*\}[ \t]*$",
                        read_text(path).replace("\r\n", "\n"))
    if len(blocks) != 1:
        raise ValueError(f"blok Time di {path.name} tidak tunggal")
    values = {}
    for line in blocks[0].splitlines():
        if not line.strip() or line.strip().startswith("#"):
            continue
        match = re.fullmatch(r"\s*(\w+)\s*=\s*('[^']*'|\$true|\$false|-?[0-9.]+)\s*(?:#.*)?", line)
        if not match or match.group(1) in values:
            raise ValueError(f"baris Time di {path.name} tidak terbaca: {line.strip()!r}")
        values[match.group(1)] = match.group(2)
    if "NtpServers" not in values or "TargetOffsetS" not in values:
        raise ValueError(f"blok Time di {path.name} tidak lengkap")
    return values


def one(rows, what):
    if len(rows) != 1:
        raise ValueError(f"{what}: harus tepat satu, ada {len(rows)}")
    return rows[0]


def mb_rows(folder):
    return [line.rstrip() for line in read_text(folder / "ringkasan.txt").splitlines()
            if line.split()[:1] == ["V1b-MB"]]


def check_mb(folder, wrapper, sha, mb):
    """V1b-MB di snapshot hanya sah sebagai salinan hasil formal B22d (IQA #210, butir 4)."""
    for name in ("disposisi", "keputusan"):
        if not KOMENTAR.fullmatch(mb[name]):
            raise ValueError(f"rujukan {name} bukan tautan komentar repo ini")
    if mb["disposisi"] == mb["keputusan"]:
        raise ValueError("disposisi IQA dan keputusan owner memakai tautan yang sama")

    # Hasil formal: arsip Tutup (log, pra-registrasi, config) dan paket penilaian Nilai.
    archive, package = mb["arsip"], mb["paket"]
    problems = check_sums(archive, "SHA256SUMS")
    if problems:
        raise ValueError(f"arsip B22d: {problems[0]}")
    pra_path, config = archive / "pra-registrasi.psd1", archive / "vps.config.b22d.psd1"
    if sha256(pra_path) != mb["pra_sha256"]:
        raise ValueError("hash pra-registrasi bukan yang disetujui")
    pra = dict(re.findall(r"(?m)^\s*(\w+)\s*=\s*'([^']*)'", read_text(pra_path)))
    if pra.get("Metode") != "M-B":
        raise ValueError("metode pra-registrasi bukan M-B")
    if pra.get("AlatSha") != mb["validator_sha"]:
        raise ValueError("SHA validator snapshot berbeda dari alat B22d")
    if pra.get("ConfigSha256") != sha256(config):
        raise ValueError("config B22d di arsip bukan yang dipraregistrasi")

    log = [line.split(" ", 1)[1] for line in read_text(archive / "seri-b22d.log").splitlines() if " " in line]
    start = one([x for x in log if x.startswith("Pasang PRA_REGISTRASI ")], "log PRA_REGISTRASI")
    if f" sha256={mb['pra_sha256']} " not in start.lower() or " metode=M-B " not in start:
        raise ValueError("log Pasang memakai pra-registrasi lain")
    if any("HASIL_TIDAK_SAH" in x for x in log):
        raise ValueError("hasil formal B22d berstatus HASIL_TIDAK_SAH")
    result = re.fullmatch(r"Nilai HASIL (V1b-MB\s+AUTO-PASS .+) \(bukan penerimaan, menunggu disposisi IQA\)",
                          one([x for x in log if x.startswith("Nilai HASIL ")], "log HASIL"))
    if not result:
        raise ValueError("hasil formal B22d bukan V1b-MB AUTO-PASS")
    done = re.fullmatch(r"Nilai NILAI_SELESAI metode=M-B exit_validator=-?\d+ paket=(\S+) manifes=([0-9a-f]{64})",
                        one([x for x in log if x.startswith("Nilai NILAI_SELESAI ")], "log NILAI_SELESAI"))
    package_manifest = package.with_name(package.name + ".SHA256SUMS")
    if not done or done.group(1) != package.name or done.group(2) != sha256(package_manifest):
        raise ValueError("paket formal bukan yang dicatat Nilai")
    listed = read_text(package_manifest).splitlines()
    for name in ("ringkasan.txt", "clock-series.csv"):
        if listed.count(f"{sha256(package / name)}  {name}") != 1:
            raise ValueError(f"paket formal berubah: {name}")

    # Salinan: baris (memuat T0 dan isi jendela), CSV dan config Time harus identik.
    row = one(mb_rows(folder), "baris V1b-MB snapshot")
    if not row == one(mb_rows(package), "baris V1b-MB formal") == result.group(1):
        raise ValueError("baris V1b-MB snapshot berbeda dari hasil formal")
    csv_hash = sha256(folder / "clock-series.csv")
    if csv_hash != sha256(package / "clock-series.csv"):
        raise ValueError("clock-series.csv snapshot berbeda dari CSV formal")
    time = psd1_time(mb["config"])
    if time != psd1_time(config):
        raise ValueError("nilai Time config snapshot berbeda dari B22d")
    if re.findall(r"(?m)^\s*Sha\s*=\s*'([^']*)'", read_text(mb["config"])) != [sha]:
        raise ValueError("Candidate.Sha config snapshot berbeda")

    # Syarat jam owner sebelum L8, dari catatan pembungkus.
    meta = read_text(wrapper / "pembungkus.txt").splitlines()
    clock = re.fullmatch(r"\S+ \| jam_sebelum_pengukuran event12_utc=(\S+) sumber=(\S+) offset_s=([+-]\d+\.\d+) percobaan=\d+",
                         one([x for x in meta if " | jam_sebelum_pengukuran " in x], "catatan jam_sebelum_pengukuran"))
    if not clock:
        raise ValueError("data boot atau offset sebelum L8 tidak terukur")
    boot, offset = parse_utc(clock.group(1)), float(clock.group(3))
    begin = parse_utc(one([x for x in meta if " | mulai_pengukuran " in x], "catatan mulai_pengukuran").split(" | ")[0])
    taken = re.fullmatch(r"vps-acceptance-(\d{8}T\d{6})Z", folder.name)
    if not taken:
        raise ValueError("nama folder snapshot tidak memuat waktu UTC")
    taken = datetime.strptime(taken.group(1), "%Y%m%dT%H%M%S").replace(tzinfo=timezone.utc)
    since_boot = (begin - boot).total_seconds()
    if not boot < taken < begin:
        raise ValueError("reboot sesudah snapshot, atau snapshot tidak mendahului L8")
    if since_boot <= MB_BOOT_MIN_S:
        raise ValueError(f"L8 mulai {since_boot:.0f} s sesudah boot, syarat > {MB_BOOT_MIN_S:.0f} s")
    if abs(offset) >= MB_OFFSET_MAX_S:
        raise ValueError(f"offset sebelum L8 {offset:+.6f} s, syarat < {MB_OFFSET_MAX_S} s")
    if clock.group(2) not in [peer.split(",")[0] for peer in time["NtpServers"].strip("'").split()]:
        raise ValueError(f"sumber jam {clock.group(2)} bukan peer config")
    return {"label": MB_LABEL, "baris": row, "csv_sha256": csv_hash, "pra_registrasi_sha256": mb["pra_sha256"],
            "validator_sha": mb["validator_sha"], "disposisi_iqa": mb["disposisi"],
            "keputusan_owner": mb["keputusan"], "detik_sejak_boot": since_boot, "offset_s": offset,
            "wajib_manual": list(MB_MANUAL)}


def check_vps(folder, wrapper, sha, mb=None):
    """Cocokkan snapshot AUTO dengan SHA run. Review native tetap manual."""
    manifest = folder.with_name(folder.name + ".SHA256SUMS")
    lines = read_text(manifest).splitlines()
    for name in ("ringkasan.txt", "deploy-plan.txt", "clock-series.csv", "preflight.txt"):
        path = folder / name
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if not path.stat().st_size or lines.count(f"{digest}  {name}") != 1:
            raise ValueError(f"snapshot VPS tidak sah: {name}")
    summary = read_text(folder / "ringkasan.txt").splitlines()
    # Kedua metode tidak boleh ada bersamaan: V1b asli dan V1b-MB adalah klaim yang berbeda.
    forbidden = "V1b" if mb else "V1b-MB"
    if any(line.split()[:1] == [forbidden] for line in summary):
        raise ValueError(f"snapshot memuat baris {forbidden}")
    for item in ("V0a", "V0b", "V1a", "V1b-MB" if mb else "V1b", "V2"):
        rows = [line.split() for line in summary if line.split()[:1] == [item]]
        if len(rows) != 1 or rows[0][1:2] != ["AUTO-PASS"]:
            raise ValueError(f"{item} belum AUTO-PASS")
        if item == "V0b" and rows[0][-1] != sha:
            raise ValueError("SHA V0b berbeda")
    meta = read_text(wrapper / "pembungkus.txt")
    if re.findall(r"\bhead=(\S+) sha_diminta=(\S+) bersih=(\S+)", meta) != [(sha, sha, "True")]:
        raise ValueError("HEAD/SHA/kebersihan pembungkus tidak cocok")
    return check_mb(folder, wrapper, sha, mb) if mb else None


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("folder", type=Path)
    parser.add_argument("--pembungkus", type=Path)
    parser.add_argument("--ulang", type=int, default=GATE_ULANG)
    parser.add_argument("--json", type=Path)
    parser.add_argument("--vps", type=Path, help="folder vps-acceptance-*")
    parser.add_argument("--sha", help="SHA kandidat VPS yang disetujui")
    group = parser.add_argument_group("V1b-MB", "semua wajib bersama --vps; hanya sesudah keputusan owner atas hasil B22d")
    group.add_argument("--mb-arsip", type=Path, help="folder arsip-final-* dari Tutup B22d")
    group.add_argument("--mb-paket", type=Path, help="folder vps-acceptance-* formal dari Nilai B22d")
    group.add_argument("--mb-config", type=Path, help="config yang dipakai untuk snapshot L8")
    group.add_argument("--mb-validator-sha", help="SHA40 checkout validator snapshot L8")
    group.add_argument("--mb-pra-sha256", help="SHA-256 pra-registrasi yang disetujui")
    group.add_argument("--mb-disposisi", help="tautan disposisi IQA atas hasil B22d")
    group.add_argument("--mb-keputusan", help="tautan keputusan owner sesudah hasil B22d")
    args = parser.parse_args(argv)
    mb = {key[3:]: value for key, value in vars(args).items() if key.startswith("mb_") and value is not None}
    if mb and (len(mb) != 7 or not args.vps):
        parser.error("V1b-MB memerlukan --vps dan ketujuh opsi --mb-*")
    checked = None
    if args.vps or args.sha is not None:
        if not (args.vps and args.pembungkus and re.fullmatch("[0-9a-f]{40}", args.sha or "")):
            parser.error("mode VPS memerlukan --vps, --pembungkus dan --sha lengkap")
        try:
            checked = check_vps(args.vps, args.pembungkus, args.sha, mb)
        except (ValueError, OSError) as error:
            parser.error(str(error))
    if not args.folder.is_dir():
        parser.error(f"folder tidak ada: {args.folder}")
    try:
        result = assess(args.folder, args.ulang, args.pembungkus)
    except ValueError as error:
        parser.error(str(error))
    if args.vps:
        result["vps"] = {"snapshot": str(args.vps), "sha": args.sha}
        if checked:
            result["vps"]["v1b_mb"] = checked
    print(render(result))
    if args.json:
        args.json.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    return {"KANDIDAT_LULUS_MENUNGGU_IQA": 0, "GAGAL": 1}.get(result["verdict"], 2)


if __name__ == "__main__":
    sys.exit(main())
