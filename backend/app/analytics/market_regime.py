from typing import Any


class MarketRegimeEngine:
    """
    AlphaTrader V56.9 Market Regime Engine.

    Determines the broad market environment using NIFTY
    multi-timeframe structure, momentum and volume evidence.

    This engine does not place trades.
    """

    def analyze(
        self,
        market_data: dict[str, Any],
    ) -> dict[str, Any]:

        historical = market_data.get(
            "historical",
            {}
        )

        timeframe_data = {
            "5m": historical.get("5m", []),
            "1h": historical.get("1h", []),
            "4h": historical.get("4h", []),
            "1d": historical.get("1d", []),
        }

        bullish = 0
        bearish = 0
        evidence = []

        # --------------------------------------------------
        # Multi-timeframe price structure
        # --------------------------------------------------

        for timeframe, candles in timeframe_data.items():

            if len(candles) < 2:
                continue

            previous = candles[-2]
            current = candles[-1]

            previous_close = float(
                previous.get("close", 0)
            )
            current_close = float(
                current.get("close", 0)
            )

            if previous_close <= 0:
                continue

            change_pct = (
                (current_close / previous_close) - 1
            ) * 100

            if change_pct > 0:
                bullish += 1
            elif change_pct < 0:
                bearish += 1

            evidence.append({
                "timeframe": timeframe,
                "change_pct": round(
                    change_pct,
                    3,
                ),
            })

        # --------------------------------------------------
        # Determine regime
        # --------------------------------------------------

        if bullish >= 3 and bullish > bearish:
            regime = "BULLISH"

        elif bearish >= 3 and bearish > bullish:
            regime = "BEARISH"

        else:
            regime = "NEUTRAL"

        # --------------------------------------------------
        # Confidence
        # --------------------------------------------------

        total = bullish + bearish

        if total:
            confidence = (
                max(bullish, bearish) / total
            )
        else:
            confidence = 0.0

        return {
            "status": "OK",
            "regime": regime,
            "confidence": round(
                confidence,
                3,
            ),
            "bullish_timeframes": bullish,
            "bearish_timeframes": bearish,
            "timeframe_evidence": evidence,
        }
