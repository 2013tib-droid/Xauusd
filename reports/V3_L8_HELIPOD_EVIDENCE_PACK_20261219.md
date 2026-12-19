# Paket analisis bukti V3/L8 Helipod — 19 Desember 2026

**PREPARED / NO-GO.** Tidak ada host di sesi reviewer ini; tidak menjalankan L8. K2 = 44b41c81c2172cb1db05a3d9117e4f86cee7ca30; K4 = OWN-20261219-K4 dan K5 diterima untuk SHA itu. #160 menambah alat analisis pada 0a66ecb83ce366e1895139c7f0a90d475976974a (head 451099a739de1654716ed600dfe130968a212e3b, enam workflow CI teramati sukses). Pisahkan alat dari worktree K2. Dasar: [V0–V8](../deployment/vps/docs/ACCEPTANCE_CHECKLIST.md), [native runbook](../docs/L8_NATIVE_ACCEPTANCE_RUNBOOK.md), [pilot](../docs/PHASE_05C_PILOT_2JAM_RUNBOOK.md). Ambang tetap.

## A. Checklist operator sebelum V3 (bukan perintah bertindak saat ini)

- [ ] Owner setujui -Apply terpisah setelah dry-run. Pasca-Apply + S14, dry-run ulang exit 0; S01–S15 SESUAI, S02 >=2 CPU logis / RAM >=7,5 GiB, volume NTFS C: >=42 GiB (keputusan #164; konfirmasi integrasi, konfigurasi produksi di luar worktree) dan sistem >=40 GiB, S03b 35/25/20; Collector.Enabled dan Mt5.AutoStart false, tidak ada mandat aktif.
- [ ] V0b current.json sama dengan SHA K2 lengkap, detached worktree bersih, venv S13 Python 3.12.10 AMD64, pip check, Node S10b. V0c tidak ada credential laptop yang disalin; bukti owner. Tidak menyalin alat #160 ke worktree K2.
- [ ] Satu seri B22 asli 300 detik >=24 jam, semua sinkron, max |offset| <0,1 s, >=1 reboot di dalam seri, tidak ada resync manual; gap <=600 s untuk AUTO-PASS. Jangan memakai CSV crosscheck menggantikan seri utama. V1a NTP dan |offset| <=0,1 s. Gunakan Test-QuantLabVpsAcceptance.ps1 dari checkout yang direview, dengan -ClockCsv menunjuk CSV asli; simpan snapshot dan manifest berdampingan. Jika V0–V2 belum lengkap, tidak ada V3 resmi menurut acceptance checklist; cek/diagnosis sementara bukan gate closure dan tidak dijadikan PASS retrospektif.
- [ ] Buka satu konsol sebelum run, tutup VS Code/IDE, Claude, Codex/agent, Chrome/Edge/peramban lain, MT5, Python/pytest lain kecuali proses seri jam yang memang diwajibkan; operator dan agen tidak bekerja di VPS selama run. Periksa tidak ada proses terlarang. Jangan disconnect/reconnect/connect RDP, logoff, boot, atau menjalankan instalasi/scan manual selama run. Hindari jendela Windows Update/Defender terjadwal; jangan mematikan Defender/firewall. Jangan ubah prioritas L8. Simpan waktu UTC dan event RDP/host terbatas untuk IQA.
- [ ] V2 preflight resmi exit 0: CPU rata-rata <=25%, RAM bebas >=2 GiB, C: >=40 GiB, jam NTP bukan CMOS, HTTPS Date <=2 detik, UDP 123 terjangkau, power Online, MT5 tertutup, SHA/venv benar. Gunakan default; dilarang override MinDiskGiB/MaxCpu/dll. Gate daya Unknown tetap gagal DEP-C-01. Catat semua kegagalan, stop; jangan mencoba berulang sampai hijau.
- [ ] Persiapkan basis kontrol 060ab84 pada worktree/venv Python 3.12.10 terpisah dengan paket setara, urutan 10 kontrol berselang-seling dengan kandidat dipatok sebelum eksekusi (lihat runbook v1.47 dan run_ab.ps1); >=1 dari 10 harus gagal. Jangan menyebut kontrol terpisah sesudah kandidat sebagai berselang-seling; bila wrapper standar tidak menjalankan kontrol secara interleaved, operator harus menggunakan prosedur A/B resmi, mencatat urutan/waktu dan tidak mengimprovisasi.
- [ ] Referensi review P1-01/02 (#115), #120/DC-IQA-01, EDR-L8-01, K4/K5 benar; audit semua bukti dan ruang output privat. Jalankan sekali sesuai checklist; jangan meneruskan hingga gate yang diwajibkan terpenuhi. Batas 150 ms, 0/30 tetap. Catat kegagalan walaupun terjadi saat kontaminasi; tidak mengulang sesi untuk memilih hasil.

Perintah V3 kanonik (hanya operator setelah semua prasyarat):

~~~powershell
$c = Import-PowerShellDataFile C:\QuantLab\config\vps.config.psd1
$k2 = '44b41c81c2172cb1db05a3d9117e4f86cee7ca30'
if ($c.Candidate.Sha -ne $k2) { throw 'K2 berbeda' }
$short = $k2.Substring(0,12)
Set-Location (Join-Path $c.Paths.Worktrees $short)
if ((git rev-parse HEAD) -ne $k2 -or (git status --porcelain)) { throw 'SHA/worktree tidak sah' }
$reviewRef = Read-Host 'Referensi review P1-01/02 dan #120/DC-IQA-01 yang nyata'
$edrRef = Read-Host 'Referensi EDR-L8-01, OWN-20261219-K4 dan K5 yang nyata'
if (-not $reviewRef -or -not $edrRef) { throw 'Referensi belum lengkap' }
powershell -NoProfile -ExecutionPolicy Bypass -File tools\owner\l8_tanpa_agen.ps1 -Sha $k2 -Venv (Join-Path $c.Paths.Venvs $short) -Node $c.Node.InstallDir -ReviewRef $reviewRef -EdrL8Ref $edrRef
$LASTEXITCODE
~~~

Tidak menggunakan -TanpaBeban/-TanpaSuitePenuh atau -Ulang selain 30. Perintah wrapper tidak sendirinya membuktikan interleaving kontrol: lampirkan bukti prosedur A/B. Jangan menyalakan agent untuk memantau. Periksa output setelah selesai.

## B. Paket bukti (masih privat)

| Artefak | Kegunaan |
|---|---|
| vps-acceptance-* + manifest .SHA256SUMS di samping folder | ringkasan.txt V0a/V0b/V1a/V1b/V2; deploy-plan.txt; clock-series.csv; preflight.txt |
| l8run_* + SHA256SUMS.txt | pembungkus.txt, preflight, stdout, pip freeze, proses terlarang dan referensi review/owner |
| l8_* + SHA256SUMS.txt | seluruh XML/log 1a, 1b, 1c, L1/L2, ringkasan, daftar PID/yatim, waktu CPU/RAM |
| wnat_* + manifest | suite penuh langkah 3, exit, JUnit, jumlah tests/skip/error dan artefak build dist |
| kontrol 060ab84 | SHA/venv, masing-masing 10 log/JUnit, urutan A/B 30 kandidat, event/UTC, >=1 gagal |
| clock-series asli + log service/boot/resync, bukti event RDP | asal seri, gap, reboot, no manual resync, tidak ada reconnect |
| metadata owner | host ID tersamar, identitas OS/build, CPU shared, ruang C awal/akhir, referensi persetujuan, waktu UTC, hash manifest via kanal terpisah |

Jangan hapus/ganti file, jangan rename untuk menyeragamkan hasil, jangan menambah file ke folder bukti setelah manifest. Salin read-only ke folder reviewer yang diizinkan. Hash manifest dari kanal terpisah, cocokkan setiap nama/file; simpan keluaran analisis di folder terpisah. Tidak commit rahasia atau data pasar.

## C. Analisis offline dengan alat #160

Gunakan checkout alat yang dipatok ke merge #160 di atas atau revisi ter-review yang memuat --vps, bukan checkout K2; catat SHA alat dan SHA kandidat. Python 3.12.10 dari venv S13 bila di host operator, atau interpreter lokal reviewer untuk analisis stdlib tanpa broker. Jangan sentuh host untuk analisis cloud. Semua path adalah folder salinan bukti yang sama satu run.

~~~powershell
$toolsRoot = Read-Host 'Root checkout alat terpisah (SHA #160)'
$auto = Read-Host 'Folder absolut vps-acceptance-*'
$wrap = Read-Host 'Folder absolut l8run_*'
$run = Read-Host 'Folder absolut l8_*'
$out = Read-Host 'Folder output baru, DI LUAR semua folder bukti'
$python = Read-Host 'Path absolut interpreter Python 3.12.10'
$k2 = '44b41c81c2172cb1db05a3d9117e4f86cee7ca30'
git -C $toolsRoot rev-parse HEAD
if (Test-Path $out) { throw 'Folder output sudah ada' }
New-Item -ItemType Directory $out | Out-Null
& $python (Join-Path $toolsRoot 'tools\owner\nilai_bukti_l8.py') $run --pembungkus $wrap --vps $auto --sha $k2 --json (Join-Path $out 'penilaian.json') 2>&1 | Tee-Object (Join-Path $out 'penilaian.txt')
$exit = $LASTEXITCODE
"Exit penilai=$exit"
~~~

Mode --vps memeriksa empat berkas snapshot nonkosong dengan hash manifest, AUTO-PASS V0a/V0b/V1a/V1b/V2, SHA V0b, head=sha_diminta=K2 dan bersih=True metadata pembungkus; assess menghitung JUnit, sebagian konsistensi ringkasan, hash, orphans dan kegagalan fail-closed. Exit 0 KANDIDAT_LULUS_MENUNGGU_IQA; 1 GAGAL; 2 TIDAK_DAPAT_DINILAI / parser menolak input. Tidak ada PASS resmi dari alat.

Batas alat yang wajib ditutup reviewer secara manual (tidak mengubah alat): V1b asal CSV/reboot/no resync dan hash manifest independen; V0c; wrapper provenance/semua event RDP; kontrol 10x berselang-seling; L1/L2 wajib ada walaupun assessor hanya memeriksa bila ditemukan XML; suite penuh langkah 3 berada di folder lain dan tidak dinilai assessor; periksa benar-benar ada test case executed (bukan sekadar JUnit tests>0 dengan skip), tidak ada SDK_TIMEOUT di 1c, jumlah run tepat 30, tidak ada tag duplikat/tambahan. V4 butuh korelasi timeout dan session-lost pada setiap run gagal (termasuk phase, recovery watermark, liveness, bridge dan stop, 0 orphan); kecocokan substring saja bukan bukti lengkap. Bila alat 0 tetapi salah satu persyaratan manual gagal, laporkan FAIL atau NOT EVALUABLE sesuai bukti, bukan PASS.

## D. Format laporan dari raw evidence (isi angka, jangan centang sebelum bukti)

| Butir | Hasil aktual | Gate / disposisi | Path/hash bukti |
|---|---|---|---|
| Identitas | host, UTC, Windows, SHA K2, SHA alat, lock | match / bersih | |
| V0a/b/c | exit, current, grant baru/no copied secret | V0a/b AUTO; V0c manual | |
| V1a/B22 | sumber, offset saat itu | <=0,1 s | |
| V1b/B22 | durasi, n sampel, gap max, boot, offset max, resync | >=24h, semua sync, <0,1 s, reboot, tanpa resync manual; gap <=600s untuk AUTO | |
| V2 | CPU%, RAM, C free, power, NTP, HTTPS, MT5, exit | 25%, 2 GiB, 40 GiB, resmi exit 0 | |
| V3 1a | executed/fail/skip, orphan | seluruhnya lulus, 0 yatim | |
| V3 1b | hasil 3 run, orphan | 3/3 lulus | |
| V3 1c | 30 ID, fail/30, SDK_TIMEOUT, elapsed_ns & phase, CPU/RAM, orphan | 0/30 gagal, 0 SDK_TIMEOUT, 150 ms | |
| V3 kontrol | 10 ID+urutan/UTC, fail/10 | >=1/10 gagal, berselang-seling | |
| L1/L2 | 5+5, lulus/gagal, timeout/lost, orphan | setiap gagal aman, nol yatim; availability karakterisasi | |
| V3 langkah 3 | suite lengkap, tests/pass/skip/error, exit, dist | hijau penuh | |
| V4 / B8/B13 | tiap timeout, deadline phase, recovery, stop, orphan; penerimaan IQA | gagal aman + bukti recovery normal | |
| PF-02 | proses awal/akhir, reconnect RDP/event, hash | bersih, tidak terkontaminasi | |
| Analyzer | exit, verdict JSON/txt | 0 hanya kandidat | |

Isi ringkasan: V3 = PASS-candidate / FAIL / NOT EVALUABLE; V4 = PASS-candidate / FAIL / NOT EVALUABLE; B22 = PASS-candidate / FAIL / NOT EVALUABLE; V1b AUTO tidak sama dengan B22 formal. FAIL bila ada pelanggaran gate yang terukur; NOT EVALUABLE untuk bukti hilang/kontradiktif/kontaminasi tanpa klaim lulus. Catat semua kegagalan terukur walau bukti lain kurang. PASS resmi hanya setelah review independen dan keputusan owner eksplisit atas L8/B8/B13/B22 (EDR-L8-05), jangan tutup blocker di laporan operator. Jika gagal: simpan semua bukti, tidak rerun, tidak menurunkan batas, diskusikan penyebab/kapasitas dengan owner. Pilot/historical/holdout/trading tetap NO-GO.