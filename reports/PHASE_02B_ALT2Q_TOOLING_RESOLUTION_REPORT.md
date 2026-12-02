# Phase 02B-ALT2-Q · Resolusi tooling

## QA-ALT2-01

Cache adalah file selesai yang dirujuk manifest. Reuse memerlukan ukuran dan SHA-256 cocok. File parsial unik per proses dan publish atomik setelah verifikasi. Satu invokasi membatasi payload pembacaan lintas file dan percobaan pada 1–500 MiB, default 500 MiB. Anggaran mencakup byte parsial yang dilaporkan oleh `IncompleteRead`. Anggaran aplikasi tidak mengukur header, overhead TLS, atau byte yang belum diserahkan ke aplikasi. Timeout 30 detik berlaku pada operasi I/O, dengan maksimal tiga percobaan dan jeda 1 lalu 2 detik. Timeout, gangguan koneksi, body terpotong dan HTTP 500/502/503/504 tanpa Retry-After dapat dicoba ulang. Checksum mismatch dan partial response tak terduga menghentikan akuisisi.

Resume dalam invokasi aktif hanya diaktifkan untuk C.zip. Probe HTTP mengembalikan 206, `Content-Range: bytes 0-15/48425825` dan strong ETag cocok. Pada retry, downloader mengirim Range serta If-Range untuk offset terverifikasi. Respons 206 harus memiliki ETag dan Content-Range yang sama dengan identitas serta rentang yang diharapkan. Jika server mengembalikan 200, transfer dimulai ulang dengan anggaran yang tersisa. Validasi akhir tetap mengikat seluruh payload pada SHA-256 manifest. Checkpoint antarproses adalah file selesai; setelah hard kill, file .part unik yang tertinggal dapat dibersihkan dari direktori privat setelah proses berhenti. Run berikutnya mengabaikannya. [Downloader](../scripts/download_phase_02b_alt2.py) · [Manifest](phase_02b_alt2/raw_checksums.json)

## QA-ALT2-02

Tambahan regression tests menguji publication boundary, alignment HTF as-of, prefix invariance dan eksklusi bucket incomplete pada M5/M15/H1/H4. M1 yang absen menyebabkan bucket HTF ditandai incomplete dalam diagnostik. Tes memakai as-of pipeline yang sudah ada. Auditor Sepaul menghasilkan hanya JSONL diagnostik gap serta JSON untuk ekstrem dan ringkasan. Accepted export tetap melalui gerbang pipeline yang sudah ada dan tidak dijalankan untuk kandidat fase ini. [Regression tests](../scripts/test_phase_02b_alt2.py) · [Auditor](../scripts/audit_phase_02b_alt2q.py) · [Accepted dan diagnostic export](../xauusd/data_pipeline/export.py)
