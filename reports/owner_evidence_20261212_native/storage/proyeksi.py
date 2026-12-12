"""Proyeksi kebutuhan penyimpanan collector. Laju harian = estimasi historis R5.1 (1,1 GiB/hari),
BUKAN angka terukur sesi ini. Rumus eksplisit agar mudah direview."""
GiB = 1024**3
RATE = 1.1                      # GiB/hari, estimasi R5.1
DISK_FREE = 150.8               # GiB, C: 12 Des 2026 sesudah pembersihan temp sesi ini
DRIVE_FREE = 418_934_025_507 / GiB
WIN_RESERVE = 20.0              # GiB disisakan untuk Windows/update/pagefile (asumsi konservatif)
print(f"C: bebas {DISK_FREE:.1f} GiB; cadangan Windows {WIN_RESERVE:.0f} GiB -> terpakai maks {DISK_FREE-WIN_RESERVE:.1f} GiB")
print(f"Drive bebas {DRIVE_FREE:.1f} GiB (satu akun, bukan backup independen)\n")
print("Hari | Journal mentah | Staging (x1) | Restore scratch | Temp (10%) | Total lokal tanpa eviction | % ruang pakai | Drive arsip | % Drive")
for days in (1, 7, 30, 90, 365):
    raw = RATE * days
    staging = raw                 # salinan partisi sebelum upload terverifikasi (tanpa kompresi: kasus terburuk)
    restore = RATE                # satu hari dipulihkan untuk verifikasi
    temp = 0.1 * (raw + staging)
    local = raw + staging + restore + temp
    usable = DISK_FREE - WIN_RESERVE
    print(f"{days} | {raw:.1f} | {staging:.1f} | {restore:.1f} | {temp:.1f} | {local:.1f} GiB | {100*local/usable:.0f}% | {raw:.1f} GiB | {100*raw/DRIVE_FREE:.1f}%")
usable = DISK_FREE - WIN_RESERVE
print(f"\nTanpa eviction lokal, ruang C: habis pada ±{usable/(RATE*2.2):.0f} hari (raw + staging + 10% temp).")
print(f"Hanya journal mentah (tanpa staging): ±{usable/RATE:.0f} hari. Drive menampung mentah ±{DRIVE_FREE/RATE:.0f} hari.")
print("Eviction lokal (local_eviction_enabled) TIDAK aktif dan butuh backup independen terverifikasi (B7), jadi")
print("horizon tanpa eviction adalah batas nyata saat ini. Kompresi belum diukur pada data tick nyata.")
