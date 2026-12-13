"""Periksa waktu ketersediaan candle sintetis Phase 03B di memori."""

from datetime import timedelta

from xauusd.research.synthetic import FIXTURE_VERSION, fixtures


def main():
    bars = list(fixtures("london_expansion", 15))
    expected_open = bars[0].opens_at
    for bar in bars:
        if (bar.opens_at != expected_open
                or bar.closes_at != bar.opens_at + timedelta(minutes=15)
                or bar.available_at != bar.closes_at):
            raise ValueError(f"Waktu candle tidak sesuai pada {bar.opens_at}")
        expected_open = bar.closes_at

    print(f"SYNTHETIC london_expansion v{FIXTURE_VERSION} M15 | {len(bars)} candle")
    print(f"{bars[0].opens_at.isoformat()} -> {bars[-1].closes_at.isoformat()}")
    print("Hasil sintetis tidak memiliki nilai prediktif atau profitabilitas.")


if __name__ == "__main__":
    main()
