from typing import Any
from app.analytics.benchmark import BenchmarkEngine
from app.analytics.sector_mapping import get_sector_benchmark

class RelativeStrengthBreakoutEngine:
    """
    V56.9 Relative Strength and Breakout analysis.

    Requires:
    - Stock OHLCV candles
    - Optional market benchmark candles
    - Optional sector benchmark candles

    This module produces evidence only. It does not issue
    BUY/SELL decisions.
    """

    def analyze(
        self,
        stock_data: dict[str, Any],
        market_data: dict[str, Any] | None = None,
        sector_data: dict[str, Any] | None = None,
    ) -> dict[str, Any]:

        historical = stock_data.get("historical", {})

        result = {
            "instrument": stock_data.get("instrument"),
            "relative_strength": {},
            "breakout": {},
        }

        # --------------------------------------------------
        # Relative strength
        # --------------------------------------------------

        result["relative_strength"] = self._relative_strength(
            historical=historical,
            market_data=market_data,
            sector_data=sector_data,
        )

        # --------------------------------------------------
        # Breakout analysis
        # --------------------------------------------------

        result["breakout"] = self._breakout_analysis(
            historical
        )

        return result

    def analyze_with_benchmarks(
        self,
        instrument: str,
        stock_data: dict[str, Any],
        from_date: str,
        to_date: str,
        market_data: dict[str, Any] | None = None,
        sector_data: dict[str, Any] | None = None,
    ) -> dict[str, Any]:

        """
        Run relative-strength analysis using supplied benchmark data.

        Benchmark data may be pre-fetched and cached by the caller.
        If not supplied, fetch it through BenchmarkEngine.
        """

        if market_data is None:
            market_engine = BenchmarkEngine()
            market_data = market_engine.get_market_benchmark(
                from_date,
                to_date,
            )

        sector_instrument = get_sector_benchmark(instrument)

        if (
            sector_data is None
            and sector_instrument
        ):
            market_engine = BenchmarkEngine()
            sector_data = market_engine.get_sector_benchmark(
                sector_instrument,
                from_date,
                to_date,
            )

        result = self.analyze(
            stock_data=stock_data,
            market_data=market_data,
            sector_data=sector_data,
        )

        result["benchmark_context"] = {
            "market": "NSE:NIFTY 50",
            "sector": sector_instrument,
        }

        return result
    # ======================================================
    # Relative Strength
    # ======================================================

    def _relative_strength(
        self,
        historical: dict[str, Any],
        market_data: dict[str, Any] | None,
        sector_data: dict[str, Any] | None,
    ) -> dict[str, Any]:

        result = {
            "market": self._compare_against_benchmark(
                historical,
                market_data,
            ),
            "sector": self._compare_against_benchmark(
                historical,
                sector_data,
            ),
        }

        market = result["market"]
        sector = result["sector"]

        available = [
            x
            for x in (market, sector)
            if x.get("status") == "OK"
        ]

        if not available:
            result["overall"] = {
                "status": "INSUFFICIENT_DATA",
                "signal": "UNKNOWN",
            }

        else:
            outperformance_count = sum(
                1
                for x in available
                if x.get("outperforming")
            )

            underperformance_count = sum(
                1
                for x in available
                if x.get("outperforming") is False
            )

            if (
                outperformance_count == len(available)
            ):
                signal = "STRONG"
            elif underperformance_count == len(available):
                signal = "WEAK"
            else:
                signal = "MIXED"

            result["overall"] = {
                "status": "OK",
                "signal": signal,
                "benchmarks_available": len(available),
            }

        return result

    def _compare_against_benchmark(
        self,
        stock_historical: dict[str, Any],
        benchmark_data: dict[str, Any] | None,
    ) -> dict[str, Any]:

        if not benchmark_data:
            return {
                "status": "NOT_PROVIDED",
                "outperforming": None,
            }

        stock_candles = stock_historical.get("1d", [])
        benchmark_candles = (
            benchmark_data.get("historical", {}).get("1d", [])
        )

        stock_return = self._return(
            stock_candles,
            min_periods=20,
        )

        benchmark_return = self._return(
            benchmark_candles,
            min_periods=20,
        )

        if stock_return is None or benchmark_return is None:
            return {
                "status": "INSUFFICIENT_DATA",
                "outperforming": None,
            }

        relative_return = stock_return - benchmark_return

        return {
            "status": "OK",
            "stock_return_pct": round(stock_return, 3),
            "benchmark_return_pct": round(
                benchmark_return,
                3,
            ),
            "relative_return_pct": round(
                relative_return,
                3,
            ),
            "outperforming": relative_return > 0,
        }

    # ======================================================
    # Breakout
    # ======================================================

    def _breakout_analysis(
        self,
        historical: dict[str, Any],
    ) -> dict[str, Any]:

        result = {}

        for timeframe in ("5m", "1h", "4h", "1d"):

            candles = historical.get(timeframe, [])

            result[timeframe] = (
                self._analyze_breakout(candles)
            )

        return result

    def _analyze_breakout(
        self,
        candles: list,
    ) -> dict[str, Any]:

        if len(candles) < 6:
            return {
                "status": "INSUFFICIENT_DATA",
                "breakout": "UNKNOWN",
            }

        closes = [
            float(c["close"])
            for c in candles
            if c.get("close") is not None
        ]

        highs = [
            float(c["high"])
            for c in candles
            if c.get("high") is not None
        ]

        volumes = [
            float(c.get("volume", 0))
            for c in candles
        ]

        if len(closes) < 6:
            return {
                "status": "INSUFFICIENT_DATA",
                "breakout": "UNKNOWN",
            }

        current_close = closes[-1]

        # Previous 20-candle high if available.
        lookback = min(
            len(highs) - 1,
            20,
        )

        previous_high = max(
            highs[-lookback - 1:-1]
        )

        breakout = current_close > previous_high

        # --------------------------------------------------
        # Volume confirmation
        # --------------------------------------------------

        volume_confirmed = False
        volume_ratio = None

        non_zero = [
            v
            for v in volumes
            if v > 0
        ]

        if len(non_zero) >= 6:
            current_volume = non_zero[-1]

            reference_volume = sum(
                non_zero[-6:-1]
            ) / len(non_zero[-6:-1])

            if reference_volume:
                volume_ratio = (
                    current_volume
                    / reference_volume
                )

                volume_confirmed = (
                    volume_ratio >= 1.5
                )

        if breakout and volume_confirmed:
            state = "CONFIRMED_BREAKOUT"

        elif breakout:
            state = "BREAKOUT_WITHOUT_VOLUME"

        else:
            state = "NO_BREAKOUT"

        return {
            "status": "OK",
            "breakout": breakout,
            "state": state,
            "current_close": current_close,
            "previous_high": previous_high,
            "distance_from_high_pct": round(
                (
                    current_close
                    / previous_high
                    - 1
                )
                * 100,
                3,
            ),
            "volume_ratio": (
                round(volume_ratio, 3)
                if volume_ratio is not None
                else None
            ),
            "volume_confirmed": volume_confirmed,
        }

    # ======================================================
    # Helpers
    # ======================================================

    @staticmethod
    def _return(
        candles: list,
        min_periods: int = 20,
    ) -> float | None:

        if len(candles) < min_periods:
            return None

        closes = [
            float(c["close"])
            for c in candles
            if c.get("close") is not None
        ]

        if len(closes) < min_periods:
            return None

        start = closes[-min_periods]
        end = closes[-1]

        if start == 0:
            return None

        return (end / start - 1) * 100
