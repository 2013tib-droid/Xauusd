# Brief perbaikan B16 — untuk sesi engineering

**Tanggal:** 9 Desember 2026. **Dari:** sesi peninjau B16 (lihat [review B16](XAUUSD_B16_REVIEW.md)). **Untuk:** sesi
engineering yang memegang `xauusd/smallcap/`.

Peninjau tidak menulis kode perbaikan. Itu disengaja: kalau peninjau ikut menulis kode, review ulangnya tidak lagi
sah. Brief ini hanya menjelaskan **apa** yang harus benar. **Bagaimana** caranya diserahkan ke engineering. Setelah
selesai, sesi peninjau yang sama meninjau ulang hasilnya, dengan probe `scripts/b16_review/` dan probe baru untuk
MED-A dan MED-B.

## Keputusan owner (9 Desember 2026)

Keputusan diambil lewat pertanyaan pilihan di sesi peninjau:

1. **Pembagian peran:** perbaikan dikerjakan sesi engineering terpisah, dan sesi peninjau meninjau hasilnya.
2. **MED-4: tafsiran v1.1 dipertahankan.** Probabilitas dihitung atas semua jalur bootstrap. Jumlah dan pangsa
   jalur dengan trade tertutup < 30 tetap dilaporkan per stress. Pemangkasan jalur ke jumlah draw tidak berubah,
   sehingga **kode tidak berubah**. Yang perlu diubah hanya teks yang masih menulis "belum diputuskan owner":
   - `docs/SMALL_CAPITAL_SIMULATOR.md`, baris "Floor per jalur";
   - string `bootstrap_trim` di `run.py`.

   Ubah keduanya menjadi "diputuskan owner 9 Desember 2026: v1.1 dipertahankan". Ini bukan perubahan definisi,
   jadi tidak butuh amandemen. Keputusannya tetap harus tercatat sebelum ada data qualified.
3. **MED-A dan MED-B diperbaiki di kode**, bukan dicatat sebagai batas v1.

## Wajib diperbaiki

### MED-A — reset akun per fold, dan label simulasi kontinuitas

**Sumber.** Preregistrasi: "Compound chronologically within each fold and retain the frozen fresh-account reset
for fold scoring and holdout confirmation". Simulasi kontinuitas lintas jendela adalah laporan terpisah, di luar
seleksi, DSR/PBO dan holdout. [Protokol validasi](../docs/PHASE_03C_VALIDATION_PROTOCOL.md) baris 11: "Initialize
a fresh test account".

**Yang harus benar:**
1. Format unit punya penanda fold yang eksplisit. Pilihannya: kolom baru, atau penetapan tertulis bahwa
   `segment` = fold. Pilihan ini dicatat di dokumen. Hubungannya dengan blok bootstrap juga harus jelas: blok
   saat ini tidak menyeberang `segment`.
2. **Mode skor per fold** (default untuk angka yang dipakai menilai):
   - ekuitas, HWM, status ruin/stop-out dan streak direset ke `initial_equity` di awal tiap fold;
   - metrik dilaporkan per fold dan ringkasannya;
   - floor 30 berlaku per sampel evaluasi.

   Cara mengagregasi probabilitas lintas fold harus diturunkan dari teks preregistrasi. Kalau teksnya tidak
   menjawab, berhenti dan tanyakan ke owner. Jangan mengarang aturan.
3. **Mode kontinuitas** (perilaku sekarang) tetap ada, tetapi diberi label `continuity` di JSON dan Markdown,
   disertai teks bahwa mode ini tidak dipakai untuk seleksi, DSR/PBO, atau holdout.
4. Bootstrap mengikuti mode yang dipakai. Di mode per fold, satu jalur tidak boleh membawa ekuitas dari fold lain.
5. Embargo antar-jendela tetap dihormati di mode kontinuitas, sesuai preregistrasi ("respects embargoes").

### MED-B — skip hulu: blackout, batas eksposur, bukti hilang

**Sumber.** Preregistrasi: skip "minimum-lot, margin, blackout, exposure-cap and missing-evidence" dicatat terpisah
dalam urutan evaluasi yang dibekukan. Semua peluang sinyal yang sah masuk penyebut. Skip tidak pernah dihitung
sebagai trade nol. TRADING_PLAN §7: blackout berita tanpa pengecualian.

**Yang harus benar:**
1. Unit bisa membawa alasan skip hulu, minimal `BLACKOUT`, `EXPOSURE_CAP` dan `MISSING_EVIDENCE`. Unit seperti itu:
   - masuk penyebut `skip_rates`;
   - **tidak pernah dieksekusi**;
   - tidak mengubah ekuitas, HWM, atau streak;
   - dilaporkan per alasan, sama seperti `MIN_LOT` dan `MARGIN`.
2. **Urutan evaluasi.** Dokumen Phase 03C yang dibaca peninjau tidak menyebut urutan yang dibekukan secara
   eksplisit. Engineering harus menemukan sumbernya. Kalau tidak ada, catat urutan yang dipilih sebagai tafsiran
   di dokumen dan minta konfirmasi owner. Kalau satu peluang kena beberapa alasan, yang dicatat satu alasan
   pertama menurut urutan itu.
3. **Arti `censored=True` di unit harus diputuskan.** Pilihannya:
   - (a) diperlakukan sebagai `MISSING_EVIDENCE` (skip), atau
   - (b) tetap dieksekusi dengan jalur ditandai censored, seperti sekarang.

   Pilih salah satu, catat alasannya, dan pastikan sesuai bunyi preregistrasi: "Report censored windows and fills
   whose execution price cannot be established" dan "Block further evaluation where required ... pricing inputs are
   unqualified". Pilihan ini tidak boleh dibuat lebih optimistis dari sekarang.
4. Validasi menolak alasan skip yang tidak dikenal, dan menolak unit skip yang sekaligus diberi data harga yang
   akan dieksekusi, kalau itu tidak konsisten.

## Perbaikan kecil (probe sudah ada, harus lolos tanpa diubah)

| Temuan | Yang harus benar | Probe |
|---|---|---|
| LOW-A | `qualified` di spec hanya sah bila boolean `True`. String `"false"`/`"no"` dan angka ditolak atau dianggap tidak qualified. | `scripts/b16_review/test_b16_gate.py::test_NEW_spec_qualified_must_be_boolean_true` |
| LOW-B | `initial_equity` harus angka berhingga > 0, baik di API maupun CLI. | `scripts/b16_review/test_b16_mechanics.py::test_NEW_initial_equity_*`, `test_NEW_cli_initial_equity_nan_rejected` |
| LOW-C | Sel tabel Markdown "Stress kronologis" menandai jalur censored (teks mengandung "cens"). | `scripts/b16_review/test_b16_reporting.py::test_NEW_censored_chronological_stress_is_visible_in_markdown` |

## Boleh dikerjakan bila sempat (di luar keputusan owner hari ini)

- **LOW-2:** tolak spec dengan `max_lot < min_lot`. Fuzz P1 di `scripts/smallcap_qa/` akan gagal karena memakai spec
  tak sah. **Jangan ubah probe QA itu.** Catat di laporan bahwa fuzz P1 usang, dan bahwa penggantinya
  (`test_p1_fuzz_valid_specs_only`) lolos. Bukti: `python scripts/b16_review/low2_conflict.py`.
- **LOW-1b:** perbaiki dulu pembulatan generator sintetis (unit STOP yang mark adverse-nya tidak menyentuh stop,
  selisih ±0,005). Baru setelah itu pasang validasinya. Angka sintetis akan berubah, dan itu harus dilaporkan.
- **LOW-3** (financing di risiko rencana): **jangan dikerjakan** sebelum ada keputusan tafsiran yang tercatat.

## Batas kerja engineering

- **Jangan ubah** `scripts/b16_review/`, `scripts/smallcap_qa/` (kecuali `mutation_probe.py` bila definisi mutan
  harus mengikuti kode baru, dengan alasan tertulis), `reports/XAUUSD_B16_REVIEW.md`, atau laporan QA lama.
- Asumsi konservatif dipertahankan: stop-out di mark terburuk, HWM dari mark terbaik, SL menang bila SL dan TP
  tersentuh. Tidak ada perubahan yang membuat angka lebih optimistis.
- Tidak ada angka probabilitas profit atau risk of ruin di laporan perbaikan.
- Simulator tidak punya port web, tetapi `node web/tests/parity.mjs` tetap harus hijau.

## Definisi selesai

Diukur di commit perbaikan, dengan lingkungan sesuai bagian Perintah [handoff](XAUUSD_INDEPENDENT_REVIEW_HANDOFF_B1_B16.md):

1. `python -m pytest -q tests/` hijau, dan `node web/tests/parity.mjs` cocok.
2. `SMALLCAP_QA_ROOT=$PWD python -m pytest -q scripts/b16_review` → **124 passed, 0 failed**. Probe peninjau tidak
   boleh diubah.
3. `python -m pytest -q scripts/smallcap_qa` → hanya probe yang dinyatakan usang di review B16 yang boleh gagal
   (P4, karakterisasi MED-5, dan fuzz P1 bila LOW-2 dikerjakan), masing-masing dengan alasannya.
4. `python scripts/b16_review/run_mutants.py` dan `python scripts/smallcap_qa/mutation_probe.py` dijalankan.
   Angkanya dilaporkan apa adanya, termasuk mutan yang lolos.
5. `docs/SMALL_CAPITAL_SIMULATOR.md` memuat: mode per fold dan mode kontinuitas, alasan skip hulu dan urutannya,
   keputusan arti `censored`, dan keputusan MED-4.
6. Laporan penyelesaian baru di `reports/`, dengan SHA commit perbaikan, lalu serahkan kembali ke peninjau.

Selesainya perbaikan ini **tidak** menutup B16 dan tidak mengotorisasi Phase 04. B16 baru bisa ditutup setelah
review ulang, dan statusnya tetap "diterima owner lewat D1". Urutan TRADING_PLAN §8 tetap berlaku.
