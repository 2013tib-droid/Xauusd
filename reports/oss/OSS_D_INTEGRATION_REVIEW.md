# OSS-D · Tinjauan integrasi independen · 13 Desember 2026

Cabang `codex/oss-d-readiness-integration`, main #81 `246a858b48a41974f506016ceb2776fedc98678c` (v1.51). **PARTIAL**. Dokumentasi siap ditinjau di GitHub. Rekayasa lulus dalam lingkup sintetis lokal. Lisensi dan distribusi BLOCKED. Phase 04 BLOCKED, pilot NO-GO, B7 NOT ESTABLISHED, profitabilitas UNKNOWN. D-01 dan D-02 tetap terbuka. OSS tidak menambah syarat riset.

## Rekonsiliasi

`gh pr list --json number,headRefOid,headRefName`, pencarian PR terbuka dan 20 merge terbaru serta `git diff --name-status main...SHA` menunjukkan empat kepala unik pada 13 Des. Semua bertanggal 2026-12-13. #79–81 sudah masuk main. #82, #84, #85 dan #86 menyentuh tata kelola (v1.52–1.54), tidak diambil. Periksa kembali log dan progres sebelum merge jika main bergerak.

| Handoff | PR dan SHA | Bukti independen |
|---|---|---|
| [A](OSS_A_HANDOFF.md) | #89 66650eb1e9931e160db6e7ce3931c288d6107178 | 5 tambahan. Tidak ada LICENSE akar. SECURITY memakai kanal privat bersyarat. Lima laporan vendor tidak menjadi izin umum. |
| [B1](OSS_B1_HANDOFF.md) | #88 0f9e3ae746c7cf6400c7f00da7e630591950a41d | 4 tambahan dan README. README main sama sejak #80. Kedua bahasa mempertahankan §9, batas risiko dan status. Panduan Indonesia lebih rinci. |
| [B2](OSS_B2_HANDOFF.md) | #87 c5d96efda02d12a612cb99ba04618b919e744eb4 | 5 tambahan. Contoh hanya membuat candle di memori dan memeriksa durasi, kesinambungan dan waktu tersedia. |
| [C](OSS_C_HANDOFF.md) | #90 f173163cb32761bc969b020cb2e3541390b84d7d | 12 tambahan sejak #81 termasuk isi 0df0f4a. Tiga templat isu, templat PR, perilaku, kontribusi dan kebijakan pratinjau. Tanpa workflow atau rilis. |

A/B1/B2 berbasis #80. Keempat diff terpisah, menjadi induk commit integrasi. Gunakan satu jalur merge saja. PR kandidat masih terbuka saat preflight. Laporan serah terima adalah potret lama. Penilaian CI dan inventaris lisensi di sana tidak diwariskan.

## Temuan dan keputusan owner yang masih terbuka

| Prioritas | Bukti dan rekomendasi |
|---|---|
| P0 | Rantai hak kode dan aset belum terbukti. Minta bukti per kontributor dan komponen. Pertimbangkan Apache-2.0 untuk hibah paten setelah hak jelas, MIT untuk kesederhanaan atau MPL-2.0 untuk timbal balik per berkas. Tahan LICENSE. |
| P0 | Pisahkan data historis, turunan dan artefak vendor. Minta izin tertulis per sumber dan tujuan sebelum distribusi. Gunakan hanya contoh buatan. |
| P1 | Inventaris transitif dan atribusi belum lengkap. Audit wheel, bundle, gambar dan salinan kode, siapkan NOTICE sesuai kewajiban. |
| P1 | Konfirmasi pelaporan kerentanan privat dan kontak cadangan serta moderator perilaku sebelum mengundang kontribusi. Templat mengarahkan laporan sensitif keluar dari isu publik. |
| P1 | GitHub PUBLIC, Pages built menurut API. Build lokal menyalin seluruh docs termasuk docs/oss. Tinjau riwayat, log, gambar, metadata dan daftar izin publikasi. Tautan relatif ke akar repo berlaku di GitHub, target di luar docs bisa absen dari Pages. Tahan perluasan publikasi. |
| P1 | Owner harus menyetujui isi, versi, kanal, bukti CI per SHA dan publikasi secara terpisah setelah QA rilis. Tanpa tag, rilis atau klaim penerimaan program OSS. |
| P2 | Dependensi minimum tidak terkunci. Catat versi dan uji ulang sebelum rilis. Setujui cakupan, akses dan retensi sebelum mendaftar pemindai eksternal. |
| P2 | Jalur B2 lama dan simulasi awal B1 berbeda. Kini README EN/ID dan kontribusi menunjuk contoh yang sama, instalasi memakai SHA pilihan dan server lokal hanya loopback. |
| P3 | Deskripsi kosong dan topik tidak ada menurut gh repo view. Tinjau [usulan metadata](../../docs/oss/DISCOVERABILITY.md) dan pilih [tugas pemula](../../docs/oss/PUBLIC_ROADMAP.md) hanya jika ada peninjau. Belum ada persetujuan membuka isu. |

## Bukti lokal

Instalasi pada `b74354b12577bf8611fab5b2a1be120bfaa4ec02`. QA pada `96d5637ffa11ea7aecf69d4d58f314db6ec6b717` (perubahan panduan dan templat saja). Linux 6.18.64 x86_64, Git 2.56.1, CPython 3.12.14, pip 25.0.1, Node 24.22.3. Semua baris berikut keluar 0. Direktori kerja sementara di luar repo.

```bash
python3 -m venv ../env
source ../env/bin/activate
python -m pip install -r requirements.txt
python -m pip check
python -m pip freeze
python -m examples.oss.candles
env PYTHONHASHSEED=0 python -m examples.oss.candles >../out 2>&1
cp ../out ../a
env PYTHONHASHSEED=4242 python -m examples.oss.candles >../out 2>&1
cp ../out ../b
cmp ../a ../b
env PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q tests/test_phase_03b.py::test_h1_as_of_and_contiguous_partition
env PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q tests/test_phase_03b.py
mkdir -p ../regen/web/tests
cp -r xauusd ../regen/
cp web/tests/make_fixture.py ../regen/web/tests/
python ../regen/web/tests/make_fixture.py
cmp ../regen/web/tests/fixture.csv.gz web/tests/fixture.csv.gz
cmp ../regen/web/tests/expected.json web/tests/expected.json
node web/tests/parity.mjs
node web/tests/no_lookahead.mjs
python scripts/check_dataset_commit.py
python -B scripts/check_secrets_tracked.py
git diff --check main HEAD
bash web/build.sh
cmp web/progres.html _site/progres.html
python3 ../validate.py
python -m pip install jsonschema==4.26.0
python -m pip check
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q tests/test_phase_03b.py
```

- PASS instalasi dan konsistensi. numpy 2.5.5, pandas 3.1.2, pytest 9.2.0, python-dateutil 4.0.0, tzdata 2026.6, pluggy 1.7.0, packaging 26.4, Pygments 2.21.0, iniconfig 2.3.1.
- PASS keluaran acuan v1.0.0 sebanyak 321 candle, dua ringkasan identik. H1 2/2 (bagian dari modul). PARTIAL modul minimal 55 lulus, 1 dilewati karena jsonschema. Dengan pin CI ditambah attrs 26.1.0, jsonschema-specifications 2025.9.1, referencing 0.37.0, rpds-py 2026.9.1 dan typing_extensions 4.16.0, seluruh modul PASS 56/56.
- PASS regenerasi kedua berkas identik, paritas 9 kasus, 420 transaksi sintetis, 30.000 bar. JS tanpa lookahead 4.308 pemeriksaan pada 8.000 bar.
- PASS pemeriksaan dataset, pola rahasia berkas terlacak, spasi, build lokal dan kesamaan progres. Tidak menjamin keamanan seluruh riwayat.
- PASS skrip sementara memakai Pandoc 3.1.11.1 (pandoc -f gfm -t json per berkas), pasangan pagar kode, keberadaan jalur relatif terhadap induk dan PyYAML 6.0.3 safe_load untuk name, about, title. 26 Markdown, 136 jalur relatif dan 3 header YAML. Tidak memeriksa fragmen, URL eksternal atau rendering GitHub.
- FAIL tidak ditemukan dalam cakupan tersebut. NOT TESTED suite penuh lintas modul, Windows, deployment, operasi privat dan historis. CI hosted harus diperiksa pada kepala PR setelah push.

## Pemeriksaan tata kelola

Sesudah pembaruan log v1.55 dan progres, `python3 ../validate.py` dan `git diff --check main` keluar 0 (28 Markdown, 257 jalur relatif, 3 header YAML). Matriks v1.51 tetap berlaku karena status operasional tidak berubah. Salin pemeriksa berikut ke ../validate.py untuk mereproduksi dengan main pada baseline di atas.

~~~~python
import subprocess as sp, yaml, json
from pathlib import Path
from urllib.parse import urlsplit,unquote
files=sp.check_output(['git','diff','--name-only','main'],text=True).splitlines()
n=l=y=0
bad=[]
def walk(o):
 global l
 if isinstance(o,list):
  for a in o:walk(a)
 elif isinstance(o,dict):
  if o.get('t') in ['Link','Image']:
   u=urlsplit(o['c'][-1][0])
   if not u.scheme and not u.netloc and u.path:
    l+=1
    if not (p.parent/unquote(u.path)).exists():bad.append((str(p),u.path))
  for v in o.values():walk(v)
for f in files:
 p=Path(f)
 if p.suffix!='.md':continue
 n+=1
 s=p.read_text()
 if s.startswith('---\n'):
  a=yaml.safe_load(s.split('---\n')[1]); assert a['name'] and a['about'] and a['title'];y+=1
 assert sum(line.startswith('```') for line in s.splitlines())%2==0,f
 walk(json.loads(sp.check_output(['pandoc','-f','gfm','-t','json',f])))
print(n,l,y,bad)
assert not bad
~~~~

## Rekonsiliasi draft #91 · 13 Desember 2026

Setelah preflight, #89 masuk main pada `59a5a4b3da01b17e6ff55e418128c6bdfbe5ba3b`. Lima berkas A identik dengan pohon yang diuji. Penggabungan main ke cabang ini tidak mengubah satu berkas pun sebelum catatan ini. Diff tersisa 25 berkas termasuk tata kelola. #87, #88 dan #90 masih terbuka saat pemeriksaan. Pada `4f427498df8fde952753d42657339ec465a951dc`, dua pemeriksaan provenance lulus, regression dilewati dan uji masih berjalan. Periksa Checks terbaru untuk revisi berikutnya.
