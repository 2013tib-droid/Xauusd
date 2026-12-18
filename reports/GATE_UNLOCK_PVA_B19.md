# Gate Unlock Paket C · Bukti PVA-01 dan keputusan B19-2021

Mandat [#152](https://github.com/2013tib-droid/Xauusd/pull/152) · [Kontrak #149](continuation_pva01.md) · [Runbook](RUNBOOK_PRE_VPS_RESEARCH.md)

**PVA-01 OPEN · B19-2021 EVENT CORROBORATED / PENDING · 0/16 VERIFIED · 0/11 READY.**
Permintaan belum dikirim. Dokumen privat dan keputusan tertulis belum tersedia untuk diperiksa di sini. Rekonsiliasi belum dijalankan. Semua isian kosong berstatus PENDING. Merge laporan ini tidak memberi izin akuisisi.

## 1. Permintaan tunggal untuk diteruskan owner

**Subjek — XAUUSD Dev 2020–2022 UTC | konfirmasi tertulis dan metadata saja**

Yth. provider dan kustodian,

Mohon balas melalui kanal privat dengan referensi dokumen resmi, penerbit, versi, tanggal berlaku dan batasan untuk setiap butir. Nyatakan “tidak diketahui” atau “tidak tersedia” bila perlu. Jangan kirim harga, raw, kredensial, nomor akun, data di luar Dev atau berkas campuran. Jangan memulai ekspor baru.

1. **Identitas dan asal.** Siapa penyedia dan kustodian, apa produk, simbol XAUUSD beserta spesifikasi instrumen, server, ID feed dan revisinya? Jelaskan sumber hulu, metode pencatatan, transformasi, versi alat dan waktu UTC pembuatan artefak. Jelaskan hubungan dengan XM, termasuk sumber bersama jika ada. Bagaimana manifest kelengkapan dibuat secara independen dari ekspor yang diuji? Bedakan manifest feed yang sama dari feed pembanding independen XM.
2. **Hak per feed.** Mohon rujuk klausul atau izin tertulis untuk penyediaan metadata, penggunaan riset privat, pengolahan, penyimpanan privat, masa retensi dan penghapusan, akses reviewer independen serta batas berbagi ringkasan. Pisahkan hak metadata dari hak harga dan sebutkan pembatasan akun/platform.
3. **Cakupan PVA-01.** Hanya [2020-01-01, 2023-01-01) UTC. Konfirmasikan jenis dan ukuran chunk sesuai worksheet. Untuk setiap permintaan cakupan, pertahankan persis `key`, `kind`, `start`, `end` dan berikan `row_count`, `sha256` kanonik beserta metode kanonisasi, `evidence`, `artifact_name`, `source` dan `independence_basis`. Untuk penutupan penuh, berikan kalender resmi bertanggal dengan awal/akhir UTC, dasar penutupan dan referensi artefak yang mencakup job utuh berurutan. Jangan simpulkan penutupan dari ketiadaan baris.
4. **D-TZ.** Untuk permintaan jam, berikan interval berlaku UTC, zona dan aturan DST, `season` (winter/summer), `source_offset_minutes` dan `request_offset_minutes` bertanda secara terpisah. Sertakan bukti kedua musim dan waktu transisi beserta offset sebelum/sesudah, atau dasar resmi bila tetap. Tautkan setiap interval ke bukti, nama artefak dan sumber.
5. **B19-2021.** Apakah feed independen XM mencakup BID dan ASK minimal M1 untuk [8 Agustus 2021 22:00, 9 Agustus 00:00) UTC saja? Mohon konfirmasi kelengkapan per sisi, basis waktu, ketersediaan provenance dan hak verifikasi privat secara tertulis. Cukup konfirmasi ketersediaan tanpa nilai harga.

Terima kasih. Mohon cantumkan nama penanggung jawab, peran dan waktu jawaban UTC.

## 2. Penerimaan privat PVA-01

| Penanggung jawab | Bukti yang ditunggu | Status |
|---|---|---|
| Owner | Mandat metadata-only Dev, kustodian, identitas/revisi, jenis, chunk, tujuan dan hak per feed | PENDING |
| Kustodian | Baseline schema 1 dan JSON utuh #141 `--request-template` yang cocok, manifest/closure, D-TZ dan artefak rujukan | PENDING |
| Reviewer independen | Nama, UTC, keputusan dan alasan per bukti termasuk entri lama | PENDING |

Kustodian menyimpan kedua acuan privat tanpa perubahan. Teruskan hanya rincian permintaan yang boleh dibagikan. Susun jawaban #149 dengan tepat tiga kunci `chunk_minutes`, `kinds`, `metadata`. Gunakan snapshot schema 1 kumulatif, identity/revision tetap, seluruh entri lama dipertahankan. Tambahkan hanya jawaban sah. Jangan impor worksheet, mengarang digest atau memakai hash ekspor sendiri. Hanya closure penuh menggugurkan kebutuhan jam job terkait.

Bila tiga JSON sah tersedia, ikuti [perintah #149](continuation_pva01.md). Kode 2 berarti tolak dan selidiki konflik, kode 3 berarti minta kembali exact key dengan missing_coverage atau missing_clock, kode 0 maksimal **METADATA_MAPPED_UNVERIFIED**. Reviewer mencocokkan dokumen hak, identitas, independensi, artefak dan digest, jumlah, interval, closure dan D-TZ dengan seluruh inventaris. Karantina selisih. Izin Dev aktual tetap terpisah setelah syarat runbook terpenuhi.

## 3. Lembar keputusan owner sebelum memperoleh harga

[Protokol v1 PAKET-13B-20261214](../configs/b19_2021_comparison_protocol.json) tetap **PROPOSED**. [Handoff §5–6](XAUUSD_B19_2021_PRICE_EVIDENCE_20261214.md) berlaku.

**Pengungkapan sebelum keputusan.** PAKET-13 (#99) sudah mencatat WGC (~4% dalam 15 menit, di bawah USD 1700), Reuters (low spot 1684,37) dan FOREX.com (~USD 73 dalam sepuluh menit mulai ~22:50 UTC). Angka ini dapat membiaskan pemilihan toleransi ke arah lolos. Berita hanya menguatkan kejadian.

- Owner / referensi tertulis / UTC / revisi protokol yang ditinjau — ___
- Keputusan (pilih satu) — [ ] setujui usulan utuh [ ] revisi sebelum harga [ ] tunda/tolak
- Usulan — BID lawan BID, ASK konteks. Agregasi M1 ke M15. Tembus pertama saat low BID < USD 1700, waktu ±1 menit, low ±USD 5, range ±15% relatif terhadap range XM. Definisi metrik dan disposisi mengikuti v1.
- Jendela UTC 8 Agustus 2021 — banding [22:15, 23:30), target [22:45, 23:00), dua tetangga tiap sisi. Batas maksimum akuisisi sesuai butir 1.5.
- Nilai final dan alasan, termasuk dampak pengetahuan berita / konfirmasi belum memperoleh atau meninjau harga pembanding — ___
- Keputusan sumber dan hak terpisah setelah pembekuan — provider, kanal resmi, bukti independensi, referensi lisensi, izin akun dan reviewer, owner serta UTC ___

Jika revisi, catat parameter baru dan minta pengesahan eksplisit sebelum harga. Jika ditunda atau ditolak, berhenti. Hanya setelah persetujuan tertulis, isi `disetujui_oleh`, `keputusan_owner_ref`, `disetujui_utc` dan status APPROVED pada protokol final, lalu commit terpisah tanpa harga. Catat SHA commit bersih. Jangan sesuaikan ambang setelah melihat harga.

**Bukti B19 yang masih PENDING**

- Owner memutuskan hak dan sumber. Dukascopy resmi kandidat saja. Hak JForex belum terbukti. Tanpa scraping atau mirror tanpa lisensi.
- Kustodian memastikan mandat terpisah dan gate runbook sebelum akuisisi apa pun. Untuk tahap berizin kelak, dokumentasikan 15 field PROVENANCE_WAJIB, SHA-256 asli dan potongan, alat/SDK, waktu ekspor UTC, zona/tzdata, sisi, instrumen, resolusi dan review D-02. Simpan privat.
- Wajib LENGKAP untuk target dan tetangga kedua sumber. Jika tak dapat dibandingkan, tetap PENDING. Kustodian menulis disposisi. KONSISTEN hanya REPORTED hingga review independen. BERBEDA dibahas sebelum L5. Pertahankan candle XM apa adanya.

Hanya ringkasan tersanitasi ke repo. B19-2026 dan holdout tetap tersegel. Tidak ada historical backtest.
