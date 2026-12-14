# Penyelesaian perbaikan B16 — simulator akun USD 100 (RQ-01)

**Tanggal:** 9 Desember 2026. **Dari:** sesi engineering (Claude, sesi `016CYgmy4MbFo53AbcGsra8i`). **Untuk:**
sesi peninjau B16, untuk review ulang sesuai [brief perbaikan](XAUUSD_B16_FIX_BRIEF.md).

Laporan ini **bukan** QA independen. Penulis kode dan penulis laporan ini adalah sesi yang sama. Probe peninjau
(`scripts/b16_review/`) dan probe QA lintas-agen (`scripts/smallcap_qa/`) **tidak diubah**. Laporan ini juga tidak
memuat angka probabilitas profit atau risk of ruin.

## Objek

| Item | Nilai |
|---|---|
| Commit perbaikan kode | `02d3dc6` (cabang `claude/zen-einstein-plidya`, [PR #42](https://github.com/2013tib-droid/Xauusd/pull/42)) |
| Tree `xauusd/smallcap/` | `97785c7cd287d8eaf2210cfbcf8b52ab9b85f67e` |
| Basis | `main` `d274123` (sesudah PR #38) |
| sha256 (12 awal) | `simulate.py` `78a56a398a8c`, `run.py` `70b3b8afee67`, `spec.py` `9f7bb3110b4a`, `units.py` `80e8a987b590`, `synthetic.py` `1ac5a2f5d8a8`; `bootstrap.py` `9454ac471c78` dan `qualification.py` `d0342c91172c` tidak berubah |
| Lingkungan uji lokal | Linux cloud, **Python 3.12.3**, pin CI (`requirements-data.txt` + `jsonschema==4.26.0` + `requirements-realtime.txt` + `httpx==0.28.1`: NumPy 2.5.5, pandas 3.1.2), Node 22, `npm ci` + build `web/quantlab` |

## Yang diperbaiki

### MED-A — reset akun per fold, label `continuity`

- **Penanda fold: kolom baru `fold`.** Pilihan ini, bukan `segment = fold`, karena satu fold walk-forward bisa
  memuat beberapa segmen OOS kontinu. `segment` harus bersarang di dalam fold, dan `validate_stream` menolak segmen
  yang menyeberang fold serta fold yang menurun. CSV tanpa kolom `fold` atau `skip_reason` ditolak dengan pesan
  "kolom unit hilang". Default diam-diam tidak dipakai.
- **Mode skor per fold** ada di `arms[*].fold_scoring` dan menjadi angka penilaian. Tiap fold adalah satu sampel
  evaluasi dengan akun baru: ekuitas, HWM, ruin/stop-out, dan streak dimulai dari `initial_equity`. Floor 30
  berlaku per fold. Bootstrap per fold hanya mengambil trade yang dieksekusi di fold itu, sehingga satu jalur tidak
  pernah membawa ekuitas dari fold lain. Stress kronologis juga per fold.
- **Agregasi lintas fold tidak dihitung.** Preregistrasi tidak menyebut cara menggabungkan probabilitas antar-fold.
  Sesuai brief ("berhenti dan tanyakan ke owner"), yang diberikan hanya `fold_summary` dengan jumlah deskriptif,
  dan `cross_fold_probability = "TIDAK DIHITUNG — …"`. Keputusan D-B16-1 menunggu owner.
- **Mode kontinuitas** tetap tersedia di kunci tingkat atas (`chronological`, `chronological_stress`, `bootstrap`),
  dengan `simulation: "continuity"`. `report["continuity"]` dan bagian Markdown "Simulasi kontinuitas
  (`continuity`)" menyatakan mode ini tidak dipakai untuk seleksi, DSR/PBO, atau holdout. Kunci tingkat atas
  dipertahankan supaya probe peninjau tetap berjalan tanpa diubah.
- **Embargo** (brief butir 5). Aliran hanya memuat unit jendela uji, jadi di celah embargo tidak ada trade.
  Ekuitas kontinuitas dibawa melewati celah tanpa transaksi. Embargo ditegakkan di hulu saat fold dibangun.
- Dengan satu fold, hasil skor per fold identik dengan kontinuitas. Ini dikunci tes
  `test_meda_single_fold_equals_continuity`.

### MED-B — skip hulu

- `skip_reason` ∈ {`BLACKOUT`, `EXPOSURE_CAP`, `MISSING_EVIDENCE`}. Unit skip masuk penyebut `skip_rates`, tidak
  pernah dieksekusi, dan tidak mengubah ekuitas, HWM, atau streak. Unit seperti ini dilaporkan di
  `upstream_skips`, sedangkan kunci `skips` tetap `MIN_LOT`/`MARGIN`/`RUINED`, supaya oracle peninjau yang
  membandingkan `skips` persis tetap sah. `simulate()` menolak unit skip; pemisahannya ada di `run.chronological`.
- **Urutan evaluasi — sumber ditemukan di kode, bukan di dokumen.** Lihat `xauusd/research/phase03c/execution.py`
  (quote entry hilang, posisi masih terbuka, pasar tutup) dan `RiskGate.plan` di `xauusd/research/risk.py` (ATR,
  quote invalid, spread, batas posisi, berita, ekuitas, bracket, lot minimum). Protokol mengeluarkan satu alasan
  per peluang, dan simulator mencatat alasan itu apa adanya. Pemetaan ke tiga kategori preregistrasi ditulis
  sebagai **tafsiran yang perlu konfirmasi owner** (D-B16-2). Alasan 03C yang belum dipetakan ditolak validasi.
- **Urutan di akun:** skip hulu → `RUINED` → `MIN_LOT` → `MARGIN`. Ini juga butuh konfirmasi owner (D-B16-3).
- **`censored=True`: dipilih (b), tetap dieksekusi dan ditandai.** Opsi (a), skip `MISSING_EVIDENCE`, bisa lebih
  optimistis karena trade yang mungkin rugi besar hilang dari akun. Preregistrasi meminta censored fill
  "reported", bukan dibuang. Perilaku ini sama dengan sebelumnya, jadi tidak lebih optimistis.
- Validasi menolak unit skip yang membawa harga eksekusi (`exit_*`, `adverse_*`, `favorable_*` harus kosong/NaN),
  `exit_reason` selain `SKIPPED`, `closed ≠ opened`, `nights`/`censored`, harga sinyal yang terisi sebagian, alasan
  yang tidak dikenal, dan `SKIPPED` tanpa `skip_reason`. Unit skip boleh jatuh di dalam posisi terbuka
  (`EXPOSURE_CAP`), tetapi tetap harus urut menurut `opened`.

### MED-4 — teks keputusan

`bootstrap_trim` dan `docs/SMALL_CAPITAL_SIMULATOR.md` kini berbunyi "Diputuskan owner 9 Desember 2026: v1.1
dipertahankan". Kode probabilitas tidak berubah.

### LOW

| Temuan | Perbaikan | Probe peninjau |
|---|---|---|
| LOW-A | `qualification_problems()` memakai `qualified is not True`. `BrokerSpec.load` menolak `qualified` yang bukan boolean. | `test_NEW_spec_qualified_must_be_boolean_true[*]` lolos |
| LOW-B | `check_initial_equity`: angka berhingga > 0 (bool ditolak) di `evaluate` dan `simulate`. CLI keluar dengan error sebelum menulis apa pun. | `test_NEW_initial_equity_*`, `test_NEW_cli_initial_equity_nan_rejected` lolos |
| LOW-C | Sel tabel "Stress kronologis" diberi `/ cens`, dan ekuitas akhir kronologis diberi `(cens)`. | `test_NEW_censored_chronological_stress_is_visible_in_markdown` lolos |
| LOW-2 | `BrokerSpec` menolak `max_lot < min_lot`. | `scripts/smallcap_qa` fuzz P1 kini gagal (usang, lihat di bawah). Pengganti `test_p1_fuzz_valid_specs_only` lolos. |
| LOW-1b | Validasi: unit `STOP` harus punya harga tutup terburuk yang menyentuh stop (toleransi 1e-9). Generator sintetis **v2** membulatkan exit STOP dalam sen sehingga pasti menyentuh stop (sebelumnya 58/116 unit berselisih ±0,005). | `test_stop_exit_requires_adverse_reaching_stop` lolos |
| LOW-3 | **Tidak dikerjakan**, sesuai brief. Dicatat di "Batas yang disengaja". | — |

**Angka sintetis yang berubah karena LOW-1b (generator v2):** skip MIN_LOT arm 3% adaptive 49 → 48. Arm lain tidak
berubah (300/299/258/42/0–1/0). Ekuitas akhir sintetis ikut bergeser karena harga exit STOP berubah ±0,005.
Contohnya 2% fixed 111,52 → 111,44. Semuanya data SINTETIS, mekanika saja, bukan bukti edge.

## Hasil uji

| Perintah | Hasil |
|---|---|
| `python -m pytest -q tests/` (lokal, sebelum commit holdout/CI) | 1649 passed, 5 skipped, 3 xfailed (12 menit 16 detik) |
| `python -m pytest -q tests/test_smallcap.py` | **96 passed** (71 lama + 25 baru). Ke-25 tes baru **gagal semua** di `main` lama `d274123`, sebagai kontrol. |
| `SMALLCAP_QA_ROOT=$PWD python -m pytest -q scripts/b16_review` | **124 passed, 0 failed** (definisi selesai butir 2). Probe tidak diubah. |
| `python -m pytest -q scripts/smallcap_qa` | **82 passed, 3 failed**. Ketiganya probe yang dinyatakan usang di review B16: `test_bootstrap_draws_only_executed_trades_and_common_draws_across_stress` (P4), `test_qualified_path_is_self_declared` (karakterisasi MED-5), dan `test_lots_are_floor_of_budget_and_never_exceed_it` (fuzz P1, karena LOW-2 sekarang menolak spec `max_lot < min_lot` yang dipakainya; penggantinya `test_p1_fuzz_valid_specs_only` lolos). |
| `node web/tests/parity.mjs` | cocok: 9 kasus, 420 trade, 30.000 bar. `make_fixture.py` tidak mengubah fixture. |
| `node web/tests/no_lookahead.mjs` | 4.308 pemeriksaan, lolos |

## Mutasi (apa adanya, termasuk yang lolos)

Sebelum dijalankan, setiap string mutan di `mutation_probe.py` dan `run_mutants.py` diperiksa muncul tepat sekali
di kode baru. Sempat ada satu bentrok: N05 muncul dua kali karena validasi unit skip menyalin ekspresi cek
berhingga. Kode diubah (`_finite_number`), bukan definisi mutannya. Definisi mutan tidak diubah.

**`scripts/smallcap_qa/mutation_probe.py` (tes penulis vs probe QA):**

```
baseline: tes penulis gagal 0, probe QA gagal 3
```

| Mutan | Tes penulis | Probe QA |
|---|---|---|
| M01 lot dibulatkan ke atas | TERTANGKAP (19) | TERTANGKAP (14) |
| M02 urutan MIN_LOT/MARGIN dibalik | TERTANGKAP (1) | TERTANGKAP (1) |
| M03 batas censored dibuang | TERTANGKAP (1) | TERTANGKAP (1) |
| M04 stop-out dinilai di harga exit | TERTANGKAP (37) | TERTANGKAP (36) |
| M05 ambang 50% tetap USD 50 | TERTANGKAP (1) | TERTANGKAP (6) |
| M06 blok menyeberang segmen | TERTANGKAP (1) | TERTANGKAP (3) |
| M07 spread dihitung dua kali di exit | TERTANGKAP (6) | TERTANGKAP (3) |
| M08 komisi satu sisi | TERTANGKAP (1) | lolos |
| M09 seed bergeser | TERTANGKAP (1) | TERTANGKAP (3) |
| M10 stress leverage diabaikan | TERTANGKAP (1) | TERTANGKAP (1) |
| M11 Wilson z = 1,645 | TERTANGKAP (1) | TERTANGKAP (11) |
| M12 gerbang sintetis dibuang | TERTANGKAP (1) | lolos |
| M13 HWM tidak dinaikkan mark terbaik | TERTANGKAP (1) | lolos |
| M14 slippage keluar tak masuk risiko | TERTANGKAP (2) | TERTANGKAP (7) |
| M15 bootstrap tidak dipangkas | TERTANGKAP (2) | TERTANGKAP (1) |
| N01 HIGH-1 bukti asal sintetis diabaikan | TERTANGKAP (2) | TERTANGKAP (1) |
| N02 HIGH-1 CLI menerima --units dengan --synthetic | TERTANGKAP (1) | TERTANGKAP (1) |
| N03 MED-1 margin kembali ke harga entry | TERTANGKAP (1) | TERTANGKAP (1) |
| N04 MED-2 stress kronologis dibuang | TERTANGKAP (4) | lolos |
| N05 MED-3 cek berhingga dibuang | TERTANGKAP (18) | TERTANGKAP (8) |
| N06 MED-4 jalur < floor tidak dihitung | TERTANGKAP (1) | lolos |
| N07 MED-5 hash unit tidak dicek | TERTANGKAP (1) | lolos |
| N08 MED-5 manifest tidak diverifikasi | TERTANGKAP (1) | lolos |

Tertangkap: tes penulis 23/23, probe QA 16/23

Tes penulis tetap menangkap 23/23 setelah perbaikan B16. Tujuh mutan lolos dari probe QA; itu celah pada probe QA, bukan pada tes penulis.

**`scripts/b16_review/run_mutants.py` (probe peninjau):**

```
baseline: probe B16 gagal 0 (temuan baru): []
```

| Mutan | Probe B16 |
|---|---|
| M01 lot dibulatkan ke atas | DIBUNUH (14) |
| M02 urutan MIN_LOT/MARGIN dibalik | DIBUNUH (1) |
| M03 batas censored dibuang | lolos |
| M04 stop-out dinilai di harga exit | DIBUNUH (22) |
| M05 ambang 50% tetap USD 50 | DIBUNUH (1) |
| M06 blok menyeberang segmen | DIBUNUH (4) |
| M07 spread dihitung dua kali di exit | DIBUNUH (8) |
| M08 komisi satu sisi | DIBUNUH (2) |
| M09 seed bergeser | DIBUNUH (3) |
| M10 stress leverage diabaikan | DIBUNUH (1) |
| M11 Wilson z = 1,645 | lolos |
| M12 gerbang sintetis dibuang | DIBUNUH (5) |
| M13 HWM tidak dinaikkan mark terbaik | DIBUNUH (5) |
| M14 slippage keluar tak masuk risiko | DIBUNUH (8) |
| M15 bootstrap tidak dipangkas | DIBUNUH (4) |
| N01 HIGH-1 bukti asal sintetis diabaikan | DIBUNUH (4) |
| N02 HIGH-1 CLI menerima --units dengan --synthetic | DIBUNUH (2) |
| N03 MED-1 margin kembali ke harga entry | DIBUNUH (1) |
| N04 MED-2 stress kronologis dibuang | DIBUNUH (4) |
| N05 MED-3 cek berhingga dibuang | DIBUNUH (54) |
| N06 MED-4 jalur < floor tidak dihitung | DIBUNUH (2) |
| N07 MED-5 hash unit tidak dicek | DIBUNUH (1) |
| N08 MED-5 manifest tidak diverifikasi | DIBUNUH (13) |
| R01 cek reviewer_independent dibuang | DIBUNUH (3) |
| R02 cek effective_date spec dibuang | DIBUNUH (2) |
| R03 long memakai margin di mark (kurang konservatif) | DIBUNUH (1) |
| R04 batas DD 10% eksklusif | DIBUNUH (1) |
| R05 censoring karena stress spread dibuang | DIBUNUH (2) |
| R06 hit 50% di mark terburuk dibuang | DIBUNUH (2) |
| R07 stress kronologis memakai base | DIBUNUH (4) |
| R08 label tertukar | DIBUNUH (5) |
| R09 digest unit mengabaikan exit_mid | DIBUNUH (2) |

Dibunuh probe B16: 30/32

Sama dengan baseline [review B16](XAUUSD_B16_REVIEW.md) (21/23 mutan M/N, 9/9 mutan R). M03 dan M11 lolos, sesuai INFO-E. Perbaikan B16 tidak membuka celah baru di probe peninjau.

**`scripts/b16_fix/mutants.py` (mutan baru untuk kode perbaikan, terhadap tes penulis — bukan bukti independen):**

```
baseline: tes penulis gagal 0
```

| Mutan | Tes penulis |
|---|---|
| F01 MED-A fold tidak direset (sampel fold = seluruh aliran) | DIBUNUH (3) |
| F02 MED-B penyebut skip rate tanpa skip hulu | DIBUNUH (1) |
| F03 MED-B skip hulu tidak dihitung | DIBUNUH (4) |
| F04 MED-A segmen boleh menyeberang fold | DIBUNUH (1) |
| F05 MED-B unit skip boleh membawa harga eksekusi | DIBUNUH (1) |
| F06 MED-B alasan skip tak dikenal diterima | DIBUNUH (1) |
| F07 MED-B simulate menerima unit skip | DIBUNUH (1) |
| F08 MED-A CSV tanpa kolom fold diterima | DIBUNUH (1) |
| F09 LOW-1b STOP tanpa sentuhan stop diterima | DIBUNUH (1) |
| F10 LOW-2 max_lot < min_lot diterima | DIBUNUH (1) |
| F11 LOW-A qualified truthy | DIBUNUH (1) |
| F12 LOW-B initial_equity tidak dicek | DIBUNUH (6) |
| F13 LOW-C penanda cens dibuang | DIBUNUH (1) |
| F14 LOW-1b generator kembali membulatkan biasa | DIBUNUH (10) |

Dibunuh tes penulis: 14/14

Mutan F ditulis oleh penulis perbaikan sendiri dan diuji dengan tes penulis. Angka 14/14 bukan bukti independen; peninjau sebaiknya menulis mutannya sendiri.

## Definisi selesai (brief) — status

| # | Syarat | Status |
|---|---|---|
| 1 | `pytest tests/` hijau, paritas cocok | **Terpenuhi** (lokal: 1649 passed, 5 skipped, 3 xfailed; `node web/tests/parity.mjs` cocok, fixture tidak berubah) |
| 2 | `scripts/b16_review` 124 passed, 0 failed | **Terpenuhi** |
| 3 | `scripts/smallcap_qa` hanya probe usang yang gagal | **Terpenuhi** (3: P4, karakterisasi MED-5, fuzz P1) |
| 4 | Kedua suite mutasi dijalankan dan dilaporkan | **Terpenuhi** (tes penulis 23/23, probe QA 16/23, probe B16 30/32, mutan F 14/14) |
| 5 | Dokumen memuat mode fold/kontinuitas, skip hulu dan urutannya, arti `censored`, keputusan MED-4 | **Terpenuhi** (`docs/SMALL_CAPITAL_SIMULATOR.md`) |
| 6 | Laporan ini dengan SHA commit perbaikan | **Terpenuhi** (`02d3dc6`) |

## Untuk peninjau

Yang disarankan untuk probe baru MED-A dan MED-B (peninjau yang memutuskan):

1. Reset per fold dengan angka tangan, misalnya rugi di fold 0 lalu menang di fold 1. Bandingkan dengan oracle
   yang dijalankan terpisah per fold.
2. Ruin di satu fold tidak terbawa ke fold berikutnya di `fold_scoring`, tetapi terbawa di `continuity`.
3. Bootstrap per fold: indeks jalur ⊆ trade fold itu, dan bentuk (jalur, trade tertutup fold).
4. Unit skip hulu: penyebut, tidak dieksekusi, streak tidak terputus, validasi format, CSV dengan sel kosong.
5. Urutan skip hulu vs RUINED dan tafsiran pemetaan 03C.

Selesainya perbaikan ini **tidak** menutup B16 dan tidak mengotorisasi Phase 04. B16 tetap **OPEN** sampai review
ulang, dan statusnya tetap "diterima owner lewat D1". Urutan TRADING_PLAN §8 tetap berlaku.

## Cara mengulang

```bash
git fetch origin claude/zen-einstein-plidya && git checkout 02d3dc6
python -m pytest -q tests/test_smallcap.py
SMALLCAP_QA_ROOT=$PWD python -m pytest -q -p no:cacheprovider scripts/b16_review      # 124 passed
python -m pytest -q -p no:cacheprovider scripts/smallcap_qa                           # 82 passed, 3 failed (usang)
python scripts/smallcap_qa/mutation_probe.py
python scripts/b16_review/run_mutants.py
python scripts/b16_fix/mutants.py
```
