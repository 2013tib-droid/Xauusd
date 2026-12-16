# Progres 8 · Kesiapan pilot diagnostik realtime dua jam

Disusun 15 Des 2026 di laptop owner, kandidat `963f084573564c11e21d97a2a9579061353c1d53`.
Dokumen ini hanya memetakan prasyarat ke bukti yang ada. **Pilot tidak dijalankan, MT5 tidak dibuka,
tidak ada order dan tidak ada sinyal.** Prosedur operasional tetap
[docs/PHASE_05C_PILOT_2JAM_RUNBOOK.md](../../docs/PHASE_05C_PILOT_2JAM_RUNBOOK.md). Dokumen ini tidak
menggantikannya.

## Keputusan: NO-GO

Empat dari sembilan baris belum terpenuhi: izin tertulis pilot (B9/L7), L8 native (**FAIL** 15 Des), penerimaan
B8/B13, dan B22 (offset). Empat baris PASS, satu INFO. Usulan GO/NO-GO ke owner baru diajukan setelah keempatnya lulus.

## 1. Checklist prasyarat

| # | Prasyarat | Sumber aturan | Bukti sekarang | Status |
|---|---|---|---|---|
| 1 | Izin tertulis owner (akun, durasi, budget, abort) | Runbook §1.1, B9/L7 | Belum ada. Paket 8 C menunda pilot | **BLOCKED** |
| 2 | L8 native PASS: 150 ms, 4 slot, recovery, fail-closed | B20/L8, R3-IQA prasyarat 1–2 | Run 15 Des: **FAIL**, DC-IQA-01 3/30 ([laporan](README.md) §3) | **FAIL** |
| 3 | B8/B13 recovery, watermark, liveness, bridge diterima IQA | Fase 6 baris 16 | Kegagalan L8 fail-closed (`SDK_TIMEOUT` + `RECOVERY_SESSION_LOST`, 0 yatim) terbukti native; recovery normal belum lulus | **PENDING INDEPENDENT ACCEPTANCE** |
| 4 | Jam: W32Time sinkron NTP, bukan Local CMOS, offset absolut < 0,1 s | B22, runbook §1.5 | 15 Des: sinkron otomatis baru 20 menit sesudah boot, offset −0,62 → −0,43 s, < 0,1 s tidak tercapai (§2) | **FAIL** |
| 5 | Akun DEMO, trading terkunci | Runbook §1.2 | v1.74 N4: `XMGlobal-MT5 2` tersambung, trading terkunci (terminal + API), server UTC+2 | PASS (14 Des) |
| 6 | Konektivitas broker | Runbook §1.5 | Wi-Fi rumah: login 4,1 s, ping 191–194 ms tanpa putus (v1.75 T5). Wi-Fi kantor GUEST memblokir MT5 dan NTP (v1.50) | PASS di rumah, FAIL di kantor |
| 7 | Satu checkout terpatok (R51-IQA-02) | Runbook §1.3 | Worktree `final-963f084…` bersih dan terpatok | PASS |
| 8 | Host: RAM ≥ 2 GiB, CPU ≤ 25%, charger, sleep dicegah | Preflight | Preflight lulus 21:50 dan 23:00 sesudah browser ditutup (RAM 2,40–2,88 GiB, CPU 16–17%). Baterai 0% tidak menyimpan muatan (listrik padam = laptop mati) | PASS, dengan risiko baterai |
| 9 | Batasan terbuka diketahui: R51-IQA-03, containment Linux (tidak berlaku di Windows) | Runbook §1.4 | Tercatat. Tidak memblokir pilot diagnostik, harus disebut di izin | INFO |

## 2. Temuan jam yang mengubah prosedur pilot

Sesudah restart 20:57:12 WIB, W32Time (Automatic Delayed) baru aktif 20:59:59. Sumber tetap
`Local CMOS Clock` lebih dari 10 menit, dengan selisih tetap −0,63…−0,65 s, padahal UDP 123 terjangkau
(stripchart berhasil). Registry: `ResolvePeerBackoffMinutes=15`, `MaxPos/NegPhaseCorrection=54000`.
Hipotesis: resolusi peer gagal karena layanan mulai sebelum jaringan siap, lalu menunggu backoff 15 menit.
Pemantauan: sinkron otomatis 21:17:19 (±17 menit sesudah layanan aktif, cocok dengan backoff 15 menit), lalu
koreksi bertahap ±0,0044 s/menit. Rincian di [laporan eksekusi](README.md) §2.

Akibatnya bagi pilot, peluncur pilot **wajib menunggu** `w32tm /query /status` menunjukkan sumber NTP dan
`Last Successful Sync Time` sesudah boot sebelum `--trusted-utc` diambil. Jangan menjalankan pilot pada
10–20 menit pertama sesudah boot. Resync manual tidak dipakai sebagai jalan pintas, karena B22 menguji
sinkron otomatis.

## 3. Konfigurasi collector (dari runbook, diverifikasi terhadap `--help` di R5.3)

```text
& $py -m xauusd.realtime.market_data.tick_capture mt5-batch `
    --db $journal --symbol $symbol --environment "DEMO LIVE" `
    --min-free-mib 700 --journal-budget-mib 350 2> $log
```

Flag lain default: `--poll-seconds 1.0`, `--reattest-seconds 300`, provider UTC default.

`--environment LIVE` dikecualikan oleh prosedur. `--reconcile-bid` tidak dipakai sampai smoke test
native bar lulus (R3-IQA prasyarat 3).

## 4. Estimasi volume penyimpanan

Angka SINTETIS (R5.3 §3, belum ada pengukuran tick GOLD asli):

| Kepadatan | Proyeksi 2 jam | Proyeksi 24 jam | Rekomendasi budget / min-free 2 jam |
|---:|---:|---:|---|
| 1 tick/s | 13,8 MiB | 166 MiB | 189 / 378 MiB |
| 4 tick/s | 25,7 MiB | 308 MiB | 213 / 426 MiB |
| 10 tick/s | 48,6 MiB | 583 MiB | 260 / 520 MiB |

Runbook memakai 350/700 MiB, di atas semua rekomendasi sintetis. Disk C: bebas 150 GiB (15 Des).
Kepadatan asli diukur sesudah pilot dengan `tick_density` (runbook §5.1).

## 5. Start, stop, emergency stop

- **Start:** runbook §3, sesudah checklist §1 lengkap. Maksimum dua jam, tanpa restart otomatis.
- **Stop normal:** Ctrl+C satu kali di jendela collector. Tunggu `collector_stopped`.
- **Emergency stop:** bila Ctrl+C tidak berhenti dalam 60 s, itu kondisi abort. Hentikan paksa hanya PID
  collector yang tercatat (`Stop-Process -Id <pid>`). Worker ikut mati lewat Job Object kill-on-close
  (R3-IQA prasyarat 1). Periksa 0 worker yatim.
- **Abort:** tujuh kriteria runbook §4. Sesudah abort, jangan hapus journal, `-wal`, `-shm` atau log, dan
  jangan ulang pilot di sesi yang sama.

## 6. Recovery dan integritas journal

- `tick_density` membuka journal baca-saja (`mode=ro`) dan gagal tertutup bila `integrity_check` gagal.
- Replay (runbook §5.3): exit 0 berarti state rekonstruksi sama dengan sumber.
- Journal karantina: `journal_rebuild` ke berkas baru, tanpa menimpa (C4, Q8 ACCEPTED WITH FINDINGS).
  Label `TERCADANG` bukan dasar penghapusan.
- Hash SHA-256 journal dan log dicatat owner sebagai bukti asal.

## 7. Format laporan penerimaan pilot

Mengikuti runbook §7, ditambah kolom penilaian:

| Bagian | Isi | Kriteria terima |
|---|---|---|
| Identitas | SHA, akun demo (tersamar), server, waktu mulai/selesai UTC | SHA = SHA yang diizinkan |
| Jam | `w32tm` sebelum/sesudah, offset, sumber | NTP, \|offset\| < 0,1 s |
| Jalannya run | exit collector, cara berhenti, alasan abort | berhenti bersih atau abort sesuai §4 |
| Integritas | `tick_density` exit, replay exit, hash journal | exit 0, hash tercatat |
| Kepadatan | tick/s median/p95/max, celah terpanjang, MiB/2 jam | dilaporkan apa adanya |
| Recovery | restart worker, `SDK_TIMEOUT`, `RECOVERY_SESSION_LOST`, worker yatim | 0 yatim. Kegagalan harus fail-closed |
| Keselamatan | tidak ada order, tidak ada sinyal, trading terkunci | wajib |
| Verdict | PASS / FAIL / ABORTED + reviewer independen | tidak dinilai penulis sendiri |

## 8. Keputusan owner yang dibutuhkan

1. Izin tertulis pilot sesuai runbook §1.1, sesudah L8 PASS diterima IQA.
2. EDR-L8-05: kontrak 150 ms di bawah kontensi CPU (amplop operasi sebagai syarat preflight).
3. Durabilitas rename NTFS (N-C9) bila journal pilot ikut dicadangkan ke Drive.
