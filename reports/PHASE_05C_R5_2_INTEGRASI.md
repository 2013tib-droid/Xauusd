# Phase 05C-R5.2: integrasi temuan A (storage) dan B (jam)

Basis: kandidat R5.1 `5acf8ec`. Perbaikan B (`6c5cb0b`, lihat `PHASE_05C_R5_2_CLOCK.md`) dan
perbaikan A (`667d7ce`, lihat `PHASE_05C_R5_2_STORAGE.md`) dikerjakan paralel lalu digabung di sini.

## Konflik dan penyelesaian
- `tick_journal.py`, signature `TickJournal.append`: B menambah `_renewing`, A menambah `_stored`.
  Keduanya dipertahankan; tidak ada logika yang berubah.
- `tick_capture.py`, impor: gabungan impor sizing (A) dan provider/re-attest (B).

## Interaksi yang dikunci tes
`tests/realtime/test_phase_05c_r5_2_integration.py`: collector pilot dengan feed bertick, BATCH
memakai kodek `zlib-b64-json/1`, minimal dua `CLOCK_ATTESTED` renewal (JSON polos, kuorum 2),
epoch writer tetap 1, dan `replay_ticks` menghasilkan tabel turunan (`ticks`, `candles`, `quality`,
`corrections`, `coverage_intervals`, `state`) yang identik dengan sumber.

## Hasil tes (Linux, sintetis)
`python3 -m pytest tests/realtime -q -k 05c`: 248 lulus, 5 skip, 4 gagal. Baseline `5acf8ec`:
167 lulus, 5 skip, 4 gagal. Selisih +81 = 42 (B) + 38 (A) + 1 (integrasi). Keempat kegagalan identik
dengan baseline dan disebabkan `web/quantlab/dist` tidak ada di lingkungan ini, bukan oleh collector.

## Yang masih terbuka
- **CI:** `phase-05c-r5-1.yml` dan `check_phase_05c_r5_1_evidence.py` dipatok ke kandidat R5.1 dan
  akan gagal untuk branch ini. R5.2 butuh workflow dan pemeriksa evidence sendiri.
- **Downgrade:** kode R5.1 tidak bisa me-replay journal R5.2 (gagal keras). Satu checkout terpatok
  di host pilot tetap wajib (R51-IQA-02).
- **Provider Cloudflare** dan envelope ±100 ms/langkah belum diuji di Windows/W32Time/QPC.
- **Kepadatan tick asli, sizing dari journal demo asli, pilot 2 jam, dan audit independen** belum
  dilakukan. Semuanya butuh mesin Windows/MT5 owner dan otorisasi pilot terpisah.

Tidak ada order, sinyal, atau koneksi broker dalam pekerjaan ini. Pilot tetap NO-GO sampai
prasyarat §8 laporan IQA R5.1 terpenuhi dengan bukti.
