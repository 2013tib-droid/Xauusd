# Phase 02B · Replay Verification

QA-02B-05 **diverifikasi lokal untuk lima pilot HistData**.
Historical dataset acceptance **NOT VERIFIED** dan pipeline **REVISION REQUIRED**
karena blocker sumber primer dan kalender. [GitHub Actions kandidat](https://github.com/2013tib-droid/Xauusd/actions/runs/46775618574)

- Candidate lama `46444ee36e05b630dedeea3fc158b972adfa3fe9`.
- Snapshot replay awal `370fb58caba9cf6f01c60d85545bca2813fe4749`.
- Candidate revisi `6410c619bb7219bf0172dfec108078dfc139a9c1`.

Dua clean rebuild dijalankan dari lima ZIP mentah dengan Python 3.12 dan
versi dependensi yang dipin. Masing-masing rebuild dimulai di data root
baru dan menghasilkan ulang normalized, validated, processed, dan quality
report. Tahap verify menghitung ulang checksum fisik dan hash logis untuk
file hasil rebuild. Perbandingan silang memeriksa raw manifest, raw record
accounting, jumlah baris, file per partisi, isi berurutan, dan urutan candle
yang meningkat ketat per timeframe. Kedua proses replay berakhir exit 0.

| Sampel | Record ZIP | Di luar window | Normalized | Validated | Processed semua timeframe | Parquet diverifikasi per rebuild |
|---|---:|---:|---:|---:|---:|---:|
| 2020-volatility | 354.351 | 347.460 | 6.891 | 6.891 | 8.877 | 42 |
| 2022-holiday | 354.628 | 349.115 | 5.513 | 5.513 | 7.102 | 35 |
| 2024-dst | 355.652 | 348.752 | 6.900 | 6.900 | 8.886 | 42 |
| 2026-dst-m1 | 30.595 | 23.756 | 6.839 | 6.839 | 8.808 | 42 |
| 2026-dst-tick | 9.471.352 | 7.812.759 | 1.658.593 | 1.658.593 | 8.808 | 42 |

Jumlah checksum fisik Parquet yang diverifikasi pada setiap rebuild adalah 203.
Kandidat lama cocok dengan 203/203 checksum fisik
manifest publik sebelumnya. Antar-revisi semua file normalized dan validated
identik secara fisik (58 file). File processed memiliki checksum
fisik baru karena kolom `dataset_version` berubah. Setelah kolom tersebut
diperiksa pada masing-masing rilis, semua kolom lainnya cocok baris demi
baris dalam urutan yang sama. Hash logis manifest untuk semua layer
ikut berubah karena path file mencakup ID rilis. Raw SHA-256 kelima ZIP
cocok dengan manifest yang dipublikasikan.

## Hash logis manifest kandidat revisi

**2020-volatility**

- Raw SHA-256 `4942ba4cc97b85b8fa3ec62a6a35925632722910eeb5478b1a87d728d62a3d11`
- Normalized SHA-256 `ada6c0308ee42810acd3d455f57bf7031ee467b388a959e9e43ad80f822e1b16`
- Validated SHA-256 `b222e96d0f5234bc2e07cd0efdd3fc4ac681d07f4594de71950643990e4e4f55`
- Processed SHA-256 `765051726b158f896e7404a34f0f7565551b0e50d484d9c7a0809b7e507dd29d`

**2022-holiday**

- Raw SHA-256 `e752b9d83a14b934099de372c1419ab476278e7cd949c313c3af06207960b1d8`
- Normalized SHA-256 `6cae18560411f40069ffa06d46545b4b9bfc9ee9c414904fd2b7ffa168c271b2`
- Validated SHA-256 `7a8d3e5d8c45f6511dd80f68984c6fcb9e805bef3cf4578adcb545ae90552571`
- Processed SHA-256 `a8836feb42698fc67bc93c92eb8c5cb00c7f1c1aa05b822c7c797f36f13447a3`

**2024-dst**

- Raw SHA-256 `6d47f5cb269e0c4f35c63c7532713aae7dcf98901f605458b00dd6a69e7105de`
- Normalized SHA-256 `a342855a0bdb70b537331bf551fda68105464c62776944a2fdded41095171d42`
- Validated SHA-256 `9482dfbce42360d5443c486f53cc5d84a1dcd933a34bdf747eae92bcebf80c4d`
- Processed SHA-256 `93850fb69423e30a095636911ecfabe96d02296a3effdd04ca08b0688fbb4ddc`

**2026-dst-m1**

- Raw SHA-256 `24e4bd74637e3daa39467302ce788a50678f9bdd66d9603a94d16bb76fc26aca`
- Normalized SHA-256 `af04147ae332ac3a2dbe070d464f38b63ad3c957230a8a1deae5d18b946450fc`
- Validated SHA-256 `79e6c7a957de662d18ea251b97dd01f4d03491c24386386bfbaf1fe0655c5b48`
- Processed SHA-256 `751c542aa0330cd7dfac068ee16d0cddade084d632d5a98663e5d0d02d39b2f3`

**2026-dst-tick**

- Raw SHA-256 `d3b8e84a1573243ed76411a49bbd88671523b08707f832bb1ec0df0ca1fda669`
- Normalized SHA-256 `28779e747ea47d96a1b7e1d6a93133c4bf938cb875020ada2a15174e4e569272`
- Validated SHA-256 `4d30208d031ab37b39dadf90268d3ee2ee7256560902b7b44d1103f706337efa`
- Processed SHA-256 `ad7d7145814c3f35b3285075d211f8e6e6655bbc6ab0381ae2e325c1b1640560`

Perbandingan awal tersedia di [dataset manifest dan checksum fisik](PHASE_02B_PILOT_DATASET_MANIFESTS.json)
serta [raw sample manifest](PHASE_02B_PILOT_MANIFEST.json). Kelima laporan
rebuild tetap `NOT VERIFIED` karena kalender feed pilot belum didukung bukti.

## Reproduksi independen

Jalankan dari checkout kandidat revisi dengan direktori ZIP privat yang
menggunakan nama file sesuai manifest. Siapkan virtual environment dengan
`python -m pip install -r requirements-data.txt` dan aktifkan sebelum menjalankan:

```bash
qa_dir=$(mktemp -d)
raw_zip_dir=/path/private/zips
git worktree add --detach "$qa_dir/original" 370fb58caba9cf6f01c60d85545bca2813fe4749
(cd "$qa_dir/original" && python -m scripts.replay_historical_pilot \
  --data-root "$qa_dir/original-data" --raw-directory "$raw_zip_dir")
python -m scripts.replay_historical_pilot \
  --data-root "$qa_dir/revised-data" --raw-directory "$raw_zip_dir" \
  --baseline-root "$qa_dir/original-data"
```

Dengan akses HistData yang sesuai, `--retrieve` bisa digunakan sebagai
pengganti `--raw-directory`. Hentikan perbandingan jika SHA-256 arsip berbeda.
Kedua eksekusi di laporan ini memakai ZIP yang telah tersedia lokal.
