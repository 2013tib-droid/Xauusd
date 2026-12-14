# Kesiapan rekayasa · 13 Desember 2026

Kajian kandidat untuk OSS-D pada [main 246a858](https://github.com/2013tib-droid/Xauusd/tree/246a858b48a41974f506016ceb2776fedc98678c). VERIFIED berarti bukti langsung untuk cakupan baris tersebut. PARTIAL berarti ada bagian yang belum terpenuhi. MISSING berarti tidak ditemukan pada cakupan inspeksi. UNKNOWN berarti bukti tidak cukup. NOT APPLICABLE dipakai untuk mekanisme yang belum relevan.

## Bukti GitHub dan checkout

| Kemampuan | Status | Bukti dan batas |
|---|---|---|
| CI | VERIFIED | 28 YAML di .github/workflows. pages.yml menjalankan uji saat PR dan push main. Build situs bergantung pada uji. Deployment dibatasi cabang default. |
| Riwayat run | VERIFIED | Sampel API actions/runs 100 terbaru lintas cabang saat inspeksi memuat 93 sukses, 5 tanpa kesimpulan dan 2 gagal. Lihat rincian di bawah. |
| Aturan main | VERIFIED | [Protect main 28935160](https://github.com/2013tib-droid/Xauusd/rules/28935160) aktif. API rules/branches/main melarang penghapusan dan non-fast-forward, mewajibkan PR dan hanya konteks `uji` (app 15368, strict false). |
| Proteksi klasik | UNKNOWN | Endpoint branches/main/protection mengembalikan 403. Jangan menyimpulkan tidak ada proteksi lain. |
| Review independen | PARTIAL | tests/independent dan reports/XAUUSD_CONSOLIDATED_RELEASE_READINESS_IQA.md memberi contoh QA terpisah. Ruleset menetapkan 0 approval, tanpa kewajiban CODEOWNERS atau persetujuan push terakhir. .github/CODEOWNERS mencakup empat jalur tertentu saja. |
| Provenance INT-CAL | VERIFIED | int-cal-provenance.yml pada PR ke main mengambil check_pr.py dari 55aff7269b8895f12ce781e0f8b614556e4d9c2f dan memeriksa base, head dan SHA gabungan. [Run 49126935452](https://github.com/2013tib-droid/Xauusd/actions/runs/49126935452) sukses di a817df7. Di luar daftar check wajib. Cakupan khusus INT-CAL. |
| Paritas Python/JS | VERIFIED | pages.yml menjalankan parity.mjs, no_lookahead.mjs dan regenerasi make_fixture.py dengan pemeriksaan diff. Uji lokal terhadap fixture tersimpan cocok untuk 9 kasus dan 420 trade. |
| Sintetis | VERIFIED | CLI --synthetic berhasil lokal. tests/test_no_lookahead.py, coordinated-synthetic.yml dan phase-02b-low-storage.yml menyediakan cakupan tambahan. Bukti native terpisah. |
| Dependensi | PARTIAL | requirements.txt memakai batas bawah. requirements-data.txt dan requirements-realtime.txt mematok versi langsung. OAuth dan backup terpisah. Tidak ada lock Python lengkap dengan hash. web/quantlab/package-lock.json dan npm ci tersedia. Tidak ditemukan konfigurasi Dependabot/Renovate di pohon Git. |
| Hak workflow | PARTIAL | Semua 28 mendeklarasikan permissions dan contents read. pages.yml memberi pages write dan id-token write pada tingkat workflow termasuk job pengujian, tunduk pada pembatasan event GitHub. |
| Pin SHA Actions | MISSING | Referensi uses memakai tag mayor seperti checkout@v4 dan setup-python@v5. Pin skrip INT-CAL terpisah dari pin Actions. |
| Proses rilis | PARTIAL | Ada laporan readiness dan hosted CI. API releases dan tags kosong, tanpa tag Git. Belum ada bukti siklus distribusi berversi. |
| Penerbitan npm dashboard | NOT APPLICABLE | web/quantlab/package.json menetapkan private true. |
| Build berulang | PARTIAL | npm run build memeriksa TypeScript dan menjalankan build.mjs. web/build.sh menyalin situs termasuk docs dan mengecualikan fixture. Runner latest dan versi minor alat dapat berubah. Kesamaan hash dua build belum dibuktikan. |

[Run main 49126559189](https://github.com/2013tib-droid/Xauusd/actions/runs/49126559189) masih menjalankan uji saat sampel diambil. [Run sebelumnya](https://github.com/2013tib-droid/Xauusd/actions/runs/49123988260) sukses pada 47928d1. Low-storage gagal pada [81142f4](https://github.com/2013tib-droid/Xauusd/actions/runs/49059807454) dan [765091b](https://github.com/2013tib-droid/Xauusd/actions/runs/49059156714). [00eac4a](https://github.com/2013tib-droid/Xauusd/actions/runs/49121228119) sukses kemudian pada SHA berbeda. Keduanya gagal di langkah ENV-PWSH-01 Windows core. Pesan [commit 3b3b7c4](https://github.com/2013tib-droid/Xauusd/commit/3b3b7c4) mengaitkan run 49059807454 dengan pewarisan PSModulePath dan Set-Acl. Langkah itu sukses pada [run 49060095059](https://github.com/2013tib-droid/Xauusd/actions/runs/49060095059). Penyebab run lainnya dan status native belum dikonfirmasi.

## Pemetaan OpenSSF

Referensi resmi dibaca 13 Desember 2026. Ini pemeriksaan manual selektif tanpa pendaftaran, pengiriman repo ke pemindai, skor atau sertifikasi.

- [Best Practices Passing](https://www.bestpractices.dev/en/criteria/0) — repo_public, repo_track, sites_https, test_invocation dan test_continuous_integration didukung oleh Git publik, Pages HTTPS, README dan Actions. contribution serta contribution_requirements masih kandidat. floss_license dan license_location belum terbukti pada main. version_tags dan release_notes belum punya rilis pembuktian. vulnerability_report_private dan report_responses belum terverifikasi. Jangan menyatakan Passing.
- [Scorecard checks](https://github.com/ossf/scorecard/blob/main/docs/checks.md) — CI-Tests memiliki bukti run. Branch-Protection dan Code-Review hanya sebagian didukung oleh aturan di atas. Pinned-Dependencies dan Token-Permissions memerlukan tindak lanjut. License dan Security-Policy belum punya berkas akar pada baseline. Signed-Releases belum dapat dibuktikan. Status layanan Dependency-Update-Tool di luar Git dan Webhooks tidak diketahui. Belum ada penilaian otomatis atas pemeriksaan lain.

## Urutan tindak lanjut yang diusulkan

Semua butir membutuhkan review independen dan keputusan owner sebelum integrasi. Tidak ada perubahan konfigurasi dalam kajian ini.

| Prioritas dan risiko | Lingkup dan persetujuan tambahan | Bukti penerimaan |
|---|---|---|
| P0 tinggi · tahan publikasi | OSS-D bersama OSS-A, LICENSE, SECURITY.md, docs/oss dan daftar keluaran web/build.sh. Owner hak distribusi dan pengelola kanal privat | Hak tiap materi dan jalur laporan dikonfirmasi, isi situs ditinjau, status §6 selaras atau publikasi tetap ditahan. |
| P1 tinggi · kegagalan historis | Run di atas dan phase-02b-low-storage.yml, pemilik pipeline | Cocokkan langkah gagal dengan PR dan tindak lanjut yang sudah ada. Tautkan bukti pada revisi terkait atau catat masalah terbuka tanpa mengulang pekerjaan aktif. |
| P1 tinggi · hak dan pin | .github/workflows/*.yml, admin Actions | Inventaris tag ke SHA upstream terverifikasi, batasi hak tulis ke job yang memerlukan, buktikan uji PR tanpa deployment dan jalur Pages tetap berfungsi dalam pengujian yang disetujui. |
| P1 tinggi · review | Protect main dan .github/CODEOWNERS, admin repo | Petakan reviewer yang tersedia, simulasi PR dengan perubahan pasca-review, dokumentasikan keputusan enforcement tanpa mengunci pengelola tunggal atau menurunkan uji. |
| P2 sedang · reproduksi | requirements*.txt, web/quantlab/package-lock.json, web/build.sh, pengelola build | Catat resolusi transitif per platform, uji instalasi bersih dan bandingkan dua manifest hash situs serta dashboard pada SHA sama. |
| P2 sedang · pratinjau | CHANGELOG.md dan RELEASE_POLICY.md, pengelola rilis | Latihan lokal tanpa tag, verifikasi checksum, catatan migrasi dan prosedur penarikan. |
| P3 rendah · navigasi | DISCOVERABILITY.md dan PUBLIC_ROADMAP.md, editor OSS-D | Uji tautan dan petunjuk dengan pembaca baru, rekam hambatan tanpa identitas, tunda publikasi sampai disetujui. |
