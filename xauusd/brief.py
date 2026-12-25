"""Briefing pra-entry: kondisi XAUUSD M15 saat ini, bukan backtest.

Bedanya dengan `xauusd.run`: modul itu menguji strategi terhadap masa lalu,
modul ini memotret **keadaan sekarang** dan menjawab satu pertanyaan —
"menurut rulebook, ada setup yang sah atau tidak?"

Yang perlu dipegang saat membacanya:

* Sinyal dievaluasi pada **bar M15 terakhir yang sudah close**. Bar yang sedang
  berjalan sengaja dibuang, karena harga belum final dan sinyalnya bisa hilang
  sebelum candle-nya tutup.
* Kalau ada sinyal, entry-nya di **open bar berikutnya** — sama persis dengan
  asumsi backtester. Open itu belum diketahui, jadi diperkirakan sama dengan close
  bar terakhir: SELL di bid, BUY di ask (close + spread). TP, RR dan lot dihitung dari
  perkiraan entry itu dengan fungsi yang sama dengan backtester.
* Harga sudah bergeser saat entry: `entry_rules` di tiap setup menyebut rentang bid yang
  boleh, cara menghitung TP dari entry nyata, dan lot di batas terjauh, sama dengan backtester.
* Setup yang RR-nya di bawah 1,5 dari perkiraan entry tetap ditampilkan, tetapi
  ditandai **lewati** (§5).
* Blok makro dan berita adalah **konteks**, bukan sinyal. Keduanya tidak pernah
  membuat setup yang gagal checklist jadi sah.
"""

from __future__ import annotations

import json
import math
from dataclasses import asdict, dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

from .data import WIB, add_session
from .engine import CONTRACT_SIZE, Config, _round_lot, ideal_lot, plan_entry, size_position
from .indicators import adx, atr, ema, htf_bias, swing_high, swing_low
from .macro import MacroBias, MacroReading, assess, conflicts
from .strategies import REGISTRY
from .strategies.base import MIN_RR

ROUND_STEP = 50.0  # TRADING_PLAN §4: round number yang diperhatikan gold

# Preset spesifikasi kontrak. Semua angka dalam USD: `contract_size` = oz per 1,00 lot
# yang nilainya dihitung dalam dollar. Akun cent mencatat saldo dalam sen (USC), jadi
# "1 lot = 100 cent-oz" (TRADING_PLAN §3.2) setara 1 oz dalam USD.
# Preset cent hanya ILUSTRASI (amandemen 01 §2): rasio sebenarnya wajib dicek dari
# spesifikasi akun cent/micro broker, lalu ditimpa lewat --contract-size dkk.
CONTRACT_PRESETS = {
    "standard": {"contract_size": CONTRACT_SIZE, "min_lot": 0.01, "lot_step": 0.01},
    "cent": {"contract_size": 1.0, "min_lot": 0.01, "lot_step": 0.01},
}


@dataclass
class ContractSpec:
    """Spesifikasi kontrak yang dipakai briefing untuk sizing."""

    account_type: str = "standard"
    contract_size: float = CONTRACT_SIZE
    min_lot: float = 0.01
    lot_step: float = 0.01
    commission_per_lot: float = Config.commission_per_lot
    # Spread USD/oz yang dibayar saat entry. Close M15 adalah harga bid, jadi entry BUY
    # sebenarnya di ask: tanpa spread, risiko riil melebihi target. Dianggarkan di kedua
    # arah (konservatif untuk SELL).
    spread: float = Config.spread
    overridden: tuple[str, ...] = ()

    @property
    def cost_per_lot(self) -> float:
        """Biaya per 1,00 lot di luar jarak close–SL: komisi + spread × oz per lot."""
        return self.commission_per_lot + self.spread * self.contract_size

    def sizing_cost(self, side: int) -> float:
        """Biaya per 1,00 lot di luar jarak entry–SL, jadi spread tidak dihitung dua kali.

        Entry BUY di ask: spread sudah ada di jarak SL, tinggal komisi. Entry SELL di bid:
        spread tetap ditambahkan sebagai anggaran konservatif."""
        return self.commission_per_lot if side > 0 else self.cost_per_lot

    @property
    def is_cent(self) -> bool:
        return self.account_type == "cent"

    @property
    def is_preset_cent(self) -> bool:
        """Preset cent tanpa contract_size dari broker — angkanya masih ilustrasi."""
        return self.is_cent and "contract_size" not in self.overridden


def contract_spec(
    account_type: str = "standard",
    contract_size: float | None = None,
    min_lot: float | None = None,
    lot_step: float | None = None,
    commission_per_lot: float | None = None,
    spread: float | None = None,
) -> ContractSpec:
    """Gabungkan preset akun dengan nilai yang ditimpa user, lalu validasi.

    Komisi default diskalakan per oz dari komisi akun standar
    (`Config.commission_per_lot` per 100 oz), supaya akun cent tidak dibebani
    komisi kontrak standar. Spread/komisi cent yang sebenarnya bisa berbeda —
    timpa dengan `commission_per_lot` kalau spesifikasi broker sudah ada.
    """
    if account_type not in CONTRACT_PRESETS:
        raise ValueError(
            f"Jenis akun tidak dikenal: {account_type!r}. Pilihan: {list(CONTRACT_PRESETS)}"
        )
    preset = dict(CONTRACT_PRESETS[account_type])
    given = {"contract_size": contract_size, "min_lot": min_lot, "lot_step": lot_step}
    overridden = tuple(k for k, v in given.items() if v is not None)
    preset.update({k: float(v) for k, v in given.items() if v is not None})

    if commission_per_lot is None:
        commission = Config.commission_per_lot * preset["contract_size"] / CONTRACT_SIZE
    else:
        commission = float(commission_per_lot)
        overridden += ("commission_per_lot",)

    for name in ("contract_size", "min_lot", "lot_step"):
        value = preset[name]
        if not np.isfinite(value) or value <= 0:
            raise ValueError(f"{name} harus angka positif, bukan {value}")
    if not np.isfinite(commission) or commission < 0:
        raise ValueError(f"komisi per lot harus >= 0, bukan {commission}")
    if spread is None:
        spread = Config.spread
    else:
        spread = float(spread)
        overridden += ("spread",)
    if not np.isfinite(spread) or spread < 0:
        raise ValueError(f"spread harus >= 0, bukan {spread}")
    if not np.isclose(_round_lot(preset["min_lot"], preset["lot_step"]), preset["min_lot"],
                      rtol=0, atol=preset["lot_step"] * 1e-8):
        raise ValueError(
            f"min_lot {preset['min_lot']} harus kelipatan lot_step {preset['lot_step']}"
        )

    return ContractSpec(
        account_type=account_type,
        commission_per_lot=commission,
        spread=spread,
        overridden=overridden,
        **preset,
    )


@dataclass
class Setup:
    strategy: str
    side: int
    entry_ref: float  # perkiraan harga entry: ask untuk BUY, bid untuk SELL
    sl: float
    tp: float
    rr: float
    risk_dist: float
    lot: float
    risk_usd: float
    tradable: bool
    notes: list[str] = field(default_factory=list)
    # Keterjangkauan (TRADING_PLAN §3.2). `lot_raw` = lot sebelum dibulatkan;
    # `affordable` = lot hasil pembulatan >= lot minimum pada risiko target.
    lot_raw: float = 0.0
    min_lot: float = 0.01
    affordable: bool = True
    min_lot_risk_usd: float = 0.0
    min_lot_risk_pct: float = 0.0
    # False = RR dari perkiraan entry di bawah minimum (§5) atau SL sudah tersentuh spread.
    rr_ok: bool = True
    # Batas gap entry (breakout dan trend), harga bid di MT5. None = strategi tanpa batas gap.
    bid_min: float | None = None
    bid_max: float | None = None
    entry_rules: list[str] = field(default_factory=list)  # kosong bila setup tidak boleh dipakai

    @property
    def side_label(self) -> str:
        return "BUY" if self.side > 0 else "SELL"


@dataclass
class Brief:
    generated_at: pd.Timestamp
    bar_time: pd.Timestamp
    bar_time_wib: pd.Timestamp
    price: float
    session: str
    bias_h4: int
    bias_h1: int
    aligned: bool
    ema20: float
    ema50: float
    atr14: float
    adx14: float
    levels: dict
    setups: list[Setup]
    macro: MacroBias
    news: dict
    blackout: dict
    warnings: list[str]
    equity: float
    risk_pct: float
    contract: ContractSpec = field(default_factory=ContractSpec)

    def to_json(self) -> str:
        def encode(obj):
            if isinstance(obj, pd.Timestamp):
                return obj.isoformat()
            if isinstance(obj, (np.integer, np.floating)):
                return obj.item()
            return str(obj)

        payload = {
            "generated_at": self.generated_at,
            "bar_time_utc": self.bar_time,
            "bar_time_wib": self.bar_time_wib,
            "price": self.price,
            "session": self.session,
            "bias": {"h4": self.bias_h4, "h1": self.bias_h1, "aligned": self.aligned},
            "indicators": {
                "ema20": self.ema20,
                "ema50": self.ema50,
                "atr14": self.atr14,
                "adx14": self.adx14,
            },
            "levels": self.levels,
            "setups": [asdict(s) for s in self.setups],
            "macro": {
                "score": self.macro.score,
                "side": self.macro.side,
                "label": self.macro.label,
                "strength": self.macro.strength,
                "readings": [asdict(r) for r in self.macro.readings],
            },
            "news": self.news,
            "blackout": self.blackout,
            "warnings": self.warnings,
            "account": {
                "equity": self.equity,
                "risk_pct": self.risk_pct,
                "contract": asdict(self.contract),
            },
        }
        return json.dumps(payload, indent=2, default=encode, ensure_ascii=False)


BIAS_LABEL = {1: "bullish", -1: "bearish", 0: "netral"}


def _key_levels(df: pd.DataFrame, price: float) -> dict:
    """Level yang wajib diisi di jurnal sebelum lihat setup (TRADING_PLAN §4)."""
    local = df.index.tz_convert(WIB)
    days = pd.Index(local.date)
    today = days[-1]

    levels: dict = {}

    prev_days = days[days < today]
    if len(prev_days):
        yesterday = prev_days[-1]
        mask = days == yesterday
        levels["prev_day_high"] = float(df["high"][mask].max())
        levels["prev_day_low"] = float(df["low"][mask].min())

    today_mask = days == today
    asia = today_mask & (df["session"] == "asia").to_numpy()
    if asia.any():
        levels["asia_high"] = float(df["high"][asia].max())
        levels["asia_low"] = float(df["low"][asia].min())

    levels["swing_high"] = float(swing_high(df).iat[-1])
    levels["swing_low"] = float(swing_low(df).iat[-1])
    levels["round_above"] = float(np.ceil(price / ROUND_STEP) * ROUND_STEP)
    levels["round_below"] = float(np.floor(price / ROUND_STEP) * ROUND_STEP)

    return {k: v for k, v in levels.items() if not (isinstance(v, float) and np.isnan(v))}


def _blackout_status(news: dict, now: pd.Timestamp) -> dict:
    """Cek apakah `now` jatuh di dalam window blackout salah satu event kalender.

    Window default §7: 15 menit sebelum sampai 15 menit sesudah. Tiap event boleh
    menimpanya lewat field `before_min` / `after_min` (FOMC: 30/60).
    """
    active, upcoming = [], []

    for event in news.get("calendar", []):
        stamp = event.get("when_utc")
        if not stamp:
            continue
        when = pd.Timestamp(stamp)
        when = when.tz_localize("UTC") if when.tzinfo is None else when.tz_convert("UTC")

        before = int(event.get("before_min", 15))
        after = int(event.get("after_min", 15))
        start, end = when - pd.Timedelta(minutes=before), when + pd.Timedelta(minutes=after)

        entry = {
            "event": event.get("event", "?"),
            "impact": event.get("impact", "high"),
            "when_utc": when.isoformat(),
            "when_wib": when.tz_convert(WIB).strftime("%Y-%m-%d %H:%M WIB"),
            "window": f"{start.tz_convert(WIB):%H:%M}–{end.tz_convert(WIB):%H:%M} WIB",
            "minutes_away": round((when - now).total_seconds() / 60),
        }

        if start <= now <= end:
            active.append(entry)
        elif now < start:
            upcoming.append(entry)

    upcoming.sort(key=lambda e: e["minutes_away"])
    return {"active": active, "upcoming": upcoming[:5], "is_blackout": bool(active)}


def _sen(price: float, direction: int) -> float:
    """Bulatkan harga ke 0,01 ke arah `direction`. Harga yang sudah pas di 0,01 tidak bergeser."""
    cents = price * 100
    return (math.ceil(cents - 1e-6) if direction > 0 else math.floor(cents + 1e-6)) / 100


def _plan(row, side: int, close: float, contract: ContractSpec, min_rr: float):
    """Entry, SL, TP dan RR yang ditampilkan, dari `engine.plan_entry`.

    Harga dibulatkan ke 0,01, yaitu angka yang diketik di MT5 dan jurnal, lalu RR dihitung
    ulang dari harga bulat itu. Pembulatannya selalu ke arah yang tidak memperindah RR: entry
    lebih buruk, SL menjauh, TP level tetap mendekat. TP kelipatan jarak SL dibulatkan menjauh
    supaya RR-nya tidak jatuh ke 1,4995."""
    pakai = dict(spread=contract.spread, min_rr=min_rr)
    tp_rr, tp_level = (float(row.get(c, np.nan)) for c in ("tp_rr", "tp_level"))
    entry = plan_entry(side, close, row["sl"], row["tp"], **pakai).entry
    bid = close + (_sen(entry, side) - entry)
    sl = _sen(float(row["sl"]), -side)
    tp = plan_entry(side, bid, sl, float(row["tp"]), tp_rr=tp_rr, tp_level=tp_level, **pakai).tp
    tp = _sen(tp, side if np.isfinite(tp_rr) else -side)
    return sl, plan_entry(side, bid, sl, tp, **pakai)


def _bid_range(close: float, atr_value: float) -> tuple[float, float]:
    """Rentang bid yang masih diterima batas gap backtester, dua arah, dibulatkan ke dalam."""
    limit = Config().max_entry_gap_atr * atr_value
    return _sen(close - limit, 1), _sen(close + limit, -1)


def _entry_rules(side: int, sl: float, tp_rr: float, tp_level: float, bids, lot: float,
                 far_lot: float) -> list[str]:
    """Petunjuk saat entry manual. Keputusan owner 25 Des 2026: batas gap berlaku dua arah, dan
    TP kelipatan jarak SL dihitung ulang dari entry nyata, seperti backtester."""
    rules = []
    if bids:
        rules.append(
            f"Masuk hanya bila harga bid di MT5 antara {bids[0]:,.2f} dan {bids[1]:,.2f} "
            f"({Config().max_entry_gap_atr:g} × ATR dari close). Di luar itu lewati, ke arah mana pun."
        )
    if np.isfinite(tp_rr):
        jarak, tanda, arah = ("entry − SL", "+", "atas") if side > 0 else ("SL − entry", "−", "bawah")
        swing = (
            f", atau swing {_sen(tp_level, side):,.2f} bila lebih jauh" if np.isfinite(tp_level) else ""
        )
        rules.append(
            f"Hitung TP dari harga entry nyata: entry {tanda} {tp_rr:g} × ({jarak}), dibulatkan ke "
            f"{arah} ke 0.01{swing}. SL tetap {sl:,.2f}."
        )
    else:
        rules.append(
            "TP adalah level tetap, jangan digeser. Hitung ulang RR dari harga entry nyata; "
            f"di bawah {MIN_RR:g} berarti lewati."
        )
    if far_lot < lot:
        rules.append(
            f"Kalau entry lebih jauh dari SL daripada perkiraan, pakai {far_lot:g} lot, bukan {lot:g}."
            if far_lot > 0 else
            "Kalau entry lebih jauh dari SL daripada perkiraan, lewati: lot minimum bisa melebihi risiko target."
        )
    return rules


def _evaluate(
    df: pd.DataFrame,
    names: list[str],
    equity: float,
    risk_pct: float,
    contract: ContractSpec,
    undersized: str,
) -> list[Setup]:
    """Jalankan tiap strategi dan ambil sinyal pada bar terakhir yang sudah close.

    Semua angka lot dan risiko datang dari `engine.size_position` — fungsi yang
    sama dengan backtester. Di sini tidak ada rumus sizing sendiri.
    """
    setups: list[Setup] = []
    last = df.index[-1]
    sizing = dict(
        min_lot=contract.min_lot,
        lot_step=contract.lot_step,
        contract_size=contract.contract_size,
    )

    for name in names:
        strategy = REGISTRY[name]()
        sig = strategy.generate(df)
        row = sig.loc[last]
        side = int(row["side"])
        if side == 0:
            continue

        min_rr = getattr(strategy, "min_rr", MIN_RR)
        sl, plan = _plan(row, side, float(df["close"].iat[-1]), contract, min_rr)
        entry_ref, tp, risk_dist, rr = (round(float(x), 8) for x in (plan.entry, plan.tp, plan.risk_dist, plan.rr))
        sizing["cost_per_lot"] = contract.sizing_cost(side)
        bids = None
        if getattr(strategy, "entry_gap_limited", False):
            bids = _bid_range(float(df["close"].iat[-1]), float(df["atr"].iat[-1]))

        lot, risk_usd = size_position(
            equity, risk_dist, risk_pct=risk_pct, undersized_policy=undersized, **sizing
        )
        # Terjangkau = muat di lot minimum pada risiko target, apa pun kebijakan
        # --undersized. Memaksa lot minimum tidak membuat setup jadi terjangkau.
        fit_lot, _ = size_position(
            equity, risk_dist, risk_pct=risk_pct, undersized_policy="skip", **sizing
        )
        affordable = fit_lot > 0
        # Risiko nyata kalau terpaksa memakai lot minimum: minta lot 0 dengan
        # kebijakan "min", sehingga engine selalu mengembalikan tepat min_lot.
        _, min_risk_usd = size_position(
            equity, risk_dist, risk_pct=0.0, undersized_policy="min", **sizing
        )
        min_risk_pct = min_risk_usd / equity * 100 if equity > 0 else 0.0
        lot_raw = ideal_lot(
            equity, risk_dist, risk_pct,
            cost_per_lot=sizing["cost_per_lot"], contract_size=contract.contract_size,
        )

        rules = []
        if affordable and plan.valid:
            # Entry terjauh dari SL yang masih boleh: ask di bid_max untuk BUY, bid_min untuk SELL.
            far_entry = entry_ref if not bids else bids[1] + contract.spread if side > 0 else bids[0]
            far_dist = round(side * (far_entry - sl), 8)
            far_lot, _ = size_position(
                equity, far_dist, risk_pct=risk_pct, undersized_policy="skip", **sizing
            )
            tp_rr, tp_level = (float(row.get(c, np.nan)) for c in ("tp_rr", "tp_level"))
            rules = _entry_rules(side, sl, tp_rr, tp_level, bids, lot, far_lot)

        min_lot = contract.min_lot
        notes = []
        if not plan.sl_safe:
            notes.append(
                "LEWATI: dengan spread sebesar ini SL sudah tersentuh di saat entry (TRADING_PLAN §3.4)."
            )
        elif not plan.valid:
            notes.append(
                f"LEWATI: RR dari perkiraan entry {rr:.2f}, di bawah minimum {min_rr:g} "
                "(TRADING_PLAN §5). Jangan menggeser TP atau SL supaya angkanya muat."
            )
        if not affordable:
            notes.append(
                f"TIDAK TERJANGKAU: risiko {risk_pct}% butuh {lot_raw:.4f} lot, di bawah "
                f"lot minimum {min_lot:g}. Di lot minimum risiko nyata ${min_risk_usd:.2f} "
                f"({min_risk_pct:.2f}% equity) — melanggar TRADING_PLAN §3.2. "
                "Lewati setup ini; jangan menaikkan risiko atau mempersempit SL."
            )
            if lot > 0:
                notes.append(
                    f"--undersized min memaksa {lot:g} lot. Angka itu hanya untuk "
                    "informasi, bukan izin entry."
                )
        elif lot == min_lot:
            notes.append(
                f"Di lot minimum: partial close di +1R tidak bisa dieksekusi, "
                f"risiko riil ${risk_usd:.2f} ({risk_usd / equity * 100:.2f}% equity)."
            )

        setups.append(
            Setup(
                strategy=name,
                side=side,
                entry_ref=entry_ref,
                sl=sl,
                tp=tp,
                rr=rr,
                risk_dist=risk_dist,
                lot=lot,
                risk_usd=risk_usd,
                tradable=affordable and plan.valid,
                notes=notes,
                lot_raw=lot_raw,
                min_lot=min_lot,
                affordable=affordable,
                min_lot_risk_usd=min_risk_usd,
                min_lot_risk_pct=min_risk_pct,
                rr_ok=plan.valid,
                bid_min=bids[0] if bids else None,
                bid_max=bids[1] if bids else None,
                entry_rules=rules,
            )
        )

    return setups


def build(
    df: pd.DataFrame,
    macro_readings: list[MacroReading] | None = None,
    news: dict | None = None,
    equity: float = 1000.0,
    risk_pct: float = 1.0,
    undersized: str = "skip",
    strategies: list[str] | None = None,
    now: pd.Timestamp | None = None,
    contract: ContractSpec | None = None,
) -> Brief:
    """Susun briefing dari data M15 mentah.

    `df` harus ber-index UTC dan berisi bar yang **sudah close** — pemanggil
    bertanggung jawab membuang bar yang masih berjalan (lihat `drop_forming_bar`).
    """
    news = news or {}
    macro_readings = macro_readings or []
    names = strategies or list(REGISTRY)
    now = now or pd.Timestamp.utcnow().tz_localize("UTC")
    contract = contract or contract_spec("standard")

    df = add_session(df)
    df["atr"] = atr(df, 14)

    last = df.index[-1]
    price = float(df["close"].iat[-1])

    bias_h4 = int(htf_bias(df, "4h").iat[-1])
    bias_h1 = int(htf_bias(df, "1h").iat[-1])
    aligned = bias_h4 == bias_h1 != 0

    setups = _evaluate(df, names, equity, risk_pct, contract, undersized)
    macro = assess(macro_readings)
    blackout = _blackout_status(news, now)

    warnings: list[str] = []

    if blackout["is_blackout"]:
        events = ", ".join(e["event"] for e in blackout["active"])
        warnings.append(
            f"BLACKOUT BERITA aktif ({events}). TRADING_PLAN §7: flat — tidak ada "
            "entry baru, tidak ada posisi terbuka."
        )
    elif blackout["upcoming"] and blackout["upcoming"][0]["minutes_away"] <= 60:
        nxt = blackout["upcoming"][0]
        warnings.append(
            f"{nxt['event']} tinggal {nxt['minutes_away']} menit lagi "
            f"({nxt['when_wib']}). Blackout mulai {nxt['window'].split('–')[0]}."
        )

    session = str(df["session"].iat[-1])
    if session == "off":
        warnings.append(
            "Di luar jam sesi (TRADING_PLAN §2). Setup apa pun di luar sesi tidak sah."
        )

    if not aligned and bias_h4 != 0 and bias_h1 != 0:
        warnings.append(
            f"H4 {BIAS_LABEL[bias_h4]} vs H1 {BIAS_LABEL[bias_h1]} — berlawanan. "
            "TRADING_PLAN §4: hanya Strategi C (smc) yang boleh dipakai, dan hanya di level kunci."
        )

    for setup in setups:
        if conflicts(macro, setup.side):
            warnings.append(
                f"Setup {setup.strategy} {setup.side_label}, tapi {macro.label.lower()} "
                f"({macro.strength}). Konteks melawan — bukan pembatal otomatis, "
                "tapi alasan untuk menuntut checklist yang bersih."
            )

    if contract.is_preset_cent:
        warnings.append(
            "Spesifikasi cent memakai preset ILUSTRASI (1 lot = 1 oz dalam USD). "
            "Cek kontrak, lot minimum, dan lot step akun cent/micro broker, lalu isi "
            "--contract-size/--min-lot/--lot-step dari spesifikasi itu (amandemen 01 §2)."
        )

    stale_min = (now - last).total_seconds() / 60
    if stale_min > 45:
        warnings.append(
            f"Data terakhir berumur {stale_min:.0f} menit. Export ulang dari MT5 "
            "sebelum memakai briefing ini untuk keputusan."
        )

    return Brief(
        generated_at=now,
        bar_time=last,
        bar_time_wib=last.tz_convert(WIB),
        price=price,
        session=session,
        bias_h4=bias_h4,
        bias_h1=bias_h1,
        aligned=aligned,
        ema20=float(ema(df["close"], 20).iat[-1]),
        ema50=float(ema(df["close"], 50).iat[-1]),
        atr14=float(df["atr"].iat[-1]),
        adx14=float(adx(df, 14).iat[-1]),
        levels=_key_levels(df, price),
        setups=setups,
        macro=macro,
        news=news,
        blackout=blackout,
        warnings=warnings,
        equity=equity,
        risk_pct=risk_pct,
        contract=contract,
    )


def drop_forming_bar(df: pd.DataFrame, now: pd.Timestamp | None = None) -> pd.DataFrame:
    """Buang bar M15 terakhir kalau periodenya belum selesai.

    Export MT5 hampir selalu menyertakan candle yang sedang berjalan. Sinyal dari
    bar setengah jadi tidak bisa dipercaya: harga close-nya masih berubah.
    """
    if df.empty:
        return df
    now = now or pd.Timestamp.utcnow().tz_localize("UTC")
    if df.index[-1] + pd.Timedelta(minutes=15) > now:
        return df.iloc[:-1]
    return df


def load_news(path: str | Path | None) -> dict:
    """Muat berkas berita/kalender JSON. Lihat docs/BRIEFING.md untuk formatnya."""
    if not path:
        return {}
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("Berkas berita harus berupa objek JSON dengan kunci 'calendar'/'headlines'")
    return data
