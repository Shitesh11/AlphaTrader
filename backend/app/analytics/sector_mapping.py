from typing import Any


# V56.9 sector benchmark mapping.
#
# Keep this mapping explicit and reviewable.
# The benchmark instrument must be a valid Kite instrument.
#
# If a stock has no confidently assigned benchmark,
# return None rather than inventing one.

SECTOR_BENCHMARKS: dict[str, str] = {
    # Technology / electronics / manufacturing
    "KAYNES": "NSE:NIFTY INDIA MFG",

    # Capital goods / industrials
    "CGPOWER": "NSE:NIFTY INDIA MFG",
    "SCHNEIDER": "NSE:NIFTY INDIA MFG",
    "KIRLOSENG": "NSE:NIFTY INDIA MFG",

    # Technology / IT
    "NETWEB": "NSE:NIFTY IT",
    "COFORGE": "NSE:NIFTY IT",

    # Financial / internet
    "NAUKRI": "NSE:NIFTY IT",

    # Power / infrastructure
    "APARINDS": "NSE:NIFTY INDIA MFG",
}


def get_sector_benchmark(instrument: str) -> str | None:
    """
    Return the configured sector benchmark for an instrument.

    Accepts:
        NSE:KAYNES
        KAYNES
    """

    symbol = instrument.split(":", 1)[-1]

    return SECTOR_BENCHMARKS.get(symbol)


def sector_mapping() -> dict[str, Any]:
    """Return the complete V56.9 sector mapping."""

    return dict(SECTOR_BENCHMARKS)
