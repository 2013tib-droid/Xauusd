"""Rekonsiliasi kapasitas: mengapa 54 hari, bukan 137. Aritmetika saja, tanpa I/O disk.
Masukan sama dengan proyeksi v1.48 (owner_evidence_20261212_native/storage/proyeksi.py) supaya bisa dibandingkan.
Laju 1,1 GiB/hari = estimasi R5.1, BUKAN angka terukur (journal collector nyata masih 0 B)."""
RATE = 1.1            # GiB/hari journal mentah (estimasi R5.1)
DISK_FREE = 150.8     # GiB bebas di C: (12 Des, sesudah sesi siang menghapus basetemp miliknya)
DRIVE_FREE = 390.2    # GiB bebas Google Drive (akun diagnostik)
RESERVE = 20.0        # GiB cadangan Windows/update/pagefile (asumsi konservatif v1.48)
STAGING = 1.0         # salinan staging per byte mentah selama belum ada eviction (duplikasi penuh)
TEMP = 0.10           # file sementara: 10% dari (mentah + staging)
RESTORE = 1.1         # GiB ruang scratch untuk memulihkan 1 hari (sekali, bukan per hari)

daily_full = RATE * (1 + STAGING) * (1 + TEMP)
effective = DISK_FREE - RESERVE
print("1. Komponen")
print(f"   Kapasitas mentah C:           {DISK_FREE:6.1f} GiB")
print(f"   - safety reserve Windows      {RESERVE:6.1f} GiB")
print(f"   = kapasitas efektif           {effective:6.1f} GiB")
print(f"   - restore scratch (sekali)    {RESTORE:6.1f} GiB  -> {effective-RESTORE:.1f} GiB untuk pertumbuhan")
print(f"   Pertumbuhan harian: mentah {RATE} + staging {RATE*STAGING:.2f} (duplikasi) + temp {TEMP:.0%} "
      f"dari keduanya {RATE*(1+STAGING)*TEMP:.2f} = {daily_full:.2f} GiB/hari")
print(f"   Backup independen (S3) dan arsip Drive: remote, 0 GiB lokal tambahan; staging di atas = salinan yang")
print(f"   menunggu upload terverifikasi dan TIDAK boleh dihapus sebelum B7 (karena itu dihitung penuh).\n")

print("2. Mengapa 54, bukan 137")
print(f"   137 hari = {DISK_FREE} / {RATE} = {DISK_FREE/RATE:.1f}  -> seluruh ruang mentah, tanpa reserve, staging, temp")
print(f"    54 hari = ({DISK_FREE} - {RESERVE}) / ({RATE} x 2 x 1,1) = {effective:.1f} / {daily_full:.2f} = {effective/daily_full:.1f}")
print(f"   (dengan restore scratch: {(effective-RESTORE)/daily_full:.1f} hari). Faktor terbesar: staging menggandakan setiap byte")
print(f"   (137 -> {effective/(RATE*(1+TEMP)):.0f} bila staging tidak ada), reserve 20 GiB memotong {DISK_FREE/RATE - effective/RATE:.0f} hari.\n")

print("3. Proyeksi kebutuhan lokal (GiB) per skenario; % = terhadap kapasitas efektif 130,8 GiB")
scen = {
    "A tanpa eviction, staging tertahan (status kini)": lambda d: RATE*d*(1+STAGING)*(1+TEMP) + RESTORE,
    "B staging dilepas sesudah upload Drive terverifikasi (mentah tetap lokal)": lambda d: RATE*d*(1+TEMP) + RATE*(1+TEMP) + RESTORE,
    "C eviction aktif, simpan 14 hari lokal (butuh B7)": lambda d: RATE*min(d, 14)*(1+TEMP) + RATE*(1+TEMP) + RESTORE,
}
print("   Hari | " + " | ".join(scen))
for d in (7, 30, 90, 180, 365):
    cells = []
    for f in scen.values():
        v = f(d); cells.append(f"{v:6.1f} ({100*v/effective:4.0f}%)" + (" PENUH" if v > effective else ""))
    print(f"   {d:4d} | " + " | ".join(cells) + f" | Drive {RATE*d:6.1f} GiB ({100*RATE*d/DRIVE_FREE:.0f}%)")
for name, f in scen.items():
    days = next((d for d in range(1, 5000) if f(d) > effective), None)
    print(f"   Habis: {name}: {'tidak pernah (stabil)' if days is None else f'hari ke-{days}'}")
print(f"   Drive (hanya mentah, tanpa kompresi): habis hari ke-{DRIVE_FREE/RATE:.0f}.\n")

print("4. Kapan kebijakan eviction perlu diterapkan (hari sejak collector mulai menulis; sekarang hari 0)")
for label, runway in (("peringatan: sisa < 30 hari", 30), ("wajib keputusan: sisa < 14 hari", 14), ("henti collector: sisa < 7 hari", 7)):
    d = (effective - RESTORE - runway*daily_full) / daily_full
    print(f"   {label:34s} -> hari ke-{d:.0f} (skenario A)")
print("   B7 (backup independen terverifikasi) harus ESTABLISHED paling lambat saat peringatan (hari ke-24),")
print("   karena eviction tanpa B7 dilarang dan keputusan + uji eviction butuh waktu sebelum batas hari ke-40.")
print("   Sesi ini tidak mengaktifkan eviction (local_eviction_enabled tetap mati) dan tidak menghapus apa pun.")
