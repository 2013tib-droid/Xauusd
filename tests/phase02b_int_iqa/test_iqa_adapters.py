"""IQA: adapter XM MT5, JForex, HistData, BI5, Sepaul, Market Data Lab, CSV generik.

Konvensi: ``xfail(strict=True)`` = cacat yang dikonfirmasi (perilaku benar yang
diharapkan ditulis di tes). ``test_limitation_*`` = karakterisasi perilaku saat
ini yang harus diketahui sebelum ingestion, bukan klaim bahwa itu benar.
"""
import io
import lzma
import struct
import zipfile
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from _iqa_common import START

from tools.phase02b_int.adapters import read_source
from tools.phase02b_int.aggregate import aggregate

MS = int(START.timestamp() * 1000)


def write(tmp_path, name, data):
    path = tmp_path / name
    (path.write_bytes if isinstance(data, bytes) else path.write_text)(data)
    return path


def zipped(members):
    raw = io.BytesIO()
    with zipfile.ZipFile(raw, "w") as archive:
        for name, text in members.items():
            archive.writestr(name, text)
    return raw.getvalue()


# ---------------------------------------------------------------- HistData

@pytest.mark.parametrize("stamp,expected", [
    ("20240115 120000", datetime(2024, 1, 15, 17, tzinfo=UTC)),   # musim dingin
    ("20240715 120000", datetime(2024, 7, 15, 17, tzinfo=UTC)),   # musim panas: tetap -5
    ("20240310 023000", datetime(2024, 3, 10, 7, 30, tzinfo=UTC)),  # tak eksis di NY, sah di EST tetap
    ("20241103 013000", datetime(2024, 11, 3, 6, 30, tzinfo=UTC)),  # ambigu di NY, unik di EST tetap
])
def test_histdata_m1_is_fixed_est_without_dst(tmp_path, receipt, stamp, expected):
    path = write(tmp_path, "h.zip", zipped({"a.csv": f"{stamp};2020.10;2020.30;2020.00;2020.20;0\n"}))
    rows, _ = read_source(path, receipt(path, "histdata", "histdata", "m1", timezone="fixed-EST"))
    assert rows[0]["timestamp_utc"] == expected
    assert rows[0]["ask_open"] is None  # HistData M1 hanya bid


def test_histdata_tick_millisecond_and_volume_placeholder(tmp_path, receipt):
    good = write(tmp_path, "t.zip", zipped({"t.csv": "20240102 000000123,2020.10,2020.30,0\n"}))
    rows, _ = read_source(good, receipt(good, "histdata", "histdata", "tick", timezone="fixed-EST"))
    assert rows[0]["timestamp_utc"] == datetime(2024, 1, 2, 5, 0, 0, 123000, tzinfo=UTC)
    assert rows[0]["spread"] == Decimal("0.20")
    bad = write(tmp_path, "b.zip", zipped({"t.csv": "20240102 000000123,2020.10,2020.30,7\n"}))
    with pytest.raises(ValueError, match="volume placeholder"):
        read_source(bad, receipt(bad, "histdata", "histdata", "tick", timezone="fixed-EST"))


def test_histdata_rejects_multi_member_and_dst_timezone_claim(tmp_path, receipt):
    two = write(tmp_path, "two.zip", zipped({"a.csv": "", "b.csv": ""}))
    with pytest.raises(ValueError, match="one bounded HistData CSV"):
        read_source(two, receipt(two, "histdata", "histdata", "m1", timezone="fixed-EST"))
    with pytest.raises(ValueError, match="timezone disagrees"):
        receipt(two, "histdata", "histdata", "m1", timezone="America/New_York")


# ---------------------------------------------------------------- Dukascopy BI5

def bi5(records, fmt=lzma.FORMAT_ALONE):
    return lzma.compress(b"".join(struct.pack(">IIIff", *r) for r in records), format=fmt)


def bi5_receipt(receipt, path, divisor=1000, start=START):
    return receipt(path, "bi5", "dukascopy", "tick", partition_start=start.isoformat(),
                   price_divisor=divisor, scale_evidence="IQA synthetic divisor",
                   precision=3, tick_size="0.001")


def test_bi5_large_partition_crosses_read_chunks(tmp_path, receipt):
    # 20.000 record > 8192 record per chunk baca; harus utuh dan berurutan.
    recs = [(i * 150, 2_020_300 + i % 50, 2_020_100 + i % 50, 1.5, 2.5) for i in range(20_000)]
    path = write(tmp_path, "h.bi5", bi5(recs))
    rows, _ = read_source(path, bi5_receipt(receipt, path))
    assert len(rows) == 20_000
    assert rows[-1]["timestamp_utc"] == START + timedelta(milliseconds=19_999 * 150)
    assert rows[0]["bid"] == Decimal("2020.100") and rows[0]["ask"] == Decimal("2020.300")
    assert rows[0]["bid_size"] == Decimal("2.5") and rows[0]["ask_size"] == Decimal("1.5")


@pytest.mark.parametrize("payload,error", [
    (bi5([(0, 2020300, 2020100, 1, 1)])[:-3], "Compressed|end-of-stream|truncated"),
    (lzma.compress(struct.pack(">IIIff", 0, 2020300, 2020100, 1, 1)[:-2], format=lzma.FORMAT_ALONE),
     "truncated BI5 record"),
    (bi5([(3_600_000, 2020300, 2020100, 1, 1)]), "outside partition"),
    (bi5([(10, 2020300, 2020100, 1, 1), (5, 2020300, 2020100, 1, 1)]), "out of order"),
    (bi5([(10, 2020100, 2020300, 1, 1)]), "crossed"),
])
def test_bi5_corruption_fails_closed(tmp_path, receipt, payload, error):
    path = write(tmp_path, "c.bi5", payload)
    with pytest.raises((ValueError, EOFError, lzma.LZMAError), match=error):
        read_source(path, bi5_receipt(receipt, path))


def test_bi5_partition_must_be_exact_utc_hour(tmp_path, receipt):
    path = write(tmp_path, "c.bi5", bi5([(0, 2020300, 2020100, 1, 1)]))
    with pytest.raises(ValueError, match="exact UTC hour"):
        read_source(path, bi5_receipt(receipt, path, start=START + timedelta(minutes=30)))


@pytest.mark.xfail(strict=True, reason="IQA-F03: BI5 kosong (0 byte) memunculkan EOFError, "
                   "bukan partisi kosong atau ValueError terkendali")
def test_bi5_empty_partition_is_handled(tmp_path, receipt):
    path = write(tmp_path, "empty.bi5", b"")
    try:
        rows, _ = read_source(path, bi5_receipt(receipt, path))
    except ValueError:
        return
    assert rows == []


def test_limitation_bi5_divisor_has_no_price_plausibility_band(tmp_path, receipt):
    """IQA-F06: divisor salah (10 alih-alih 1000) diterima tanpa protes."""
    path = write(tmp_path, "d.bi5", bi5([(0, 2020300, 2020100, 1, 1)]))
    rows, _ = read_source(path, bi5_receipt(receipt, path, divisor=10))
    assert rows[0]["bid"] == Decimal("202010.000")  # 100x terlalu besar, tetap lolos


# ---------------------------------------------------------------- XM MT5

XM_M1 = "time,open,high,low,close,tick_volume,spread,real_volume,source_epoch_ms\n"


def test_xm_header_permutation_and_spread_column_ignored(tmp_path, receipt):
    path = write(tmp_path, "x.csv",
                 "spread,time,open,high,low,close,tick_volume,real_volume,source_epoch_ms\n"
                 "25,1704067200,2020.10,2020.40,2020.00,2020.20,50,0,1704067200000\n")
    rows, _ = read_source(path, receipt(path, "xm-mt5", "xm"))
    assert rows[0]["timestamp_utc"] == START
    # Kolom spread MT5 (poin, satu nilai per menit) tidak boleh dipakai mengarang ask.
    assert rows[0]["ask_open"] is None and rows[0]["trade_volume"] is None


@pytest.mark.parametrize("row", [
    "1704067200,2020.10,2020.40,2020.00,2020.20,50,10,0,1704067201000",  # epoch_ms beda
    "1704067230,2020.10,2020.40,2020.00,2020.20,50,10,0,1704067230000",  # tak sejajar menit
])
def test_xm_clock_inconsistency_rejected(tmp_path, receipt, row):
    path = write(tmp_path, "x.csv", XM_M1 + row + "\n")
    with pytest.raises(ValueError, match="inconsistent MT5 clocks|misaligned"):
        read_source(path, receipt(path, "xm-mt5", "xm"))


def test_xm_tick_epoch_offset_and_millis(tmp_path, receipt):
    path = write(tmp_path, "x.csv",
                 "time,time_msc,bid,ask,last,volume,flags,volume_real,source_epoch_ms\n"
                 f"{(MS + 7_200_123) // 1000},{MS + 7_200_123},2020.10,2020.35,0,0,6,0,{MS + 7_200_123}\n")
    rows, _ = read_source(path, receipt(path, "xm-mt5", "xm", "tick", epoch_offset_ms=7_200_000))
    assert rows[0]["timestamp_utc"] == START + timedelta(milliseconds=123)
    assert rows[0]["spread"] == Decimal("0.25")


def test_xm_zero_quote_tick_fails_whole_file(tmp_path, receipt):
    path = write(tmp_path, "x.csv",
                 "time,time_msc,bid,ask,last,volume,flags,volume_real,source_epoch_ms\n"
                 f"{MS // 1000},{MS},0,2020.35,2020.2,1,8,1,{MS}\n")
    with pytest.raises(ValueError, match="positive price"):
        read_source(path, receipt(path, "xm-mt5", "xm", "tick"))


@pytest.mark.xfail(strict=True, reason="IQA-F02: real_volume '0' → null tetapi '0.0' → 0.0; "
                   "placeholder nol diperlakukan tidak konsisten")
def test_xm_zero_real_volume_placeholder_consistent(tmp_path, receipt):
    path = write(tmp_path, "x.csv", XM_M1 +
                 "1704067200,1,2,1,2,5,10,0.0,1704067200000\n"
                 "1704067260,1,2,1,2,5,10,0,1704067260000\n")
    rows, _ = read_source(path, receipt(path, "xm-mt5", "xm"))
    assert [r["trade_volume"] for r in rows] == [None, None]


def test_limitation_xm_fixed_offset_cannot_span_server_dst(tmp_path, receipt):
    """IQA-F04: offset per-berkas konstan. Ekspor kontinu yang melintasi perpindahan
    DST server (UTC+2 → UTC+3) menghasilkan celah 1 jam palsu dan seluruh bar
    sesudahnya bergeser +1 jam, tanpa error."""
    # Waktu UTC nyata kontinu 00:58..01:01 pada 2024-03-31 (EET → EEST pukul 01:00 UTC).
    real = [datetime(2024, 3, 31, 0, 58, tzinfo=UTC) + i * timedelta(minutes=1) for i in range(4)]
    server = [t + timedelta(hours=2 if t.hour < 1 else 3) for t in real]
    lines = [f"{int(s.timestamp())},1,2,1,2,5,10,0,{int(s.timestamp()) * 1000}" for s in server]
    path = write(tmp_path, "x.csv", XM_M1 + "\n".join(lines) + "\n")
    rows, _ = read_source(path, receipt(path, "xm-mt5", "xm", epoch_offset_ms=7_200_000))
    got = [r["timestamp_utc"] for r in rows]
    assert got[:2] == real[:2]
    assert got[2] == real[2] + timedelta(hours=1)  # salah 1 jam, diterima diam-diam


# ---------------------------------------------------------------- JForex

JF = "epoch_ms,bid,ask,bid_volume,ask_volume\n"


def test_jforex_same_millisecond_policy(tmp_path, receipt):
    same = write(tmp_path, "s.csv", JF + f"{MS},1.00,1.10,1,1\n{MS},1.00,1.10,1,1\n")
    rows, dups = read_source(same, receipt(same, "jforex", "dukascopy", "tick"))
    assert len(rows) == 1 and dups == 1
    conflict = write(tmp_path, "c.csv", JF + f"{MS},1.00,1.10,1,1\n{MS},1.01,1.10,1,1\n")
    with pytest.raises(ValueError, match="conflicting duplicate"):
        read_source(conflict, receipt(conflict, "jforex", "dukascopy", "tick"))
    rows, dups = read_source(conflict, receipt(conflict, "jforex", "dukascopy", "tick",
                                               ordered_same_ms_ticks=True))
    assert [r["source_sequence"] for r in rows] == [0, 1] and dups == 0


def test_jforex_zero_spread_allowed_crossed_rejected(tmp_path, receipt):
    zero = write(tmp_path, "z.csv", JF + f"{MS},2020.10,2020.10,1,1\n")
    rows, _ = read_source(zero, receipt(zero, "jforex", "dukascopy", "tick"))
    assert rows[0]["spread"] == 0
    crossed = write(tmp_path, "x.csv", JF + f"{MS},2020.10,2020.09,1,1\n")
    with pytest.raises(ValueError, match="crossed"):
        read_source(crossed, receipt(crossed, "jforex", "dukascopy", "tick"))


@pytest.mark.parametrize("bid", ["2020.105", "-1.00", "0", "NaN", "Infinity", ""])
def test_price_precision_and_sign(tmp_path, receipt, bid):
    path = write(tmp_path, "p.csv", JF + f"{MS},{bid},2020.20,1,1\n")
    with pytest.raises(ValueError):
        read_source(path, receipt(path, "jforex", "dukascopy", "tick"))


def test_limitation_integer_parsing_is_lenient(tmp_path, receipt):
    """IQA-F08: int()/Decimal() longgar: garis bawah di epoch dan notasi eksponen di harga."""
    path = write(tmp_path, "u.csv", JF + "1_704_067_200_000,2020.10,2020.20,1,1\n")
    rows, _ = read_source(path, receipt(path, "jforex", "dukascopy", "tick"))
    assert rows[0]["timestamp_utc"] == START
    exp = write(tmp_path, "e.csv", JF + f"{MS},2.02e3,2020.20,1,1\n")
    rows, _ = read_source(exp, receipt(exp, "jforex", "dukascopy", "tick"))
    assert rows[0]["bid"] == Decimal("2020")


# ---------------------------------------------------------------- Market Data Lab / Sepaul

def test_mdl_epoch_ms_and_seconds_confusion(tmp_path, receipt):
    ok = write(tmp_path, "m.csv", "timestamp,open,high,low,close\n1704067200000,1,2,1,2\n")
    rows, _ = read_source(ok, receipt(ok, "mdl-m1", "market-data-lab"))
    assert rows[0]["timestamp_utc"] == START
    # Detik yang kebetulan kelipatan 60.000 dibaca sebagai ms tahun 1970 (tak ada batas wajar).
    secs = write(tmp_path, "s.csv", "timestamp,open,high,low,close\n1704060000,1,2,1,2\n")
    rows, _ = read_source(secs, receipt(secs, "mdl-m1", "market-data-lab"))
    assert rows[0]["timestamp_utc"].year == 1970


def test_sepaul_layout_and_unverified_higher_frames(tmp_path, receipt):
    m1 = "time,open,high,low,close,tick_volume,spread,real_volume\n2024-01-01 00:00:00,1,2,1,2,3,0,0\n"
    members = {f"xauusd_{f}.csv": m1 if f == "m1" else "garbage-not-checked"
               for f in ("m1", "m5", "m10", "m15", "m30", "h1")}
    path = write(tmp_path, "s.zip", zipped(members))
    rows, _ = read_source(path, receipt(path, "sepaul-zip", "sepaul"))
    assert rows[0]["timestamp_utc"] == START and rows[0]["trade_volume"] is None
    extra = write(tmp_path, "e.zip", zipped(members | {"readme.txt": ""}))
    with pytest.raises(ValueError, match="Sepaul archive layout"):
        read_source(extra, receipt(extra, "sepaul-zip", "sepaul"))


# ---------------------------------------------------------------- Generic / paired M1, timestamps

PAIRED = "timestamp,open,high,low,close,ask_open,ask_high,ask_low,ask_close\n"


def test_paired_ask_partially_blank_rejected(tmp_path, receipt):
    path = write(tmp_path, "p.csv", PAIRED + "2024-01-01T00:00:00Z,1,2,1,2,1.1,,1.1,2.1\n")
    with pytest.raises(ValueError):
        read_source(path, receipt(path, "paired-m1-csv"))


def test_paired_mixed_ask_availability_nulls_whole_bar(tmp_path, receipt):
    rows_txt = [f"2024-01-01T00:{j:02d}:00Z,1,2,1,2," + ("1.1,2.1,1.1,2.1" if j % 2 else ",,,")
                for j in range(15)]
    path = write(tmp_path, "p.csv", PAIRED + "\n".join(rows_txt) + "\n")
    rows, _ = read_source(path, receipt(path, "paired-m1-csv"))
    bar, = aggregate(rows, "m1", START, START + timedelta(minutes=15), 15)
    assert bar["bid_close"] == Decimal("2") and bar["ask_open"] is None and bar["ask_close"] is None


@pytest.mark.parametrize("bid_ohlc,ask_ohlc", [
    ("1,2,1,2", "1.1,1.9,1.1,1.9"),   # ask_high < bid_high
    ("1,2,1,2", "0.9,2.1,0.9,2.1"),   # ask_open < bid_open
])
def test_paired_crossed_rejected(tmp_path, receipt, bid_ohlc, ask_ohlc):
    path = write(tmp_path, "p.csv", PAIRED + f"2024-01-01T00:00:00Z,{bid_ohlc},{ask_ohlc}\n")
    with pytest.raises(ValueError, match="crossed"):
        read_source(path, receipt(path, "paired-m1-csv"))


@pytest.mark.parametrize("stamp,tz,expected", [
    ("2024-01-01T03:00:00", "Etc/GMT-3", START),                   # gaya waktu server MT5 tetap
    ("2024-01-01T00:00:00Z", "UTC", START),
    ("2024-01-01T00:00:00", "UTC", START),                          # naif dianggap UTC sesuai receipt
    ("2024-03-31T02:59:00", "Europe/Athens", datetime(2024, 3, 31, 0, 59, tzinfo=UTC)),
    ("2024-03-31T04:00:00", "Europe/Athens", datetime(2024, 3, 31, 1, tzinfo=UTC)),
])
def test_timestamp_normalization(tmp_path, receipt, stamp, tz, expected):
    path = write(tmp_path, "t.csv", f"timestamp,open,high,low,close\n{stamp},1,2,1,2\n")
    rows, _ = read_source(path, receipt(path, timezone=tz))
    assert rows[0]["timestamp_utc"] == expected


@pytest.mark.parametrize("stamp,tz", [
    ("2024-01-01T03:00:00+03:00", "UTC"),       # offset non-UTC pada receipt UTC
    ("2024-01-01T00:00:00Z", "Europe/Athens"),  # stempel ber-offset pada receipt zona lokal
    ("2024-03-31T03:30:00", "Europe/Athens"),   # tak eksis (spring-forward)
    ("2024-10-27T03:30:00", "Europe/Athens"),   # ambigu (fall-back)
    ("2024-01-01T23:59:60", "UTC"),             # leap second
    ("2024-01-01T00:00:00.500", "UTC"),         # M1 tak sejajar menit
])
def test_timestamp_rejections(tmp_path, receipt, stamp, tz):
    path = write(tmp_path, "t.csv", f"timestamp,open,high,low,close\n{stamp},1,2,1,2\n")
    with pytest.raises(ValueError):
        read_source(path, receipt(path, timezone=tz))


@pytest.mark.parametrize("kwargs", [
    {"tick_size": 0.01}, {"synthetic": "true"}, {"precision": 9}, {"epoch_offset_ms": 1},
    {"stamp": "close", "layout": "mdl-m1", "provider": "market-data-lab"},
    {"timezone": "../etc/passwd"}, {"timezone": "America"}, {"layout": "m1-csv", "kind": "tick"},
])
def test_receipt_validation(tmp_path, kwargs):
    from _iqa_common import make_receipt
    path = write(tmp_path, "r.csv", "x")
    layout = kwargs.pop("layout", "m1-csv")
    provider = kwargs.pop("provider", "iqa")
    kind = kwargs.pop("kind", "m1")
    with pytest.raises(ValueError):
        make_receipt(path, layout, provider, kind, **kwargs)


@pytest.mark.parametrize("error", [IsADirectoryError, PermissionError, FileNotFoundError])
def test_tzdata_folder_rejected_as_value_error_on_every_os(tmp_path, monkeypatch, error):
    # Regresi Windows (final laptop 17 Des, kwargs6): membuka folder tzdata
    # "America" melempar PermissionError di Windows, IsADirectoryError di Linux.
    # Keduanya harus jadi ValueError (receipt ditolak), bukan crash yang lolos.
    from importlib import resources

    from _iqa_common import make_receipt
    from tools.phase02b_int import adapters
    assert resources.files("tzdata.zoneinfo").joinpath("America").is_dir()

    def refuse(key):
        raise error(13, "simulated tzdata open", key)

    monkeypatch.setattr(adapters, "pinned_zone", refuse)
    path = write(tmp_path, "r.csv", "x")
    with pytest.raises(ValueError, match="unknown source timezone"):
        make_receipt(path, "m1-csv", "iqa", "m1", timezone="America")
