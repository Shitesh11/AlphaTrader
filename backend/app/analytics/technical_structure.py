from typing import Any


class TechnicalStructureEngine:
    """
    Multi-timeframe technical analysis engine for AlphaTrader V56.9.

    Converts normalized Kite OHLCV data into structured technical
    signals without making a buy/sell decision.
    """

    TIMEFRAMES = ("5m", "1h", "4h", "1d")

    def analyze(self, data: dict[str, Any]) -> dict[str, Any]:
        historical = data.get("historical", {})

        result = {
            "instrument": data.get("instrument"),
            "timeframes": {},
            "alignment": {},
        }

        for timeframe in self.TIMEFRAMES:
            candles = historical.get(timeframe, [])

            result["timeframes"][timeframe] = self._analyze_timeframe(
                candles
            )

        result["alignment"] = self._calculate_alignment(
            result["timeframes"]
        )

        return result

    # ---------------------------------------------------------
    # Individual timeframe
    # ---------------------------------------------------------

    def _analyze_timeframe(self, candles: list) -> dict[str, Any]:
        if not candles:
            return {
                "status": "INSUFFICIENT_DATA",
                "candles": 0,
            }

        closes = [
            float(c["close"])
            for c in candles
            if c.get("close") is not None
        ]

        volumes = [
            float(c.get("volume", 0))
            for c in candles
        ]

        if not closes:
            return {
                "status": "INSUFFICIENT_DATA",
                "candles": len(candles),
            }

        last_close = closes[-1]

        # -----------------------------------------------------
        # Price change
        # -----------------------------------------------------

        if len(closes) >= 2:
            previous_close = closes[-2]
            change_pct = (
                (last_close - previous_close)
                / previous_close
                * 100
                if previous_close
                else 0
            )
        else:
            change_pct = 0

        # -----------------------------------------------------
        # Window return
        # -----------------------------------------------------

        lookback = min(len(closes), 10)

        if lookback >= 2:
            start_close = closes[-lookback]
            window_return_pct = (
                (last_close - start_close)
                / start_close
                * 100
                if start_close
                else 0
            )
        else:
            window_return_pct = 0

        # -----------------------------------------------------
        # Moving averages
        # -----------------------------------------------------

        sma_10 = self._sma(closes, 10)
        sma_20 = self._sma(closes, 20)
        sma_50 = self._sma(closes, 50)

        # -----------------------------------------------------
        # Trend
        # -----------------------------------------------------

        if len(closes) >= 3:
            recent = closes[-3:]
            rising = recent[0] < recent[1] < recent[2]
            falling = recent[0] > recent[1] > recent[2]
        else:
            rising = False
            falling = False

        if rising:
            trend = "UP"
        elif falling:
            trend = "DOWN"
        else:
            trend = "MIXED"

        # -----------------------------------------------------
        # MA structure
        # -----------------------------------------------------

        above_sma_10 = (
            sma_10 is not None and last_close > sma_10
        )

        above_sma_20 = (
            sma_20 is not None and last_close > sma_20
        )

        above_sma_50 = (
            sma_50 is not None and last_close > sma_50
        )

        # -----------------------------------------------------
        # Volume
        # -----------------------------------------------------

        volume_ratio = None

        non_zero_volumes = [
            v for v in volumes if v > 0
        ]

        if len(non_zero_volumes) >= 6:
            recent_volume = non_zero_volumes[-1]
            average_volume = sum(
                non_zero_volumes[-6:-1]
            ) / len(non_zero_volumes[-6:-1])

            if average_volume:
                volume_ratio = (
                    recent_volume / average_volume
                )

        if volume_ratio is None:
            volume_state = "UNKNOWN"
        elif volume_ratio >= 1.5:
            volume_state = "EXPANSION"
        elif volume_ratio <= 0.7:
            volume_state = "CONTRACTION"
        else:
            volume_state = "NORMAL"

        # -----------------------------------------------------
        # Breakout
        # -----------------------------------------------------

        breakout = "NONE"

        if len(closes) >= 6:
            prior_high = max(closes[-6:-1])
            prior_low = min(closes[-6:-1])

            if last_close > prior_high:
                breakout = "UP"
            elif last_close < prior_low:
                breakout = "DOWN"

        return {
            "status": "OK",
            "candles": len(candles),
            "last_close": last_close,
            "change_pct": round(change_pct, 3),
            "window_return_pct": round(
                window_return_pct,
                3,
            ),
            "trend": trend,
            "sma_10": sma_10,
            "sma_20": sma_20,
            "sma_50": sma_50,
            "above_sma_10": above_sma_10,
            "above_sma_20": above_sma_20,
            "above_sma_50": above_sma_50,
            "volume_ratio": (
                round(volume_ratio, 3)
                if volume_ratio is not None
                else None
            ),
            "volume_state": volume_state,
            "breakout": breakout,
        }

    # ---------------------------------------------------------
    # Alignment
    # ---------------------------------------------------------

    def _calculate_alignment(
        self,
        timeframes: dict[str, dict],
    ) -> dict[str, Any]:

        trends = {
            tf: timeframes.get(tf, {}).get("trend")
            for tf in self.TIMEFRAMES
        }

        up_count = sum(
            1 for trend in trends.values()
            if trend == "UP"
        )

        down_count = sum(
            1 for trend in trends.values()
            if trend == "DOWN"
        )

        if up_count >= 3:
            alignment = "BULLISH"
        elif down_count >= 3:
            alignment = "BEARISH"
        else:
            alignment = "MIXED"

        return {
            "alignment": alignment,
            "up_count": up_count,
            "down_count": down_count,
            "trends": trends,
        }

    # ---------------------------------------------------------
    # SMA
    # ---------------------------------------------------------

    @staticmethod
    def _sma(values: list[float], period: int):
        if len(values) < period:
            return None

        return round(
            sum(values[-period:]) / period,
            4,
        )
