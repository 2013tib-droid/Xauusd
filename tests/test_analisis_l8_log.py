"""Tes penganalisis log L8 (tools/owner/analisis_l8_log.py), read-only, tanpa Windows."""

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("analisis_l8_log", ROOT / "tools/owner/analisis_l8_log.py")
analisis = importlib.util.module_from_spec(spec)
spec.loader.exec_module(analisis)

W = "xauusd.realtime.market_data.sdk_worker"


def ok(t, dispatch_ms, execution_ms=130.3):
    d, e = int(dispatch_ms * 1e6), int(execution_ms * 1e6)
    return (f"{t} {W} sdk_latency operation=pages recovery=True dispatch_ns={d} execution_ns={e} "
            f"serialization_ns=60000 ipc_ns=200000 scheduling_ns=300000 total_ns={d + e + 560000}")


def deadline(t, started_ms, finished_ms, elapsed_ms, extra=""):
    f = "None" if finished_ms is None else int(finished_ms * 1e6)
    return (f"{t} {W} sdk_deadline operation=pages recovery=True phase=execution deadline_ns=150000000 "
            f"elapsed_ns={int(elapsed_ms * 1e6)} worker_started_ns={int(started_ms * 1e6)} "
            f"worker_finished_ns={f} worker_serialized_ns=None{extra}")


READY = f"1 {W} sdk_startup outcome=READY elapsed_ns=1500000000 budget_ns=10000000000"


def test_first_recovery_timeout_is_attributed_to_admission(tmp_path):
    # Pola native 12 Des (py313load-run5): worker_started 20,9 ms, selesai 151,5 ms, phase=execution.
    lines = [READY, f"2 {W} sdk_latency operation=connect recovery=False dispatch_ns=1 execution_ns=1 "
             "serialization_ns=1 ipc_ns=1 scheduling_ns=1 total_ns=5",
             deadline(3, 20.9, 151.5, 151.9),
             # Baris "Captured log" pytest (format lain) tidak boleh terhitung dua kali.
             "DEBUG    xauusd.realtime.market_data.sdk_worker:sdk_worker.py:370 sdk_deadline operation=pages "
             "recovery=True phase=execution deadline_ns=150000000 elapsed_ns=1 worker_started_ns=1 "
             "worker_finished_ns=None worker_serialized_ns=None"]
    (tmp_path / "L1-dciqa-1.log").write_text("\n".join(lines), encoding="utf-8")
    ok_lines = [READY] + [ok(10 + i, 0.7) for i in range(20)]
    (tmp_path / "L1-dciqa-2.log").write_text("\n".join(ok_lines), encoding="utf-8")
    result = analisis.analyse(tmp_path)
    [timeout] = result["timeouts"]
    assert timeout["recovery_index"] == 1 and timeout["generation"] == 1
    assert timeout["verdict"].startswith("TIDAK DAPAT DINILAI")  # run itu tanpa recovery sukses
    assert round(timeout["admission_ms"], 1) == 20.9
    text = analisis.render(result)
    assert "recovery PERTAMA generasi: 1/1" in text


def test_verdicts_against_median_execution_of_the_same_run(tmp_path):
    lines = [READY] + [ok(10 + i, 0.8) for i in range(5)]
    lines += [deadline(50, 27.8, 158.1, 158.8),        # admission > slack 19,7 ms
              deadline(60, 0.9, 144.9, 151.9),         # admission kecil, anak 144 ms: gabungan, dominan eksekusi
              deadline(70, 0.9, None, 151.0),          # anak belum selesai: durasi >= 150,1 -> molor
              deadline(80, 12.0, 147.0, 152.0)]        # 12 ms + 135 ms: gabungan, dominan admission
    lines.insert(len(lines) - 3, READY)                # generasi baru sebelum timeout ke-2
    (tmp_path / "idle-dciqa-9.log").write_text("\n".join(lines), encoding="utf-8")
    verdicts = [t["verdict"].split(" (")[0] for t in analisis.analyse(tmp_path)["timeouts"]]
    assert verdicts == ["ADMISSION menghabiskan slack", "GABUNGAN admission + eksekusi, dominan eksekusi",
                        "EKSEKUSI molor", "GABUNGAN admission + eksekusi, dominan admission"]


def test_new_log_fields_generation_and_request_are_read(tmp_path):
    line = deadline(5, 30.0, 160.0, 161.0, extra=" generation=3 request=7")
    (tmp_path / "idle-x.log").write_text("\n".join([READY, line]), encoding="utf-8")
    [timeout] = analisis.analyse(tmp_path)["timeouts"]
    assert timeout["generation"] == 3


def test_cli_rejects_missing_folder(tmp_path, capsys):
    import pytest
    with pytest.raises(SystemExit):
        analisis.main([str(tmp_path / "tidak-ada")])


def test_powershell51_utf16_log_is_read(tmp_path):
    # L8-ANL-01: ``*> $log`` di Windows PowerShell 5.1 menulis UTF-16 LE ber-BOM dan CRLF.
    # Sebelum perbaikan, log native 15 Des terbaca 0 recovery dan 0 SDK_TIMEOUT.
    lines = [READY] + [ok(10 + i, 0.7) for i in range(3)] + [deadline(50, 27.8, 158.1, 158.8)]
    for name, encoding in (("idle-u16.log", "utf-16"), ("idle-u8bom.log", "utf-8-sig")):
        (tmp_path / name).write_bytes("\r\n".join(lines).encode(encoding))
    result = analisis.analyse(tmp_path)
    assert result["groups"]["idle"]["runs"] == 2
    assert [t["run"] for t in result["timeouts"]] == ["idle-u16", "idle-u8bom"]
    assert all(t["verdict"].startswith("ADMISSION") for t in result["timeouts"])


def test_stream_matches_original_decoder(tmp_path, monkeypatch):
    path = tmp_path / "idle.log"
    text = "x" * 8191 + "\r\n" + ok(1, 2) + "\u2028\n\r" + deadline(2, 23, None, 151)

    def refuse_bulk_read(self):
        raise AssertionError("whole-file read")

    monkeypatch.setattr(Path, "read_bytes", refuse_bulk_read)
    for codec, prefix in [("utf-8", b""), ("utf-8-sig", b""),
                          ("utf-16-le", b"\xff\xfe"), ("utf-16-be", b"\xfe\xff")]:
        data = prefix + text.encode(codec) + b"\xff"
        path.write_bytes(data)
        expected = data.decode("utf-16" if prefix else "utf-8-sig", errors="replace")
        assert list(analisis.iter_log_lines(path)) == expected.splitlines()
    path.write_bytes(b"")
    assert list(analisis.iter_log_lines(path)) == []
