"""Manifest provenance dan hash yang bisa direproduksi."""
import hashlib
import json

# Field provenance yang wajib terisi sebelum dataset boleh disebut qualified.
PROVENANCE_WAJIB = (
    "provider", "entitas_akun", "simbol", "sisi_harga", "resolusi", "zona_sumber",
    "bukti_zona", "versi_tzdata", "metode_ekspor", "versi_alat", "waktu_ekspor_utc",
    "sha256", "lisensi_ref", "hak_simpan", "reviewer",
)
SISI_HARGA = {"BID", "ASK", "MID", "BID_ASK"}
_KOSONG = {None, "", "unknown", "UNKNOWN", "null", "?", "tbd", "TBD"}


def kanonik(obj):
    """JSON kanonik: kunci urut, tanpa spasi, UTF-8. Dipakai untuk semua digest."""
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                      allow_nan=False).encode("utf-8")


def digest(obj):
    return hashlib.sha256(kanonik(obj)).hexdigest()


def sha256_berkas(path, blok=1 << 20):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(blok):
            h.update(chunk)
    return h.hexdigest()


def tolak_kunci_ganda(pairs):
    kunci = [k for k, _ in pairs]
    if len(kunci) != len(set(kunci)):
        raise ValueError("kunci JSON ganda — metadata ambigu")
    return dict(pairs)


def baca_json_ketat(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f, object_pairs_hook=tolak_kunci_ganda)


def periksa_provenance(m):
    """Kembalikan (status, kekurangan). Status QUALIFIABLE hanya bila tak ada kekurangan."""
    kurang = [k for k in PROVENANCE_WAJIB if k != "hak_simpan" and
              (not isinstance(m.get(k), str) or m[k].strip().lower() in _KOSONG)]
    if "lisensi_ref" not in kurang and m["lisensi_ref"].strip().lower() in {
            "false", "no", "tidak", "denied", "none", "n/a", "0", "pending"}:
        kurang.append("lisensi_ref")
    # Kontrak fixture sintetis B19 terpisah dari hak penyimpanan data asli.
    sintetis = (m.get("provider") == "SINTETIS" and m.get("metode_ekspor") == "fixture"
                and m.get("hak_simpan") == m.get("lisensi_ref") == "sintetis")
    if not sintetis and m.get("hak_simpan") is not True:
        kurang.append("hak_simpan")
    if "sisi_harga" not in kurang and m["sisi_harga"] not in SISI_HARGA:
        kurang.append("sisi_harga:tidak_dikenal")
    sha = m.get("sha256")
    if "sha256" not in kurang and (len(str(sha)) != 64 or any(c not in "0123456789abcdef" for c in str(sha))):
        kurang.append("sha256:format")
    if "reviewer" not in kurang and m.get("reviewer") == m.get("penulis"):
        kurang.append("reviewer:tidak_independen")
    return ("QUALIFIABLE" if not kurang else "NOT_QUALIFIED"), kurang
