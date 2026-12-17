# Paket G — Latihan penerimaan pesan mock (17 Desember 2026)

Baseline: `4bf945bcdcaca7ee54fd67b78f6ef3c3f5958fc3`. Paket A–D telah merged (#121–124).

## Yang sudah tersedia

Kontrak Phase 05A v2 (`docs/PHASE_05A_API_SPEC.md`,
`docs/PHASE_05A_LATENCY_V2_SPEC.md`, `xauusd/realtime/api_v2.py`) telah
membawa identitas, eligibility, expiry, candidate entry plan dengan bracket
dan lot, serta alasan invalidasi. Tidak dibuat engine sinyal/risk/kontrak
eksekusi kedua. API tetap read-only.

## Delta

- `xauusd/realtime/mock_receipt.py`: proyeksi identitas snapshot terbaru
  yang dibuat fixture `MOCK_V1` ke envelope JSON metadata-only. Arah,
  harga, SL/TP, lot, dan referensi quote tidak diteruskan. Deadline
  eksklusif tidak lebih panjang dari expiry/sisa window snapshot.
- Consumer dalam proses tunggal: cek scope, manifest/generation,
  format identitas, waktu virtual, duplikat, emergency stop.
  Clock invalid/mundur menghentikan sesi; tidak ada aksi resume.
  Semua outcome menyatakan `order_created=false`.
- `tests/realtime/test_mock_receipt.py`: sembilan tes unittest, termasuk
  22 subkasus negatif pada dua tes parametrik.

## Bukti langsung

Salinan persis dua berkas baru di direktori terisolasi Linux diuji dengan
Python 3.12 menggunakan `PYTHONPATH=. python tests/realtime/test_mock_receipt.py -v`:
**9/9 lulus**. Pytest tidak tersedia di runtime; suite penuh dan integrasi
dengan writer/API nyata belum dijalankan. Fixture hand-written, bukan hasil
API; bentuknya diperiksa terhadap definisi SignalLatest v2 pada baseline.
CI/review independen masih diperlukan.

## Batasan

Ini hanya latihan kontrak receipt, bukan EA, sinyal actionable, proof
eligibility atau fill. Caller wajib memakai fixture generated dan clock
yang sama dengan snapshot; label bukan bukti provenance/autentikasi.
Consumer tidak menerima koneksi jaringan, tidak menghubungi broker,
tidak memiliki routing order, tidak memeriksa ulang gate, tidak
mengklaim idempotensi lintas restart dan tidak membuktikan keamanan transport.
Envelope dapat dibuat manual, sehingga tidak boleh digunakan sebagai
izin atau bukti readiness. Master Log dan dashboard dikelola oleh
koordinator sprint. Tidak ada perubahan acceptance, gate, histori,
holdout, pilot, atau trading.
