"""Matriks eksekusi riset historis (configs/research_execution_matrix.json).

Matriks menyatukan dua pemeriksa gate yang sudah ada tanpa menyalin logikanya:

* ``K:<id>`` — item checklist kesiapan historis (``xauusd.kualifikasi.kesiapan``); lulus
  hanya bila statusnya VERIFIED dan dokumen checklist sah.
* ``P:<id>`` — prasyarat Phase 04 P1–P7 (``xauusd.phase04.pipeline.readiness``); lulus
  hanya bila PASS.
* ``A:<sel>`` — artefak sel sebelumnya: ``<artefak>/<sel>/manifest.json`` berstatus
  SELESAI dan terikat ke SHA-256 matriks yang sama.
* ``H:MANDAT`` — berkas mandat holdout sekali jalan dari owner.
* ``C:HOLDOUT`` — gerbang kode holdout 03C; selalu terkunci di kode saat ini.

Validasi matriks juga mengunci anti-overfitting yang sudah dibekukan di tempat lain:
konfigurasi protokol dipin per SHA-256, keluarga kandidat harus sama dengan
``selection.family_size``, arm akun/stress/tangga modal harus sama dengan konstanta
preregistrasi, dan target win rate tidak boleh menjadi kriteria seleksi.

Modul ini tidak memuat data pasar dan tidak menjalankan backtest.
"""

from datetime import date
import hashlib
import json
from pathlib import Path
import re

from xauusd.kualifikasi import kesiapan
from xauusd.kualifikasi.manifest import tolak_kunci_ganda
from xauusd.research.config import EXPERIMENTS, TIMEFRAMES
from xauusd.research.phase03c.protocol import HOLDOUT_START, Blocked, load_config, qualification_gate

ROOT = Path(__file__).resolve().parents[2]
BAWAAN = ROOT / "configs" / "research_execution_matrix.json"
SKEMA = "xauusd-research-matrix/v1"
TAHAP = ("R0", "R1", "R2", "R3", "R4")
SELESAI = "SELESAI"
MANDAT_SCOPE = "HOLDOUT_ONE_SHOT"
_HEX64 = re.compile(r"[0-9a-f]{64}")
_P_IDS = frozenset(f"P{i}" for i in range(1, 8))
_K_IDS = kesiapan.GATE_V1 | {"L5"}


class MatriksTidakSah(ValueError):
    pass


def sha256_berkas(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def muat(path=BAWAAN):
    path = Path(path)
    raw = path.read_bytes()
    doc = json.loads(raw.decode("utf-8"), object_pairs_hook=tolak_kunci_ganda, parse_constant=_tolak_konstanta)
    if not isinstance(doc, dict):
        raise MatriksTidakSah("matriks harus objek JSON")
    return doc, hashlib.sha256(raw).hexdigest()


def _tolak_konstanta(nama):
    raise MatriksTidakSah(f"konstanta JSON {nama} tidak sah")


def _tanggal(v):
    try:
        return date.fromisoformat(v)
    except (TypeError, ValueError):
        return None


def _gate_sah(g):
    if not isinstance(g, str) or ":" not in g:
        return False
    jenis, ident = g.split(":", 1)
    return ((jenis == "K" and ident in _K_IDS) or (jenis == "P" and ident in _P_IDS)
            or (jenis == "A" and bool(ident)) or g in ("H:MANDAT", "C:HOLDOUT"))


def validasi(doc, *, root=ROOT):
    """Daftar masalah; kosong berarti matriks sah dan konsisten dengan protokol beku."""
    # Impor di sini agar modul tetap bisa dimuat tanpa numpy untuk `validasi` dokumen rusak.
    from xauusd.smallcap import BASE_RATES, BLOCK, INITIAL_EQUITY, PATHS, POLICIES, SEED
    from xauusd.smallcap.kelayakan import CAPITAL_LADDER
    from xauusd.smallcap.spec import stress_set

    salah = []
    if doc.get("skema") != SKEMA:
        return ["skema tidak dikenal"]

    for key in ("periode", "keluarga", "seleksi", "target", "akun"):
        if not isinstance(doc.get(key), dict):
            return [f"{key} harus objek"]
    pin = doc.get("pin")
    if not isinstance(pin, dict) or set(pin) != {"configs/phase_03c.v2.json", "configs/phase_03b.v1.json"}:
        salah.append("pin wajib tepat phase_03c.v2 dan phase_03b.v1")
    else:
        for rel, sha in pin.items():
            p = Path(root) / rel
            if not p.is_file():
                salah.append(f"pin {rel}: berkas tidak ada")
            elif sha256_berkas(p) != sha:
                salah.append(f"pin {rel}: SHA-256 berubah (ambang/parameter protokol tidak boleh diubah diam-diam)")

    try:
        proto = load_config(Path(root) / "configs/phase_03c.v2.json")
    except (OSError, ValueError, KeyError) as exc:
        return salah + [f"protokol tidak terbaca: {exc}"]

    jendela = doc.get("jendela")
    if not isinstance(jendela, dict) or any(jendela.get(k) != proto.get(k)
                                            for k in ("development", "validation", "holdout")):
        return salah + ["jendela berbeda dari protokol phase_03c.v2"]
    elif _tanggal(jendela["holdout"][0]) != HOLDOUT_START.date():
        salah.append("awal holdout berbeda dari HOLDOUT_START")
    periode = doc.get("periode") or {}
    if (not isinstance(jendela, dict) or periode.get("mulai") != (jendela.get("development") or [None])[0]
            or periode.get("akhir_eksklusif") != (jendela.get("holdout") or [None, None])[1]):
        salah.append("periode harus tepat development[0] .. holdout[1]")

    kel = doc.get("keluarga") or {}
    if kel.get("strategi") != list(EXPERIMENTS) or kel.get("timeframe") != list(TIMEFRAMES):
        salah.append("keluarga kandidat berbeda dari EXPERIMENTS × TIMEFRAMES")
    elif len(EXPERIMENTS) * len(TIMEFRAMES) != proto["selection"]["family_size"]:
        salah.append("ukuran keluarga berbeda dari selection.family_size (koreksi DSR/PBO tidak sah)")

    if (doc.get("seleksi") or {}).get("skor") != "CLOSED_TRADE_EXPECTANCY_USD":
        salah.append("skor seleksi harus CLOSED_TRADE_EXPECTANCY_USD (bukan win rate)")
    tgt = doc.get("target") or {}
    if tgt.get("win_rate_min") != 0.6 or tgt.get("bukan_kriteria_seleksi") is not True:
        salah.append("target win rate harus 0,6 dan bukan_kriteria_seleksi=true")

    akun = doc.get("akun") or {}
    harap = {"modal_awal_usd": INITIAL_EQUITY, "tangga_modal_usd": list(CAPITAL_LADDER),
             "risiko": list(BASE_RATES), "kebijakan": list(POLICIES),
             "stress": [s.name for s in stress_set()], "seed": SEED, "blok": BLOCK, "jalur": PATHS}
    for k, v in harap.items():
        if akun.get(k) != v:
            salah.append(f"akun.{k} berbeda dari preregistrasi ({v!r})")

    sel = doc.get("sel")
    if not isinstance(sel, list) or not sel:
        return salah + ["sel kosong"]
    # Alternate matrix paths may change descriptions, never prerequisites or pins.
    frozen, frozen_sha = muat()
    if frozen_sha != "90a3d7809e4a968953a21ff3478c6f8e19baa71c6f78804dfff7aa82d95381a5":
        salah.append("SHA-256 matriks bawaan berubah, perlu review ulang")
    if pin != frozen["pin"]:
        salah.append("pin berbeda dari matriks bawaan")
    fields = ("id", "tahap", "tf", "jendela", "modal_awal_usd", "gate")
    def schedule(cells):
        return [[s.get(k) for k in fields] for s in cells if isinstance(s, dict)]
    if schedule(sel) != schedule(frozen["sel"]):
        salah.append("urutan, jendela atau gate sel berbeda dari matriks beku")
    ids = [s.get("id") if isinstance(s, dict) else None for s in sel]
    if any(not isinstance(i, str) for i in ids):
        return salah + ["id sel tidak sah"]
    if len(set(ids)) != len(ids):
        salah.append("id sel ganda atau tidak sah")
    urutan = {}
    for i, s in enumerate(sel):
        if not isinstance(s, dict):
            salah.append(f"sel[{i}] bukan objek")
            continue
        sid = s.get("id")
        if s.get("tahap") not in TAHAP:
            salah.append(f"{sid}: tahap tidak sah")
        if s.get("tf") not in (None, *TIMEFRAMES):
            salah.append(f"{sid}: tf harus 5, 15 atau null")
        if s.get("jendela") not in ("development", "validation", "holdout"):
            salah.append(f"{sid}: jendela tidak sah")
        gate = s.get("gate")
        if not isinstance(gate, list) or not gate or not all(_gate_sah(g) for g in gate):
            salah.append(f"{sid}: gate kosong atau tidak dikenal")
            continue
        for g in gate:
            if g.startswith("A:") and g[2:] not in urutan:
                salah.append(f"{sid}: {g} harus merujuk sel yang didefinisikan lebih dulu")
        if s.get("tahap") != "R0" and "P:P6" not in gate and "C:HOLDOUT" not in gate:
            salah.append(f"{sid}: sel yang menjalankan backtest wajib bergantung pada gerbang kode P6")
        if s.get("jendela") == "holdout":
            if not {"H:MANDAT", "C:HOLDOUT", "A:R2"} <= set(gate):
                salah.append(f"{sid}: sel holdout wajib H:MANDAT, C:HOLDOUT dan seleksi beku A:R2")
        elif "H:MANDAT" in gate or "C:HOLDOUT" in gate:
            salah.append(f"{sid}: gate holdout hanya untuk jendela holdout")
        if s.get("tahap") == "R3" and s.get("modal_awal_usd") not in CAPITAL_LADDER:
            salah.append(f"{sid}: modal_awal_usd di luar tangga modal")
        urutan[sid] = i
    r3 = list(s.get("modal_awal_usd") for s in sel if isinstance(s, dict) and s.get("tahap") == "R3")
    if r3 != list(CAPITAL_LADDER):
        salah.append("sel R3 harus mencakup seluruh tangga modal tepat sekali (tidak ada yang disembunyikan)")
    if sum(1 for s in sel if isinstance(s, dict) and s.get("jendela") == "holdout") != 1:
        salah.append("tepat satu sel holdout")
    return salah


# --------------------------------------------------------------------------- gate

def _artefak(dir_, sel_id, matriks_sha):
    if dir_ is None:
        return False, "direktori artefak tidak diberikan"
    p = Path(dir_) / sel_id / "manifest.json"
    if not p.is_file():
        return False, f"{p} tidak ada"
    try:
        m = json.loads(p.read_text(encoding="utf-8"), object_pairs_hook=tolak_kunci_ganda, parse_constant=_tolak_konstanta)
    except (OSError, ValueError) as exc:
        return False, f"manifest {sel_id} tidak terbaca: {exc}"
    if not isinstance(m, dict) or m.get("sel") != sel_id or m.get("status") != SELESAI:
        return False, f"manifest {sel_id} bukan status {SELESAI}"
    if m.get("label") == "SYNTHETIC":
        return False, f"manifest {sel_id} berlabel SYNTHETIC — bukan artefak riset historis"
    if m.get("matriks_sha256") != matriks_sha:
        return False, f"manifest {sel_id} terikat ke matriks lain"
    return True, "SELESAI"


def cek_mandat(path, *, seleksi_sha=None):
    if path is None or not Path(path).is_file():
        return False, "mandat holdout owner tidak ada"
    try:
        m = json.loads(Path(path).read_text(encoding="utf-8"), object_pairs_hook=tolak_kunci_ganda, parse_constant=_tolak_konstanta)
    except (OSError, ValueError) as exc:
        return False, f"mandat tidak terbaca: {exc}"
    masalah = []
    if not isinstance(m, dict):
        return False, "mandat harus objek JSON"
    if m.get("scope") != MANDAT_SCOPE:
        masalah.append(f"scope harus {MANDAT_SCOPE}")
    for k in ("authorized_by", "decision_ref"):
        if not isinstance(m.get(k), str) or not m[k].strip():
            masalah.append(f"{k} kosong")
    if _tanggal(m.get("authorized_at")) is None:
        masalah.append("authorized_at bukan tanggal ISO")
    if m.get("sekali_pakai") is not True:
        masalah.append("sekali_pakai harus true")
    sha = m.get("seleksi_sha256")
    if not isinstance(sha, str) or not _HEX64.fullmatch(sha):
        masalah.append("seleksi_sha256 wajib hash seleksi beku R2")
    elif seleksi_sha is not None and sha != seleksi_sha:
        masalah.append("seleksi_sha256 berbeda dari seleksi R2")
    return (not masalah), ("mandat tercatat" if not masalah else "; ".join(masalah))


def cek_kode_holdout():
    try:
        qualification_gate("historical", holdout=True)
    except Blocked as exc:
        return False, f"gerbang kode holdout terkunci ({exc})"
    return True, "terbuka"


def kumpulkan_gate(*, matriks_sha, checklist=kesiapan.BAWAAN, artefak=None, mandat_holdout=None,
                   phase04=None):
    """Bangun fungsi status gate -> (lulus, alasan). `phase04` = kwargs untuk readiness()."""
    from xauusd.phase04.pipeline import readiness

    try:
        doc = kesiapan.muat(checklist)
        salah_k = kesiapan.validasi(doc)
    except (OSError, ValueError) as exc:
        doc, salah_k = None, [f"checklist tidak terbaca: {exc}"]
    k_status = {} if salah_k else {it["id"]: it["status"] for it in doc["item"]}
    p_rows = {r["id"]: r for r in readiness(**(phase04 or {}))["checks"]}
    seleksi_sha = None
    if artefak is not None:
        p = Path(artefak) / "R2" / "manifest.json"
        if _artefak(artefak, "R2", matriks_sha)[0]:
            try:
                seleksi_sha = json.loads(p.read_text(encoding="utf-8"),
                                         object_pairs_hook=tolak_kunci_ganda).get("seleksi_sha256")
            except (OSError, ValueError):
                seleksi_sha = None

    def status(g):
        jenis, ident = g.split(":", 1)
        if jenis == "K":
            if salah_k:
                return False, "checklist kesiapan tidak sah: " + "; ".join(salah_k)
            st = k_status.get(ident)
            return st == "VERIFIED", f"checklist {ident} = {st}"
        if jenis == "P":
            r = p_rows[ident]
            return r["status"] == "PASS", f"{r['prasyarat']}: {r['status']} — {r['keterangan']}"
        if jenis == "A":
            return _artefak(artefak, ident, matriks_sha)
        if g == "H:MANDAT":
            if not isinstance(seleksi_sha, str) or not _HEX64.fullmatch(seleksi_sha):
                return False, "seleksi R2 beku belum tersedia"
            return cek_mandat(mandat_holdout, seleksi_sha=seleksi_sha)
        if g == "C:HOLDOUT":
            return cek_kode_holdout()
        return False, "gate tidak dikenal"

    return status


def evaluasi(doc, status_gate):
    """Status per sel. READY hanya bila setiap gate lulus; selain itu BLOCKED."""
    hasil = []
    for s in doc["sel"]:
        rinci = []
        for g in s["gate"]:
            ok, why = status_gate(g)
            rinci.append({"gate": g, "lulus": bool(ok), "keterangan": why})
        kurang = [r["gate"] for r in rinci if not r["lulus"]]
        hasil.append({"id": s["id"], "tahap": s["tahap"], "tf": s.get("tf"), "jendela": s["jendela"],
                      "tujuan": s["tujuan"], "status": "BLOCKED" if kurang else "READY",
                      "kurang": kurang, "rinci": rinci, "perintah": s.get("perintah")})
    return hasil


def akar_per_sel(hasil):
    """Sel -> gate akar (bukan A:) yang belum lulus, termasuk yang diwarisi lewat A:<sel>."""
    per = {h["id"]: h for h in hasil}
    memo = {}

    def akar(sid):
        if sid not in memo:
            memo[sid] = set()  # rujukan A: selalu ke sel sebelumnya (divalidasi), jadi tidak siklik
            h = per[sid]
            got = {g for g in h["kurang"] if not g.startswith("A:")}
            for g in h["kurang"]:
                if g.startswith("A:") and g[2:] in per:
                    got |= akar(g[2:])
            memo[sid] = got
        return memo[sid]

    return {h["id"]: sorted(akar(h["id"])) for h in hasil}


def ringkasan_penghalang(hasil):
    """Gate akar -> sel yang tertahan olehnya (langsung atau lewat sel hulu), urut dampak."""
    peta = {}
    for sid, gs in akar_per_sel(hasil).items():
        for g in gs:
            peta.setdefault(g, []).append(sid)
    return dict(sorted(peta.items(), key=lambda kv: (-len(kv[1]), kv[0])))


def ke_markdown(hasil, matriks_sha):
    siap = sum(h["status"] == "READY" for h in hasil)
    L = [f"# Matriks eksekusi riset historis — {siap}/{len(hasil)} sel READY", "",
         f"Matriks `configs/research_execution_matrix.json` SHA-256 `{matriks_sha}`.", "",
         "| Sel | Tahap | TF | Jendela | Status | Gate belum lulus |", "|---|---|---|---|---|---|"]
    for h in hasil:
        tf = f"M{h['tf']}" if h["tf"] else "keluarga"
        L.append(f"| {h['id']} | {h['tahap']} | {tf} | {h['jendela']} | {h['status']} | "
                 f"{', '.join(h['kurang']) or '—'} |")
    L += ["", "## Gate akar menurut dampak (transitif lewat artefak hulu)", "", "| Gate | Jumlah sel | Sel |", "|---|---|---|"]
    for g, sel in ringkasan_penghalang(hasil).items():
        L.append(f"| {g} | {len(sel)} | {', '.join(sel)} |")
    return "\n".join(L) + "\n"
