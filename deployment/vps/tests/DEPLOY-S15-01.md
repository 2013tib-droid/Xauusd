# Regresi hak logon batch di Helipod

[PR #169](https://github.com/2013tib-droid/Xauusd/pull/169) mencatat penolakan
registrasi Health dengan S4U. S15 ditunda sampai sesudah L8. Tes ini tidak
menjalankan L8 atau mengubah kebijakan Windows.

Dari akar repositori dengan `pwsh` di PATH, jalankan

```sh
python -m pytest deployment/vps/tests/test_vps_deployment.py -q -rx -k 's04c or s15 or simulasi_menolak_apply'
```

## Kontrak untuk implementasi

- Seperti S04b, S04c ikut `-Only S04`. Fakta boolean yang diusulkan ialah
  `ServiceUserHasBatchLogonRight`. Dry-run harus menghasilkan RENCANA (10)
  atau SESUAI (0) tanpa galat pembacaan. Implementasi S04c sudah masuk;
  `cek_s04c` dan `xfail`-nya sudah dihapus.
- Di Linux, dua proses Apply memakai satu kebijakan INF sementara. Mock
  mengasumsikan `Get-LocalUser` dan `secedit /export`, lalu `/configure`
  dengan SID bertanda bintang. Urutan SID bebas. Semua penetapan hak
  dicatat, termasuk penulisan ulang hak lain. Perintah mutasi grup lokal
  dan net diblokir serta dicatat. Bila implementasi memakai API lain,
  sesuaikan mock pada batas API itu dan pertahankan pemeriksaan hasil.
- S15 diuji sendiri dengan target siap dan hak belum ada. Pemeriksaan awal
  boleh menolak sebelum registrasi. Bila scheduler yang menolak Health,
  tidak boleh ada percobaan berikutnya atau riwayat registrasi sukses.

Apply sintetis memakai salinan skrip deploy yang identik dan salinan modul
sementara dengan pengecualian simulasi khusus Linux. Modul asli tetap
menolak Apply bersama fakta sintetis. Tes ini tidak memverifikasi perilaku
LSA atau Group Policy pada host Windows nyata.

## Implementasi

S04c (`Deploy-QuantLabVps.ps1`) membaca `SeBatchLogonRight` dengan
`secedit /export /areas USER_RIGHTS`. Bila SID `quantlab` belum ada, S04c
menulis INF sementara yang hanya memuat baris itu (SID lama + `*SID`) lalu
menjalankan `secedit /configure /areas USER_RIGHTS`. Berkas sementara
dihapus. S15 `-Apply` memeriksa hak yang sama sebagai gate sebelum
registrasi pertama, sehingga tidak ada tugas yang terdaftar sebagian. Pada
host nyata, S04c baru diterapkan sesudah L8 dan sesudah owner menetapkan
K2 yang memuatnya (O-8).
