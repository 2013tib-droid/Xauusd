# Draf tiket ke penyedia Helipod · inisialisasi jam guest KVM

**DRAF, belum dikirim.** Owner memutuskan apakah dan kapan tiket dikirim. Isi `<…>` hanya di kanal privat penyedia. Jangan menyalin identitas layanan, IP, nama host atau log mentah ke repositori. Tiket ini **meminta informasi**, bukan perubahan. Penyebab fisik belum terbukti dan tidak boleh disajikan sebagai fakta. Konteks ada di [PEMULIHAN_JAM_B22D.md](PEMULIHAN_JAM_B22D.md) dan [B22D_BLOCKER_20261222.md](B22D_BLOCKER_20261222.md).

---

**Subjek:** Permintaan informasi — jam guest Windows Server 2022 (KVM) setelah reboot, 21 Des 2026 11:30–11:40 UTC

**Layanan:** `<ID layanan / VM>` · Windows Server 2022 Datacenter build 20348, 2 vCPU, KVM/VirtIO · zona guest UTC+8

Halo tim Helipod,

Kami memantau akurasi jam VM di atas terhadap beberapa server NTP. Setelah satu reboot terjadwal, jam guest berselisih sekitar satu detik terhadap acuan, lalu pulih bertahap dalam beberapa menit. Kami belum tahu penyebabnya. Kami meminta data dari sisi platform untuk mempersempit kemungkinan. Mohon **jangan mengubah, me-reboot, memigrasi atau menyinkronkan VM** sebagai tanggapan atas tiket ini tanpa persetujuan tertulis dari kami.

**Yang kami amati dari dalam guest (UTC):**

| Waktu | Pengamatan |
|---|---|
| sebelum 11:30 | Selisih terhadap NTP terkonfigurasi di bawah 1 ms. |
| 11:30:00.489 | Reboot terjadwal mulai dari dalam guest. |
| 11:31:15.835 | Windows mencatat boot (Kernel-General 12). |
| ≈11:31:43–11:33:20 | Layanan waktu Windows memakai jam lokal sambil menunggu sumber NTP. |
| ≈11:31:45 | Dua acuan publik yang berbeda sama-sama menunjukkan selisih ≈ +0,978 s (beda antarkeduanya ≈0,5 ms). |
| ≈11:33:20 | Sumber NTP diterima. Sampel pertama sesudahnya masih +0,979 s. Event koreksi Windows menunjukkan koreksi bertahap ≈0,998 s. |
| ≈11:38 | Selisih sudah di bawah 0,1 s. |

Kesamaan dua acuan independen membuat kami menduga jam guest memang sudah berselisih saat boot, bukan hanya masalah jalur ke satu server. Ini masih dugaan. Penyebab di sisi RTC virtual, node, agen tamu, jeda VM atau jaringan belum terbukti.

**Pertanyaan:**

1. Konfigurasi jam VM ini: mode offset RTC (UTC, waktu lokal atau variabel), timer yang disajikan (RTC dan tick policy, HPET, PIT, kvmclock), serta enlightenment Hyper-V terkait waktu bila ada.
2. Status sinkronisasi waktu node yang menjalankan VM pada 21 Des 11:25–11:40 UTC: sumber, offset terhadap UTC dan ketidakpastiannya.
3. Nilai jam yang diberikan ke guest saat boot itu dibanding UTC node, bila dapat direkonstruksi.
4. Apakah agen tamu (misalnya QEMU guest agent) atau otomasi penyedia menyetel waktu guest saat boot atau terjadwal, dan apakah ada tindakan seperti itu pada jendela tersebut.
5. Peristiwa platform pada jendela itu: pause/resume, migrasi langsung, snapshot, restart oleh hypervisor, atau antrean/steal time vCPU yang tinggi.
6. Apakah server NTP internal yang dikonfigurasi pada image dikelola penyedia, dan berapa stratum serta statusnya pada jendela itu.
7. Apakah perilaku ini dikenal untuk image atau node tersebut, dan apakah ada rekomendasi resmi untuk guest Windows. Bila ada perubahan yang disarankan, mohon jelaskan apakah dapat dibalik, bukti sebelum/sesudah yang tersedia, serta apakah VM perlu dipindah atau di-reboot.

Bila sebagian data tidak tersedia atau sudah lewat retensi, mohon sebutkan secara eksplisit. Jawaban "tidak tersedia" lebih membantu daripada perkiraan.

Terima kasih,
`<nama owner>`

---

## Catatan untuk owner sebelum mengirim

- Angka di tabel berasal dari [laporan operator #194](https://github.com/2013tib-droid/Xauusd/pull/194#issuecomment-7911204359) dan laporan VPS 22 Des 09.06 WIB. Nilai ≈0,998 s dari Event 262 belum pasti berasal dari jendela boot. Query yang dipakai mungkin terkena cacat zona waktu ([B22D_BLOCKER §4](B22D_BLOCKER_20261222.md#4-tugas-2--cacat-zona-waktu-pada-3-runbook-197)). Hapus baris itu bila operator belum mengonfirmasi UTC event-nya.
- Lampiran, bila diminta penyedia, disiapkan dari salinan privat tersanitasi, bukan dari repositori.
- Jawaban penyedia tidak mengizinkan perubahan host. Perubahan node/image atau usulan perbaikan mengikuti keputusan 1–4 di [§6 PEMULIHAN_JAM_B22D](PEMULIHAN_JAM_B22D.md#6-rollback-dan-keputusan-owner) dan membutuhkan kualifikasi ulang bila kesetaraan host berubah.
