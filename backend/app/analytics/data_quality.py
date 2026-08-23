from datetime import datetime, timezone
from typing import Any


class DataQualityGate:
    """
    Validates whether market data is sufficiently complete
    for AlphaTrader V56.9 analysis.
    """

    REQUIRED_TIMEFRAMES = ("5m", "1h", "4h", "1d")

    def evaluate(self, data: dict[str, Any]) -> dict[str, Any]:
        issues: list[str] = []
        checks: dict[str, bool] = {}

        # --------------------------------------------------
        # Quote
        # --------------------------------------------------

        quote = data.get("quote") or {}

        checks["quote"] = bool(quote)

        if not quote:
            issues.append("Live market quote unavailable.")

        # --------------------------------------------------
        # LTP
        # --------------------------------------------------

        checks["ltp"] = quote.get("last_price") is not None

        if not checks["ltp"]:
            issues.append("Current LTP unavailable.")

        # --------------------------------------------------
        # Historical data
        # --------------------------------------------------

        historical = data.get("historical") or {}

        for timeframe in self.REQUIRED_TIMEFRAMES:
            candles = historical.get(timeframe) or []

            checks[timeframe] = len(candles) > 0

            if not checks[timeframe]:
                issues.append(
                    f"{timeframe} historical data unavailable."
                )

        # --------------------------------------------------
        # Volume
        # --------------------------------------------------

        candles_1d = historical.get("1d") or []

        volume_available = any(
            candle.get("volume") is not None
            for candle in candles_1d
        )

        checks["volume"] = volume_available

        if not volume_available:
            issues.append("Historical volume unavailable.")

        # --------------------------------------------------
        # Order book / market depth
        # --------------------------------------------------

        depth = quote.get("depth")

        checks["order_book"] = bool(depth)

        if not depth:
            issues.append("Market depth/order book unavailable.")

        # --------------------------------------------------
        # Instrument metadata
        # --------------------------------------------------

        metadata = data.get("metadata") or {}

        checks["instrument_metadata"] = bool(
            metadata.get("instrument_token")
        )

        if not checks["instrument_metadata"]:
            issues.append("Instrument metadata unavailable.")

        # --------------------------------------------------
        # Final decision
        # --------------------------------------------------

        passed = len(issues) == 0

        return {
            "passed": passed,
            "status": "PASS" if passed else "DATA_INSUFFICIENT",
            "checks": checks,
            "issues": issues,
            "checked_at": datetime.now(
                timezone.utc
            ).isoformat(),
        }
