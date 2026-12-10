"""Primitif durability lintas OS untuk publikasi file atomik.

Satu tempat untuk ``fsync`` isi file dan direktori. Dipakai jurnal tick
(replay/publikasi) dan penyimpanan pipeline data.

Kenapa modul ini ada (W-NAT-01, uji native owner 9 Des 2026):
``os.fsync`` di Windows memanggil ``FlushFileBuffers``, yang mensyaratkan
handle dengan akses tulis. Handle baca-saja (``open(path, "rb")``) gagal
dengan ``OSError [Errno 9] Bad file descriptor``. Di Linux handle baca-saja
diterima, sehingga cacat ini tidak pernah terlihat di CI Linux.

Perbaikannya bukan melewatkan ``fsync`` di Windows, melainkan membuka file
dengan ``O_RDWR`` di semua OS. Jaminannya tetap sama: kalau ``fsync`` gagal,
exception diteruskan dan publikasi tidak terjadi (fail-closed).
"""

import os


def fsync_file(path):
    """Paksa isi ``path`` ke media penyimpanan. Gagal = exception, tidak pernah diam."""
    fd = os.open(path, os.O_RDWR | getattr(os, "O_BINARY", 0))
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def fsync_directory(path):
    """Paksa entri direktori (hasil link/rename) ke media penyimpanan.

    POSIX: ``fsync`` pada descriptor direktori, gagal = exception.
    Windows: Python tidak menyediakan handle direktori yang bisa di-``fsync``
    (``os.open`` menolak direktori). NTFS menjurnal metadata rename/link, jadi
    fungsi ini tidak melakukan apa pun di sana. Perilaku ini identik dengan
    kode sebelum W-NAT dan tercatat sebagai batasan residual, bukan pelonggaran.
    """
    if os.name != "posix":
        return
    fd = os.open(path, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
