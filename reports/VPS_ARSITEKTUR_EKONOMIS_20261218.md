# Opsi arsitektur ekonomis pengganti VPS · ronde 5 · 18 Desember 2026 · NO-GO

Konteks: host sekarang gagal S02 (2 CPU logis) dan S03 (tanpa D:), dan deployment resmi dihentikan
([laporan §11.3](DELIVERY_VPS_DEPLOY_20261218.md)). Dokumen ini menjawab satu pertanyaan: **berapa biaya bulanan
terendah yang tetap lolos semua gate tanpa melonggarkannya?** Tidak ada yang dibeli. Benchmark hardware tidak
diulang. Semua harga di bawah **indikatif dan belum terverifikasi**: diambil dari halaman pihak ketiga
(Desember 2026) yang angkanya saling berbeda. Owner wajib mengecek harga resmi sebelum memutuskan. Kurs asumsi
EUR 1 ≈ USD 1,10.

## 1. Syarat yang tidak berubah

| Syarat | Asal | Akibat bagi pilihan host |
|---|---|---|
| S01 Windows Server build 20348/26100 x64 | deploy | collector MT5 butuh Windows. Linux/ARM tidak bisa menjadi host collector |
| S02 ≥ 4 CPU logis **non-burstable**, ≥ 7,5 GiB | deploy + §11.3 | skrip hanya menghitung CPU. Sifat dedicated harus dijamin jenis instans, lalu dibuktikan L8 |
| S03 C: ≥ 40 GiB bebas, D: ≥ 100 GiB NTFS bebas (128 disarankan) | deploy + model staging 7+7 hari (§10.5) | eviction mati, jadi Drive tidak mengurangi kebutuhan D: |
| L8: deadline 150 ms, idle 1c 0/30 gagal | runbook L8 | vCPU shared berisiko mengulang VPS-L8-01 (jeda hypervisor 218–331 ms) |
| B22/V1b ≥ 24 jam + reboot, V0–V8, B7 restore lintas host | checklist | berlaku di host baru apa pun |

## 2. Pemisahan komponen: mana yang bisa dipindah

| Komponen | Butuh host qualified? | Lokasi termurah yang tetap patuh | Biaya | Feasible tanpa ubah gate? |
|---|---|---|---|---|
| **Collector** (MT5 + SDK worker + generator M5/M15) | **ya**: semua gate S01–S03, L8, B22 melekat padanya | satu host Windows dedicated | inti biaya | — (wajib ada) |
| **Storage arsip / custody** | tidak, tetapi staging lokal tetap D: ≥ 100 GiB | Google Drive (protokol low-storage yang sudah ada) | USD 0 bila kuota cukup; 2 TB ± USD 9,99 | **ya**, sebagai arsip. **Tidak** mengurangi D: |
| **Research engine** | tidak | laptop owner, atau mesin sewa per jam saat riset diizinkan | USD 0 sekarang (historical backtest dilarang) | **ya**. Di Linux/ARM perlu lock terpisah dan validasi ulang |
| **Dashboard riset/progres** | tidak | GitHub Pages (`pages.yml`, statis) | USD 0 | **ya**, sudah berjalan |
| **Dashboard realtime** | ikut collector (membaca SQLite lokal, read-only) | host collector | termasuk | ya bila tetap kolokasi. Memindahkannya butuh validasi (RESOURCE_IMPLEMENTATION §Profil) |

Kesimpulan pemisahan: penghematan nyata hanya dari **riset dan dashboard statis**, yang sekarang pun tidak
memakan biaya VPS. Biaya didominasi oleh satu host collector yang lolos gate. Menurunkan spesifikasi collector
(mis. 2 vCPU) atau D: (mis. dengan eviction) **mengubah gate**. Itu hanya boleh lewat protokol kuota proses
di [RESOURCE_IMPLEMENTATION](RESOURCE_IMPLEMENTATION.md) (belum dijalankan) dan persetujuan owner.

## 3. Kandidat host collector

| Opsi | Spesifikasi | S02 | S03 | Biaya/bulan (indikatif) | Catatan |
|---|---|---|---|---|---|
| **D. Contabo Cloud VDS S, Singapura** + lisensi Windows | 6 core virtual = 3 core fisik **dedicated** (AMD EPYC), 24 GB, 180 GB NVMe | lolos | **bersyarat**: satu disk 180 GB (≈ 167 GiB) dipartisi C ≈ 65 / D ≈ 102 GiB → D: lolos tipis, C: bebas ± 40 GiB (tipis), rekomendasi 128 GiB tidak tercapai | **± USD 55–75**: VDS S €43–54 + Windows €5–10 (+ biaya region USD 1–4) | sumber berbeda soal harga, core dan biaya setup. Owner perlu memastikan apakah D: sebagai partisi pada disk yang sama memenuhi maksud S03 |
| A. Tencent CVM S5/SA5.LARGE8, Singapura | 4 vCPU non-burstable, 8 GB, sistem 80 GB + data 128 GB | lolos | lolos bersih (volume D: terpisah 128 GB) | ± USD 90–110 | dari §11.4, juga belum terverifikasi |
| B. Penyedia sekarang, naik kelas dedicated + disk 128 GB | — | ? | ? | tidak diketahui | cek panel |
| C. AWS c6i.xlarge Windows + gp3 180 GB | 4 vCPU, 8 GB | lolos | lolos | **USD 300,33** (terverifikasi Price List API) | patokan atas |
| Hetzner CCX13 / CCX23 | 2 / 4 vCPU dedicated, 8 / 16 GB | CCX13 gagal; CCX23 lolos | perlu volume tambahan | CCX23 € 73–86 + volume + **lisensi Windows tidak dijual** (BYOL) | harga naik ± 2,7× sejak Juni 2026; tidak lebih murah dari D |
| Vultr Optimized Cloud | dedicated | lolos pada 4 vCPU | volume tambahan | basis ≥ USD 28 (1 vCPU); 4 vCPU + Windows jauh di atas USD 100 | lisensi Windows 4 vCPU ± USD 64 |
| VPS Windows shared 4 vCPU (mis. Contabo Cloud VPS) | shared | lolos hitungan, **gagal sifat non-burstable** | tergantung | ± USD 15–25 | mengulang risiko VPS-L8-01, **ditolak** |
| Oracle Always Free Ampere A1 | ARM Linux | **gagal S01** | — | USD 0 (kuota dilaporkan dipotong Juni 2026) | hanya calon research engine, bukan collector |

## 4. Anggaran USD 10 / 20 / 30 / 50 / 100

| Anggaran/bulan | Yang bisa dibiayai | Feasible secara teknis? | Alasan |
|---|---|---|---|
| **USD 10** | Drive 2 TB atau Drive yang sudah ada; Pages; riset di laptop | **TIDAK** (untuk operasi) | tidak ada host Windows. Cukup untuk arsip dan dashboard statis saja |
| **USD 20** | VPS Windows shared 4 vCPU | **TIDAK** | vCPU shared tidak memenuhi non-burstable; risiko jeda L8 terbukti di host sekarang; disk D: 100 GiB biasanya tidak termasuk |
| **USD 30** | idem + Drive | **TIDAK** | alasan sama. Tidak ada Windows dedicated 4 core di level ini pada sumber yang dicek |
| **USD 50** | Hetzner CCX13 (2 vCPU) atau Contabo VDS S **tanpa** lisensi Windows | **TIDAK** | CCX13 gagal S02. VDS S + Windows ± USD 55–75 (lewat sedikit). Tanpa Windows gagal S01 |
| **USD 100** | **Opsi D** (± USD 55–75) + Drive 2 TB (USD 9,99) dengan sisa untuk biaya region/kurs; atau opsi A (± 90–110) | **YA, bersyarat** | lolos S01/S02. S03 pada opsi D hanya tipis dan perlu konfirmasi partisi; opsi A lolos bersih. L8/B22 tetap harus dibuktikan |

**Biaya minimum yang feasible: ± USD 60–75/bulan (opsi D, indikatif).** Opsi A ± USD 90–110 adalah pilihan
yang lolos S03 tanpa tafsir. Tidak ada konfigurasi ≤ USD 50 yang lolos gate saat ini. Biaya ± USD 70 tetap
± 7 % modal per bulan untuk akun USD 1.000. Fakta ini perlu ditimbang owner terhadap §3.2 TRADING_PLAN.

## 5. Rekomendasi dan validasi sebelum dipakai

1. Owner memilih **D** (paling murah) atau **A** (S03 bersih). Keputusan tertulis K1-R.
2. Sebelum membeli: cek harga resmi Contabo (region Singapura, Windows, bulanan) dan pastikan produk berlabel
   *dedicated cores*. Untuk D, putuskan secara tertulis apakah partisi D: pada disk yang sama diterima untuk S03.
   Kalau tidak, pilih A atau paket VDS dengan disk lebih besar.
3. Sesudah host tersedia: dry-run resmi pertama harus **SESUAI di S01–S03**. Config produksi disalin dari
   template SHA K2 (VPS-CFG-01 kini dicek otomatis: `CONFIG_MISSING_KEYS`).
4. Lalu B22/V1b ≥ 24 jam + reboot, V0–V8, L8 dengan K4 + K5. Hasil L8 yang gagal di host dedicated berarti
   host itu juga tidak layak. Tidak ada pelonggaran 150 ms atau 0/30.
5. Host sekarang: hentikan sewanya sesudah bukti `C:\QuantLab\evidence` dan `reports/vps_deploy_20261218`
   tersalin (sudah di repo), atau pertahankan sebagai host restore kedua untuk V6 bila owner menginginkan.
   Ini keputusan owner, tidak dijalankan di ronde ini.

Perubahan arsitektur apa pun di luar tabel §2 kolom "feasible tanpa ubah gate" memerlukan validasi
dan persetujuan owner.

## Sumber harga (indikatif)

- Hetzner: [webhosting.today, Jun 2026](https://webhosting.today/2026/06/18/hetzners-price-increases-reached-209-the-30-headline-applied-to-a-different-tier/), [trackvps](https://trackvps.com/hetzner-cloud-pricing), [SeekDeploy](https://seekanddeploy.io/tools/hetzner)
- Contabo: [halaman Singapura resmi](https://contabo.com/en-us/dedicated-server-singapore/), [Server Hunter VDS S Singapura](https://www.serverhunter.com/offer/contabo-cloud-vds-s-singapore/), [vpsproviders.net Des 2026](https://vpsproviders.net/provider/contabo/), [lisensi Windows: webhostingguide.net](https://webhostingguide.net/vps/windows-vps/)
- Vultr: [Windows Core resmi](https://www.vultr.com/servers/windowscore/)
- Oracle: [Always Free resmi](https://docs.oracle.com/iaas/Content/FreeTier/resourceref.htm), [InfoQ Jul 2026](https://infoq.com/news/2026/07/oracle-cloud-free-tier-limits/)
- Google One: [paket resmi](https://one.google.com/about/plans?hl=en_SG)
- AWS dan Tencent: [laporan §11.4](DELIVERY_VPS_DEPLOY_20261218.md)
