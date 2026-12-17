# Progres 7C — kesiapan B22/V1b dan L8
17 Desember 2026. Basis #136 `139b06e` (v1.88); main `aa6aaa4`, #134 merged.
#135 merged ke branch #134, bukan main. Integrasikan #136 beserta delta #135
ke main sebelum 7C; jangan menandai penerimaan kandidat sebagai main.

## Delta engineering
Pemeriksaan V1b sebelumnya dapat meluluskan hanya dua sampel terpisah 24 jam
dan dua nilai boot berbeda, tanpa bukti interval, validitas boot, sumber atau
urutan. Fixture lama bahkan mencantumkan boot setelah sampel. Kini:
- Timestamp UTC eksplisit, kronologi ketat, boot tidak di masa depan atau setelah
  sampel, perubahan boot harus berada setelah sampel sebelumnya.
- NTP terkonfigurasi, synced, offset terukur finite dan <0,1 s; tidak melonggarkan
  target yang lebih ketat. Durasi ≥24 jam dan ≥1 reboot tetap.
- Cadence runbook 300 detik; gap >600 detik menahan AUTO-PASS (termasuk reboot).
  Ini toleransi konservatif penilaian otomatis, perlu review IQA; bukan standar
  baru untuk penerimaan operasional. Gap yang lebih lama harus didisposisikan
  atas bukti, bukan rerun sampai hijau.
- Pengukur mengambil sampel terakhir setelah stopwatch mencapai durasi;
  CSV mempertahankan sumber NTP, dan snapshot serta manifest tetap dibuat.
- CSV tidak membuktikan bahwa tidak ada resync manual; perlu bukti owner/IQA.
  Tidak mengklaim akurasi di antara pengukuran atau kesegaran bukti boot terkini.

## Verifikasi dan langkah tersisa
Fixture 289 sampel (5 menit, 24 jam, reboot valid) dan 14 kontrol negatif
mencakup seri jarang, urutan, boot, sumber, sinkronisasi, nilai kosong/NaN/ambang,
format, durasi, reboot dan sampel masa depan. Workflow hosted Windows yang sudah
ada diperluas menjalankan tes acceptance sintetis. Hasil CI dan review
independen belum ada; lingkungan cloud ini tidak memiliki PowerShell. Suite deployment lokal: 6 PASS, 79 SKIP (pwsh tidak tersedia); py_compile dan git diff --check lulus. Uji pertama gagal karena google-auth belum terinstal; setelah dependensi lock yang diperlukan dipasang, 6 PASS.

B22 laptop FAIL (offset 0,15–0,74 s). L8 terakhir 3/30 gagal, syarat 0/30 dan
deadline 150 ms tetap. Perbaikan #120 tidak diulang. Berikutnya setelah VPS
tersedia, SHA/review #120/#134/#136/7C dan izin owner: V0, V1a/b (seri asli,
reboot terjadwal, tanpa resync manual), V2 resmi, V3/V4 L8 tanpa agen pada host.
Hentikan sesuai runbook bila gagal. V5–V8 dan B7 punya gate tersendiri.

Tidak menjalankan native, OAuth, Drive, MT5, transfer, data pasar, backtest,
pilot, trading atau eviction. Tidak menutup blocker. Hitungan kandidat setelah
7B: Fase 6 14/17, Progres 7 15/22; main sebelum integrasi 13/17, 13/22.
B7 NOT ESTABLISHED; NO-GO.
