# Handoff review independen — CR-IQA-01 (B1) dan simulator USD 100 (B16)

**Tanggal:** 8 Desember 2026. **Dibuat oleh:** Claude (pemegang engineering sementara). Dokumen ini adalah
paket kerja untuk peninjau. Isinya bukan hasil review, dan tidak menutup B1 atau B16.

## Siapa yang boleh menjadi peninjau

Peninjau tidak boleh pernah menulis atau mengubah kode yang ditinjau. Peninjau juga tidak boleh sedang
memegang engineering proyek ini. Karena itu sesi Claude yang menulis simulator dan memverifikasi CR-IQA-01
**tidak memenuhi syarat**, termasuk sesi Claude lain yang mengambil alih engineering. Codex, sebagai penulis
kandidat CR-IQA-01, juga tidak memenuhi syarat untuk B1.

Kalau peninjau seperti itu tidak tersedia, owner bisa memilih jalur kedua yang sudah tercatat di checklist (D1):
menerima verifikasi lintas-agen secara tertulis, dengan risiko yang disebut eksplisit. Jalur ini sah, tapi
statusnya harus dicatat sebagai "diterima owner", bukan "diverifikasi independen".

## Pin

Semua pekerjaan dilakukan di satu commit, yaitu `main` setelah merge PR #34:

| Item | Nilai |
|---|---|
| Commit yang ditinjau | `933cce5de043b2a7174465b4605703aba45b19e2` |
| Blob `xauusd/research/replay.py` (03B) | `46cbba111be7c538ef7a845c1c57a246c6251234` |
| Blob `xauusd/research/phase03c/execution.py` (M1) | `8541e82398ba1317e5f4de7b6bebeb7691520877` |
| Tree `xauusd/smallcap/` | `55589f19a353f0a6fb791b61191ba672ad9c18b5` |
| Blob `tests/test_smallcap.py` | `904dc781ed68662045bb6ccf328745496f7f115a` |

Dua blob riset di atas **identik** dengan blob kandidat CR-IQA-01 `ed4bcbe` yang dicatat di
[verifikasi lintas-agen](XAUUSD_CR_IQA_01_CROSS_AGENT_VERIFICATION.md). Kode itu masuk ke `main` lewat PR #31
(merge `6a54fdf`, 8 Des 09:12 UTC), yang membawa commit integrasi `9eb3ec4`. Jadi peninjau B1 tidak perlu lagi
memeriksa cabang Codex: cukup `main`.

## Bukti yang sudah ada (bukan independen)

| Bukti | Hasil | Sumber |
|---|---|---|
| Workflow *DQA-R-01 stop coverage* di `9eb3ec4` (job regression, independent, mutations) | semua sukses | run 47975376266 |
| `Situs & Uji` (`uji`) di head PR #31 `38cb5fa` | sukses | run 47976100041 |
| Probe konsekutif + `test_stop_coverage.py` di `933cce5`, lokal | **278 passed** | container cloud, Python 3.13 |
| `tests/` penuh di `933cce5`, lokal (setelah build dashboard) | **1.624 passed, 5 skipped, 3 xfailed** | container cloud, Python 3.13 |
| Paritas JS ↔ Python di `933cce5`, lokal | 9 kasus, 420 trade, 30.000 bar, cocok | idem |
| Probe QA simulator `scripts/smallcap_qa/` di `933cce5`, lokal | **81 passed, 4 failed** | idem; keempatnya sudah dijelaskan di [laporan penyelesaian](XAUUSD_SMALLCAP_SIMULATOR_QA_RESOLUTION.md) |
| Mutan simulator | tes penulis 23/23, probe QA 17/23 | idem |

Lingkungan lokal memakai Python 3.13, bukan pin CI 3.12. Hasil hosted tetap rujukan utama.

## B1 — CR-IQA-01: yang diminta dari peninjau

Cacat aslinya: dua open berturut-turut yang tidak tepat waktu membuat breach stop pada bar lengkap berikutnya
terlewat (P&L +USD 22,40, padahal seharusnya ≤ −USD 24,00).

1. **Blob.** Pastikan dua blob di tabel pin cocok dengan `git rev-parse 933cce5:<path>`.
2. **Kontrol baseline.** Di baseline cacat `829528b`, enam probe reproduksi harus gagal 6/6. Di `933cce5` harus
   lolos. Perintahnya ada di [bukti regresi](XAUUSD_CR_IQA_01_REGRESSION_EVIDENCE.md).
3. **Kursor bukti stop.** Uji rantai missing/late sembarang yang masih sah. Periksa sisi adverse, prioritas
   stop vs target, fill open yang menembus stop, slippage, dan waktu observasi.
4. **Interupsi.** Bar tidak lengkap, bar terlambat, bar yang tumpang tindih kalender, pemulihan di quote valid,
   bukti hanya-target tanpa korroborasi, dan censoring di akhir input.
5. **Mutasi.** Bunuh S19 (03B) dan S20 (M1) secara independen dengan
   `scripts/coordinated_delta_iqa/mutate_delta.py`.
6. **Asumsi konservatif.** Kalau satu bar menyentuh SL dan TP, SL harus dianggap kena. Laporkan setiap jalur
   yang melanggar ini.

## B16 — simulator USD 100: yang diminta dari peninjau

Status sebelumnya: QA lintas-agen menemukan HIGH-1 dan MED-1 sampai MED-5. Semuanya diperbaiki dan diuji
ulang oleh penulis (Claude), lalu tes penulis dinaikkan sampai membunuh 23/23 mutan. Penulis yang menguji
perbaikannya sendiri bukan QA.

1. **Kesetiaan ke preregistrasi.** Bandingkan [dokumen simulator](../docs/SMALL_CAPITAL_SIMULATOR.md) dengan
   [preregistrasi](XAUUSD_SMALL_CAPITAL_PREREGISTRATION.md) dan [amandemen 01](XAUUSD_SMALL_CAPITAL_PREREG_AMENDMENT_01.md).
   Tandai setiap tafsiran: sampel bootstrap per arm, urutan HWM, stop-out di mark terburuk, stress yang memicu
   stop baru menjadi censored, dan ambang yang diskalakan dengan `initial_equity`.
2. **Perbaikan HIGH-1 dan MED-1 sampai MED-5.** Uji ulang tiap perbaikan dari spesifikasinya, tanpa memakai tes
   penulis sebagai acuan. Ringkasannya ada di [laporan penyelesaian](XAUUSD_SMALLCAP_SIMULATOR_QA_RESOLUTION.md).
3. **Empat probe yang masih gagal.** Putuskan apakah tiap kegagalan memang bukti perbaikan, atau probe-nya yang
   perlu diperbarui. Khusus dua probe yang saling bertentangan (`max_lot < min_lot` vs fuzz P1), putuskan mana
   yang benar.
4. **Celah probe.** Tambahkan probe independen untuk M12, M13, N04, N06, N07, dan N08. Saat ini keenam mutan itu
   hanya tertangkap oleh tes penulis.
5. **Angka tangan.** Ulangi USD 104,20 (long kena target) dan USD −6,81 (short kena stop, dengan komisi) tanpa
   membaca kode.
6. **Gerbang.** Pastikan jalur non-sintetis menolak input tanpa spec qualified dan manifest yang cocok, dan
   label SYNTHETIC tidak pernah hilang dari keluaran.

Ada satu keputusan yang **bukan** milik peninjau: tafsiran MED-4 (jalur bootstrap di bawah floor). Itu menunggu
owner.

## Perintah

```bash
git checkout 933cce5de043b2a7174465b4605703aba45b19e2
python -m pip install -r requirements-data.txt jsonschema==4.26.0 \
    -r requirements-realtime.txt httpx==0.28.1        # pin CI; Python 3.12
npm ci --prefix web/quantlab && npm run build --prefix web/quantlab   # 4 tes dashboard butuh dist/

python -m pytest -q tests/                            # regresi penuh
node web/tests/parity.mjs                             # paritas

# B1
python -m pytest -q scripts/consolidated_release_iqa/test_dqa_r01_consecutive.py \
    scripts/consolidated_release_iqa/test_stop_coverage.py
python -m pytest -q --dense scripts/coordinated_delta_iqa/research   # ±12 menit
python scripts/coordinated_delta_iqa/mutate_delta.py --candidate "$PWD" \
    --python "$(command -v python)" --group research --only S19,S20

# B16
python -m pytest -q tests/test_smallcap.py scripts/smallcap_qa
python scripts/smallcap_qa/mutation_probe.py
python -m xauusd.smallcap.run --synthetic --paths 2000 --out /tmp/smallcap
```

## Yang diserahkan peninjau

Satu laporan per temuan (B1 dan B16). Isinya: SHA yang ditinjau, siapa peninjaunya dan alasan ia independen,
jumlah tes dan mutan, temuan baru dengan tingkat keparahan, dan disposisi: CLOSED, CLOSED WITH LIMITATIONS,
atau OPEN.

## Di luar lingkup

Kualitas strategi, profitabilitas, data historis, kalender, dan spec broker yang sebenarnya. Menutup B1 dan B16
**tidak** mengotorisasi Phase 04. Phase 04 masih butuh data dan kalender yang qualified, spec broker (B17), dan
otorisasi tertulis owner (B5). Urutan TRADING_PLAN §8 tetap berlaku.
