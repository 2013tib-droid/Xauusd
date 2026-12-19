"""Tes sintetis probe jeda CPU (VPS-L8-01): jam palsu, tanpa beban nyata."""
import importlib.util
import json
import os
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location('probe', Path(__file__).resolve().parents[1] / 'probe_jeda_cpu.py')
probe = importlib.util.module_from_spec(spec)
spec.loader.exec_module(probe)


def jam_palsu(langkah):
    """Jam yang maju per panggilan sesuai daftar langkah (detik), lalu 1 ms per panggilan."""
    t = [0.0]
    it = iter(langkah)

    def jam():
        t[0] += next(it, 0.001)
        return t[0]
    return jam


def test_celah_dicatat_dan_diringkas():
    # 0,001 (awal) lalu celah 0,240 s, 0,060 s, 0,010 s (di bawah ambang), sisanya 1 ms
    jam = jam_palsu([0.0, 0.001, 0.240, 0.001, 0.060, 0.010])
    celah = probe.ukur_celah(1.0, jam=jam)
    assert [c[1] for c in celah] == [240.0, 60.0]
    r = probe.ringkas(celah, 60.0)
    assert r['celah_gt_deadline'] == 1 and r['celah_gt50ms'] == 2 and r['celah_gt100ms'] == 1
    assert r['maks_ms'] == 240.0 and r['per_menit_gt_deadline'] == 1.0
    assert r['deadline_ms'] == 150.0
    assert r['putusan'] == 'KARAKTERISASI_SAJA_BUKAN_L8'


def test_tanpa_celah():
    r = probe.ringkas([], 10.0)
    assert r['celah_gt20ms'] == 0 and r['maks_ms'] == 0.0 and r['celah_gt_deadline'] == 0


def test_tepat_deadline_tidak_dihitung_lewat():
    r = probe.ringkas([[1.0, 150.0]], 60.0)
    assert r['celah_gt_deadline'] == 0


def test_cli_singkat_menulis_json(tmp_path, capsys):
    out = tmp_path / 'p.json'
    assert probe.main(['--detik', '0.2', '--json', str(out)]) == 0
    d = json.loads(out.read_text(encoding='utf-8'))
    assert d['detik'] == 0.2 and 'kejadian' in d and d['putusan'] == 'KARAKTERISASI_SAJA_BUKAN_L8'
    assert 'kejadian' not in json.loads(capsys.readouterr().out)


@pytest.mark.parametrize('detik', ['0', '-1', '3601'])
def test_cli_menolak_durasi_tidak_sah(detik):
    with pytest.raises(SystemExit):
        probe.main(['--detik', detik])

@pytest.mark.skipif(os.name != 'nt', reason='SetPriorityClass hanya ada di Windows')
def test_prioritas_tinggi_benar_terpasang_di_windows():
    # Regresi 19 Des 2026: tanpa tipe ctypes eksplisit panggilan gagal diam-diam dan probe jalan di prioritas Normal.
    import ctypes
    from ctypes import wintypes
    assert probe.set_prioritas_tinggi() is True
    k32 = ctypes.WinDLL('kernel32')
    k32.GetCurrentProcess.restype = wintypes.HANDLE
    k32.GetPriorityClass.argtypes = [wintypes.HANDLE]
    k32.GetPriorityClass.restype = wintypes.DWORD
    assert k32.GetPriorityClass(k32.GetCurrentProcess()) == 0x80
    k32.SetPriorityClass.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    k32.SetPriorityClass(k32.GetCurrentProcess(), 0x20)  # kembalikan ke Normal untuk tes lain


def test_prioritas_tinggi_false_di_luar_windows(monkeypatch):
    monkeypatch.setattr(probe.os, 'name', 'posix')
    assert probe.set_prioritas_tinggi() is False
