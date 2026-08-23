from typing import Any

from app.market.market_data import MarketDataEngine


class BenchmarkEngine:
    """
    V56.9 benchmark-data provider.

    Provides market and sector benchmark packages without
    embedding benchmark-specific logic inside MarketDataEngine.
    """

    MARKET_BENCHMARK = "NSE:NIFTY 50"

    def __init__(
        self,
        market_data: MarketDataEngine | None = None,
    ) -> None:
        self.market_data = (
            market_data
            if market_data is not None
            else MarketDataEngine()
        )

    def get_market_benchmark(
        self,
        from_date: str,
        to_date: str,
    ) -> dict[str, Any]:
        """Return the NIFTY 50 benchmark package."""

        return self.market_data.get_v56_data_package_with_quality(
            self.MARKET_BENCHMARK,
            from_date,
            to_date,
        )

    def get_sector_benchmark(
        self,
        sector_instrument: str,
        from_date: str,
        to_date: str,
    ) -> dict[str, Any]:
        """Return a sector-index benchmark package."""

        return self.market_data.get_v56_data_package_with_quality(
            sector_instrument,
            from_date,
            to_date,
        )
