# Progres 8 — runbook pendamping pilot diagnostik DEMO di Helipod C: (menunggu izin)

**NO-GO.** Dokumen persiapan saja; tidak mengizinkan koneksi, collector, pilot, order, sinyal, historical backtest, holdout, trading atau upload. Tidak mengubah gate, K2 lama (44b41c81c2172cb1db05a3d9117e4f86cee7ca30), Master Log, progres.html atau konfigurasi. Dasar [runbook pilot dua jam](../docs/PHASE_05C_PILOT_2JAM_RUNBOOK.md), [checklist V0–V8](../deployment/vps/docs/ACCEPTANCE_CHECKLIST.md), [rollback](../deployment/vps/docs/ROLLBACK_DECOMMISSION.md), [kesiapan 15 Des](native_delivery_20261215/KESIAPAN_PROGRES_8_PILOT.md). Runbook kanonik tetap berlaku; ini adaptasi path/resource untuk Helipod, bukan perubahan aturan. Pilot adalah diagnostik tick read-only, bukan demo trading EA/sinyal.

## 1. Go/no-go (semua bukti wajib pada host ini)

| Prasyarat | Bukti minimum | Status saat penyusunan |
|---|---|---|
| L8/B20 + DC-IQA-01 | V3 150 ms, 0/30, kontrol >=1/10 gagal, full suite, review IQA dan keputusan owner termasuk EDR-L8-05 | PENDING |
| B8/B13 | V4 recovery/bridge/liveness/watermark fail-closed, 0 yatim, penerimaan IQA + owner | PENDING |
| B22 | V1a dan V1b >=24 jam offset <0,1 s + reboot/auto sync tanpa resync, review IQA + owner | PENDING |
| B9/L7 | mandat tertulis pilot privat, tanggal/jendela/durasi/SHA/simbol/path/budget/abort | BELUM ADA |
| Host V0–V2 | Apply disetujui, dry-run pasca-Apply exit 0, kandidat deployment dan venv S13, C aktual >=42 pada S03; preflight L8 >=40 sebelum V3 | verifikasi operator |
| Akun & koneksi V7 | owner login DEMO, izin probe read-only, server/simbol/spec, ping, trade_allowed=false, tradeapi_disabled=true, tidak ada order/posisi; UTC broker benar | belum dibuktikan di VPS |
| Lingkungan | RAM bebas >=2 GiB, CPU <=25% sebelum start, listrik/session stabil, jam NTP offset <0,1 s, kedua HTTPS Date provider dapat dijangkau | verifikasi operator |

K4/K5 bukan izin pilot atau koneksi broker. V5/V6 backup, upload, eviction, restore/removal tetap tunduk izin terpisah; tidak dilakukan di sini. Jika canonical runbook/owner mewajibkan gate lain, tidak boleh dilewati. Pastikan host sudah dinilai, bukan hanya CI/simulasi/probe High. Bila satu baris tidak lengkap -> tetap NO-GO, tidak menjalankan command start.

### Tanggung jawab dan bukti privat

Ikuti [handoff C](LAUNCH_ACCELERATION_AF_20261220.md) dahulu. SHA #189 di §2 dan §7 hanya usulan pasca-L8. Tanpa penetapan owner dan disposisi IQA untuk SHA ini, STOP. Jika kandidat berbeda jangan gunakan blok atau formulir ini. Untuk setiap baris [checklist 17 Des §5](DELIVERY_PROGRES7_FINAL_P8_20261217.md) catat pelaksana, UTC, host, SHA, hasil dan rujukan bukti. IQA independen menilai, owner memutuskan dan mencatat alasan. Bukti laptop tidak menggantikan Helipod.

| Butir | Pelaksana dan prosedur | Bukti yang diperiksa |
|---|---|---|
| 4 · B22c | Operator ikuti [runbook B22c](fase6_20261219/RUNBOOK_B22C.md) lalu cek kembali jam sebelum dan sesudah pilot | CSV dan manifest, reboot, pernyataan owner tanpa resync, V1a/b, sumber dan offset, PASS formal |
| 2–3 · V3/V4 | Operator gunakan [runbook L8](../docs/L8_NATIVE_ACCEPTANCE_RUNBOOK.md) pada K2 lama sesuai mandat, IQA nilai juga B8/B13 | SHA alat dan run, checksum, pembungkus tanpa galat pemantau, JUnit, kontrol, empat slot, log recovery dan nol yatim, keputusan EDR-L8-05 dan penerimaan eksplisit kedua gate |
| 7–8 · host | Operator verifikasi V0–V2 pasca-deploy, §2 dan preflight MT5 tertutup, tanpa agen, sleep dicegah. Owner pastikan satu clone sesuai §1.3 kanonik, isolasi worktree lain dari journal | Plan exit 0, current/HEAD/venv, V0c daftar folder dan pernyataan owner, preflight, ACL, C:, RAM, CPU, daya dan V8 reboot/RDP sesuai checklist. Bila isolasi atau syarat satu clone belum pasti, STOP |
| 5–6 · V7 | Owner beri izin probe dan login, operator ulang §3 pada T−30 min dan cek lagi sebelum start | JSON tersamar, ping, dua HTTPS, koneksi, kunci trading, nol order/posisi, spec GOLD referensi 11/14 Des dan UTC+2 musim dingin. Selisih termasuk sufiks perlu disposisi sebelum lanjut |
| 1 dan 9 · B9/L7 | Owner periksa batasan kanonik §1.4, tanda tangani §7 setelah prasyarat, operator cocokkan semua isian sebelum §4 | Persetujuan privat lengkap, referensi keputusan, alarm UTC dan akses stop. V5/V6 tetap jalur terpisah sesuai checklist, tanpa klaim PASS atau pengecualian bila diwajibkan |
| Jalannya sesi | Operator jalankan §4–5 sekali, simpan waktu mulai/akhir, PID, jam, health, free, flags dan exit | Log privat, jumlah batch_committed, retry, timeout, degradasi, restart, alasan stop, nol yatim dan konfirmasi owner tanpa order/sinyal |
| Hasil | Operator §6 dan [format penerimaan §7](native_delivery_20261215/KESIAPAN_PROGRES_8_PILOT.md), IQA review terpisah, owner putuskan | Hash, ukuran, density dan sizing terukur, replay sesuai izin, verdict beralasan dan referensi reviewer |

## 2. Profil C: dan pembatasan storage

- Config produksi (di luar repo) tetap volume tunggal NTFS C:\QuantLab\data; S03 42 GiB sesuai keputusan owner #164 (konfirmasi integrasi); S02 2 CPU hanya floor dan preflight L8 tetap 40. WARN data 35, CRIT data 25, CRIT sistem 20, stop collector 20480 MiB (20 GiB). Tidak menurunkan ambang, tidak menjumlah 42+40. Eviction mati. Jangan pakai budget journal 60 GiB untuk pilot singkat.
- Sesi pilot baru dengan path privat lokal di C:\QuantLab\data\pilot05c\<stamp> yang hanya bisa diakses user layanan/owner yang berizin, Administrators dan SYSTEM, di luar checkout, bukan folder sync. Tidak memakai journal aktif, tidak membuka DB Browser, tidak ada collector kedua. Pertahankan satu checkout/runtime untuk journal pilot (worktree kandidat deployment dan venv S13); checkout tools/control tidak boleh membuka journal atau menjalankan collector.
- Budget pilot 350 MiB (db+wal+shm dan cadangan write 128 MiB), sesuai sizing dua jam sintetis R5.2; min-free 20480 MiB mengikuti floor VPS, bukan 700 MiB dari runbook laptop. StorageLimits.inspect() memeriksa free < min_free + WRITE_RESERVE (128 MiB) dan db+wal+shm+128 > budget: stop aktual cadangan pada 20608 MiB, bukan menunggu 20 GiB. Batas bukan quota filesystem; growth OS/log/replay perlu diukur.
- Admission konservatif model pilot: 20480+350+128=20958 MiB (~20,47 GiB) untuk pilot, **tidak mengganti syarat S03 42 GiB**; sebelum mulai dry-run sehat dan C >=42 sehingga headroom lebih kuat. Ukur C sebelum start/stop dan berkala (>= satu menit via log) + health 5 menit. Bila WARN 35: catat dan hentikan capture baru/escalate sesuai runbook; CRIT 25: emergency stop. Jangan teruskan saat ambang abort/health tercapai atau free <20608. Jangan hapus evidence/data/temp tanpa izin. Angka klaim produksi 8 hari bukan target pilot.
- Pilot maksimum dua jam pada jendela pasar likuid yang ditulis owner, bukan layanan 24/7. Pilih hari pasar buka; akhir pekan dapat menghasilkan DB kosong, bukan keberhasilan produksi. Tidak menjadwalkan restart. Collector.Enabled=false, Mt5.AutoStart=false, scheduled Collector task disabled; tidak membuat mandat collector otomatis. Gunakan jalur manual diagnostik kanonik; jangan jalankan wrapper layanan atau dashboard/EA. Bila terdapat latch HALT aktif, jangan bypass dengan manual CLI: stop sampai owner menerima penanganan.

### Pemeriksaan offline sebelum izin start (operator, tidak membuka broker)

~~~powershell
$c = Import-PowerShellDataFile C:\QuantLab\config\vps.config.psd1
$sha = 'e120a91f73011d4dcba9078798b8dc88ac9197a1'
if ($c.Candidate.Sha -ne $sha -or $c.Collector.Enabled -or $c.Mt5.AutoStart) { throw 'Config/SHA tidak sah' }
if ($c.Paths.Data -ne 'C:\QuantLab\data' -or $c.Collector.MinFreeMiB -ne 20480 -or $c.Requirements.MinDataFreeGiB -ne 42 -or $c.Requirements.MinSystemFreeGiB -ne 40) { throw 'Profil berbeda; jangan mengubah gate' }
$cur = Get-Content (Join-Path $c.Paths.State 'current.json') -Raw -ErrorAction Stop | ConvertFrom-Json
if ($cur.sha -ne $sha -or (Test-Path (Join-Path $c.Paths.State 'mandat-collector.json'))) { throw 'Current/mandat' }
if (Test-Path (Join-Path $c.Paths.State 'HALT')) { throw 'HALT aktif' }
$wt = Join-Path $c.Paths.Worktrees $sha.Substring(0,12)
$py = Join-Path (Join-Path $c.Paths.Venvs $sha.Substring(0,12)) 'Scripts\python.exe'
if ($cur.worktree -ne $wt -or (Join-Path $cur.venv 'Scripts\python.exe') -ne $py) { throw 'Path runtime' }
Set-Location $wt -ErrorAction Stop
$head = git rev-parse HEAD
if ($LASTEXITCODE -ne 0 -or $head -ne $sha) { throw 'SHA' }
git symbolic-ref -q HEAD
if ($LASTEXITCODE -ne 1) { throw 'Harus detached' }
$dirty = git status --porcelain
if ($LASTEXITCODE -ne 0 -or $dirty) { throw 'Worktree tidak sah' }
& $py -c "import sys, platform, importlib.metadata as m; print(sys.version.split()[0], platform.machine(), m.version('MetaTrader5'))"
& $py -m pip check
if ($LASTEXITCODE -ne 0) { throw 'pip check gagal' }
& $py -m xauusd.realtime.market_data.tick_capture mt5-batch --help
& $py -m xauusd.realtime.market_data.tick_density --help
& $py -m xauusd.realtime.market_data.tick_capture sizing --bytes-per-poll 13813 --hours 2
$freeMiB = (Get-PSDrive C).Free / 1MB
if ($freeMiB -lt (42*1024) -or $freeMiB -lt 20958) { throw 'Ruang belum memenuhi gate' }
~~~

Pastikan Python 3.12.10 AMD64, MetaTrader5 5.0.6231 sesuai lock/runbook; jangan pip install/upgrade spontan. Offline sizing harus menghasilkan baseline 350/700/1178; min-free pilot C sengaja memakai floor VPS 20480, admission 20958 MiB. Cek status scheduled task dan proses tanpa mengubahnya; jika mandat collector ada atau task Collector/MT5Terminal aktif, jangan mulai.

## 3. Checklist koneksi DEMO tanpa order (V7, owner izin read-only tersendiri)

- [ ] Login interaktif owner di satu terminal MT5 khusus demo resmi; tidak menyimpan credential pada config, chat, repo, screenshot atau log. Konfirmasi akun mode DEMO secara UI dan probe read-only V7 (bukan sekadar nama server); akun real/akun salah -> berhenti.
- [ ] Algo Trading OFF; Tools > Options > Expert Advisors: Disable automatic trading via external Python API aktif. Probe hanya metadata terminal/account/symbol yang diperlukan, verifikasi trade_allowed=false, tradeapi_disabled=true, account trade mode DEMO, exact symbol Market Watch (GOLD atau sufiks sesuai bukti) dan spec/UTC server konsisten. Jangan panggil order_send/order_check, tidak menaruh/mengubah/membatalkan order. Pastikan tidak ada order atau posisi di akun yang dikhususkan.
- [ ] Terminal connected=true, ping tercatat, quote age/market session teramati tanpa menyimpan harga; jangan menyimpulkan dari nama server saja. W32Time NTP synced, offset <0,1 s, last successful sync setelah boot; kedua HTTPS Date provider default runbook dapat dijangkau langsung, tanpa TLS interception. Kegagalan/mismatch -> stop, bukan switch akun.
- [ ] Catat UTC, build terminal, broker/simbol tersamar sesuai kebijakan, konektivitas, flags boolean; tidak mencetak nomor akun, login, server identifikatif, harga/tick. Matikan terminal kembali bila belum diizinkan pilot. Tidak menerobos izin V7.
- [ ] Komunikasikan hasil V7 kepada owner; cek ulang flag dan akun tepat sebelum start. V7 sendiri tidak menutup B17 dan bukan izin pilot.

## 4. Start manual (HANYA setelah owner menandatangani dan seluruh §1 lulus)

Operator siapkan folder privat per sesi, ACL seperti di atas, file persetujuan-pilot.txt di dalamnya. Gunakan jendela konsol yang tetap tersedia sampai stop, alarm independen pada batas UTC; catat PID Python collector spesifik dari command line yang merujuk journal baru, parent/child, waktu start. Jangan mengandalkan jadwal/task atau restart otomatis. Perintah di bawah ditahan sampai izin nyata:

~~~powershell
$private = Read-Host 'Folder privat C:\QuantLab\data\pilot05c\<stamp> yang sudah diverifikasi ACL'
$stamp = (Get-Date).ToUniversalTime().ToString("yyyyMMdd'T'HHmmss'Z'")
$journal = Join-Path $private "pilot-$stamp.sqlite3"
$log = Join-Path $private "collector-$stamp.log"
$symbol = Read-Host 'Simbol persis dalam izin dan Market Watch'
if (-not (Test-Path (Join-Path $private 'persetujuan-pilot.txt'))) { throw 'Tidak ada izin tertulis' }
if (Test-Path $journal) { throw 'Journal sudah ada' }
if ((Get-PSDrive C).Free / 1MB -lt (42*1024)) { throw 'S03 tidak terpenuhi' }
(Get-Date).ToUniversalTime().ToString('o') | Out-File (Join-Path $private "mulai-$stamp.txt")
& $py -m xauusd.realtime.market_data.tick_capture mt5-batch --db $journal --symbol $symbol --environment "DEMO LIVE" --min-free-mib 20480 --journal-budget-mib 350 2> $log
"Exit code: $LASTEXITCODE"
~~~

Teks persetujuan harus diperiksa manusia untuk semua kolom, bukan hanya keberadaan file. Gunakan $py dan $wt §2, jangan memilih SHA lain. Folder path harus diverifikasi benar di C:\QuantLab\data, bukan reparse point/cloud. Default poll 1 s, reattest 300 s, dua provider; tanpa --reconcile-bid, tidak menambahkan jalur trading. Di konsol kedua tetapkan $log ke path absolut yang sama lalu pantau dengan `Get-Content $log -Wait -Tail 20`, hanya log (jangan membuka DB). Normal: clock_trust=TRUSTED dan batch_committed, storage reason=None; catat free dan health; alarm maksimum dua jam. Apabila operator kehilangan akses monitoring/stop, hentikan sesi segera bila masih dapat, eskalasi; jangan mulai bila akses stop tidak terjamin.

## 5. Emergency stop dan rollback (tanpa menghapus bukti)

- Normal: saat batas izin tercapai Ctrl+C sekali di konsol collector, tunggu collector_shutdown/collector_stopped dan prompt/exit. Abort langsung bila indikasi trading/order/posisi, salah akun, Algo/Python trading aktif; collector exit fail-closed, CLOCK_*, STORAGE_*, CAPTURE_*, RECOVERY_*, MT5_*, database locked/OperationalError, tidak ada batch_committed 5 menit, worker_exhausted berulang, resource health kritis, sleep/reboot, free <20480+128 MiB, proses kedua/journal dibuka, kehilangan monitoring. WARN ditangani konservatif sesuai §2. Tidak rerun di sesi sama.
- Ctrl+C tidak berhasil dalam 60 s: catat abort dan hentikan paksa **hanya PID manual collector yang cocok command line/path journal serta start time**, bukan seluruh python atau sesi jam. Verifikasi PID belum reuse. Job Object kill-on-close di Windows; periksa worker yatim yang terkait collector dan terminal (IQA-R3-10 belum terbukti); catat jika tidak bersih, eskalasi. Jangan sentuh worker tak terkait.
- Bila perlu hentikan layanan/terminal dan latch HALT dengan prosedur owner, pakai Stop-QuantLabServices.ps1 dari checkout deploy ter-review, dry-run dahulu, lalu -Apply -IncludeTerminal -Latch -Reason "<alasan>" dengan $cfg = 'C:\QuantLab\config\vps.config.psd1'. Script memakai collector.pid.json untuk collector layanan: **bukan** pengganti Ctrl+C/PID manual di atas. Stop darurat tidak mengirim order atau menutup posisi lewat API. Jangan menghapus HALT. Jangan mematikan firewall/Defender atau W32Time.
- Rollback R1: Collector.Enabled/Mt5.AutoStart tetap false, tugas collector disabled, izin sesi selesai/dicabut, latch tetap; bila config/tugas perlu perubahan, hanya owner menyetujui Deploy -Apply -Only S15. R2/R3/R4 hanya menurut rollback kanonik dan persetujuan terpisah; tak ada perubahan K2 di sini. R4 single volume C dapat mengembalikan/menghilangkan data/evidence sekaligus: jangan restore snapshot sebelum custody terverifikasi/otorisasi owner (snapshot bukan backup independen). Tidak hapus raw DB/sidecar/log, tidak eviction, tidak upload. Jika abort, simpan semua sumber, jangan menghapus karantina, jangan restart otomatis.

## 6. Setelah stop: hasil diagnostik, bukan data trading

Konfirmasi nol worker yatim, journal offline; catat file sizes db/wal/shm, hash SHA-256 journal dan log (serta sidecar bila ada), exit dan stop reason. Gunakan pembaca hanya dari SHA pilot, tanpa mengganti journal:

~~~powershell
& $py -m xauusd.realtime.market_data.tick_density --db $journal --json (Join-Path $private "densitas-$stamp.json") --journal-budget-mib 350 --min-free-mib 20480 | Tee-Object (Join-Path $private "densitas-$stamp.txt")
$densityExit = $LASTEXITCODE
if ($densityExit -ne 0) { throw "Density exit $densityExit" }
& $py -m xauusd.realtime.market_data.tick_capture sizing --from-journal $journal --hours 2 | Tee-Object (Join-Path $private "sizing-$stamp.json")
if ($LASTEXITCODE -ne 0) { throw 'Sizing gagal' }
~~~

Density exit 0 harus [DIUKUR DARI JOURNAL], exit 1 fail-closed/karantina, exit 3 kosong (tidak usable). Replay offline hanya jika izin mencakup dan disk memenuhi ruang 2x ukuran sumber db/wal/shm+128 MiB **di atas cadangan 20480 MiB**, dan health aman; output baru, tidak --replace; exit 0 cocok, karantina ditolak. Ini replay integrity journal, bukan historical backtest. Jangan rebuild/evict tanpa izin terpisah; tidak menyentuh marker. Simpan: SHA/host tersamar, waktu UTC, flag no-trade, W32Time sebelum/sesudah, exit, density median/p95/p99/max/celah, storage MiB dan byte/poll, restarts/timeout/lost/orphans, stop, hash, replay bila dilakukan. Kirim hanya agregat tersanitasi sesuai runbook §7; raw DB/tick/harga/sidecar/replay/credentials tidak masuk repo/chat. Review independen dan owner memutuskan PASS/FAIL/ABORTED; bukan kualifikasi feed atau profitabilitas, tidak menentukan strategi/order. Tidak boleh switch real otomatis.

Gunakan `Get-ChildItem -LiteralPath $private -File | Select-Object Name,Length` dan `Get-ChildItem -LiteralPath $private -File | Get-FileHash -Algorithm SHA256` setelah stop. Simpan keluaran di luar folder, ulangi pemeriksaan sumber setelah pembacaan. Untuk replay berizin saja ikuti perintah §5.3 kanonik dengan cadangan Helipod di atas. Tanpa izin catat NOT RUN, jangan klaim durabilitas atau PASS bila bukti wajib belum lengkap.

Operator tandai ABORTED bila pemicu §5 terjadi sebelum akhir normal, tanpa percobaan ulang. IQA tolak PASS untuk exit collector nonzero, kegagalan integritas, journal kosong/sintetis, hash berubah, pelanggaran keselamatan atau bukti kurang. Catat FAIL bila kriteria gagal, tahan keputusan bila belum dapat dinilai. PASS diagnostik hanya sesudah seluruh syarat dan bukti diterima IQA dan owner. Catat nama keduanya, UTC, SHA dan rujukan hasil secara privat.

## 7. Draf izin privat (BELUM DITANDATANGANI, hanya isi sesudah semua gate)

~~~text
Saya, owner XAUUSD QuantLab, mengizinkan SATU pilot diagnostik read-only Phase 05C/Progres 8
pada Helipod, akun DEMO saja. Tidak mengizinkan trading, order, sinyal, backtest, holdout,
upload, eviction, penghapusan data atau restart otomatis.

Tanggal UTC: _______________________
Jendela UTC: ______ sampai ______ (maksimum 2 jam, pasar terbuka)
Host tersamar: _____________________
Broker/akun: _____________________ DEMO (tanpa nomor akun/credential)
Simbol persis Market Watch: _____________________
SHA terpatok: e120a91f73011d4dcba9078798b8dc88ac9197a1
Folder privat NTFS: C:\QuantLab\data\pilot05c\_____________________
Journal budget/min-free MiB: 350 / 20480
L8/V3 ref PASS + IQA/keputusan owner: _____________________
B8/B13 V4 ref PASS + IQA/keputusan owner: _____________________
B22 ref PASS + IQA/keputusan owner: _____________________
V0–V2, V0c, V7 read-only, EDR-L8-05 refs: _____________________
Ref O-8, disposisi IQA atas SHA, V8 dan operator: _____________________
Izin V7 read-only: _____________________
Bukti C >=42, reserve 20 GiB, waktu/ping & no-trade: _____________________

Saya memahami R51-IQA-01/02/03 dan IQA-R3-10 tetap memiliki batasan; satu collector,
tidak ada order atau sinyal, abort ketika salah satu kriteria runbook §4/Helipod terpenuhi,
tidak rerun dalam sesi yang sama, data broker privat, tidak menghapus/unggah sumber,
tidak beralih ke akun real. Replay integrity offline (bukan historical backtest):
[ ] diizinkan dengan ruang dan output baru / [ ] tidak diizinkan.
Izin otomatis berakhir saat batas UTC atau abort, mana dahulu.
Nama/tanda tangan owner: _______________________  UTC: _______________________
~~~

Izin ini bukan izin -Apply, V5/V6, trading atau operasi berkelanjutan. Simpan privat, bukan signed file di GitHub. Sampai seluruh bukti dan tanda tangan tersedia keputusan **NO-GO**.
