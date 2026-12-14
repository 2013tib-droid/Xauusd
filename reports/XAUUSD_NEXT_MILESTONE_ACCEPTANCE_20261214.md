# PAKET-6-20261214 · Checklist penerimaan

Setiap baris wajib dalam lingkupnya. PASS hanya jika seluruh kondisi di kanan dibuktikan oleh artefak di tengah pada SHA dan cakupan yang sesuai. Pelanggaran apa pun berarti FAIL. Bukti tidak lengkap tetap UNKNOWN/PENDING dan menahan milestone. [Graf dan penanggung jawab](XAUUSD_CRITICAL_PATH_ACCELERATION_20261214.md) · [mandat](XAUUSD_OWNER_DECISION_PACKAGE_20261214.md) · [native](XAUUSD_NATIVE_CONSOLIDATED_RUNBOOK_20261214.md).

|Cek|Bukti|Kondisi PASS|
|---|---|---|
|L5-1|manifest dan ACL D-01/D-02|hak, provenance, hash dan presisi cocok, cakupan M15 2020–22 lengkap dengan gap terjelaskan, akses di luar dev ditolak sebelum I/O|
|L5-2|D-TZ dan disposisi B19|zona M15 per SHA dan transisi DST terverifikasi, pembanding independen UTC dan sisi sama, kedua anomali dipertahankan dan diputuskan|
|L5-3|mandat L5|owner menyebut SHA, dev saja sebelum 2023 UTC dan keluaran manifest saja|
|04-protokol|registry, freeze dan QA|fold dan metrik dipatok sebelum hasil, D-B16-1..3 dan O-R1/D6 tercatat, replay sesuai kebijakan, temuan material pada jalur terpilih diterima independen|
|P2|manifest tick|hak, provenance, waktu, BID/ASK terurut Jan 2020–Nov 2026, gap dan duplikat ditangani, QA partisi tanpa membuka holdout ke analis|
|P3|manifest kalender|lisensi dan cakupan blackout §7 lengkap, timestamp tersedia saat keputusan tanpa lookahead|
|P4|skip map|persetujuan D-B16-2 dan seluruh alasan terpetakan|
|P5|spec qualified|kontrak, lot, margin, stop-out, swap, komisi dan slippage cocok akun dan sumber, penolakan min lot terjaga|
|P6|diff gate 03C, QA dan freeze baru|sumber historis qualified diterima, yang tidak sah ditolak, registry konsisten|
|P7|hasil gate dan audit segregasi|protokol menolak holdout, isolasi operasional dibuktikan tersendiri|
|P1|izin B5 dan hasil kesiapan|setelah prasyarat di atas, izin tertulis cocok, python -m xauusd.phase04 kesiapan exit 0 dengan P1–P7 PASS|
|B4|trace OA §9 dan restore|A dapat diklasifikasi, B exit 75→76→75→0 sesuai pengecualian §9 tanpa duplikasi, C exit 0, hash cocok, OA-03 perlu disposisi tersendiri|
|B7-1..6|review writer, manifest, izin dan akun|review independen lulus, manifest bertanggal terikat hash, D-01 selesai, holdout dikecualikan, scan PII termasuk UTF-16 bersih, domain kedua MFA terpisah dan izin eksplisit|
|B7-7..10|receipt N6 dan uji gangguan|jumlah, byte dan seluruh SHA cocok, primer dinonaktifkan saat restore di lingkungan baru, resume tanpa duplikasi atau sukses palsu|
|B7-11..14|jadwal dan receipt|retensi, proteksi hapus dan masa kredensial tercatat, ≥2 siklus terjadwal berhasil. Tanpa penghapusan otomatis|
|Native-1|log preflight dan jam|exit 0, sumber sinkron stabil, target L8 log §2a absolut <0,1 s tercapai pada seri sampel|
|Native-2|review EDR, keputusan jam dan log L8|lifecycle lulus tanpa yatim, dua tes restart 3× lulus, tenang 0/30 gagal tanpa SDK_TIMEOUT, stres L1/L2 masing-masing 5× hanya gagal aman SDK_TIMEOUT + RECOVERY_SESSION_LOST, suite penuh hijau|
|Native-3|trace host B13 dan terminal|demo tersambung read-only, watermark tepercaya, writer hidup, bridge dan recovery inkremental tanpa kehilangan atau publikasi saat ACK gagal|
|Pilot-1|hasil native dan checklist host §1|native lulus, checkout tunggal terpatok, MT5 5.0.6231 demo dan API trading terkunci, dua sumber UTC sepakat|
|Pilot-2|konfigurasi dan kalkulasi §2.3|NTFS privat di luar sync dan repo, ruang ≥ required_free_at_start_mib, tanpa sleep, satu collector, batas stop dan prosedur abort §4 siap|
|Pilot-3|form privat §1.1|setelah Pilot-1/2, persetujuan owner bertanggal, SHA40, broker demo, simbol dan jendela UTC ≤2 jam sama persis|

Siap meminta izin setelah semua butir selain mandat akhir lulus. Eksekusi tetap menunggu mandat. Acuan rinci [P1–7](../xauusd/phase04/pipeline.py), [B7-1–14](XAUUSD_CLOUD1_DRIVE_REVIEW_B7_20261212.md), [C11](XAUUSD_LOW_STORAGE_SAFETY_GATE_MATRIX.md) (status software memerlukan S3 terpatok dan receipt Ed25519 berlaku ≤900 detik), [pilot](../docs/PHASE_05C_PILOT_2JAM_RUNBOOK.md).

Baseline P1–6 BLOCKED, P7 PASS pada protokol saja. D-01 OPEN. Backtest dan Phase 04 BLOCKED, backup NOT ESTABLISHED, L8 FAILED, pilot dan paper/live NO-GO, profitabilitas UNKNOWN.
