from typing import Any


class ExhaustionDistributionEngine:
    """
    AlphaTrader V56.9 Distribution Detector / Profit Protection
    evidence engine.

    Distinguishes:
    - normal pullback
    - momentum exhaustion
    - active distribution
    - fundamental deterioration

    This module produces evidence and risk state.
    It does not independently issue a SELL order.
    """

    def analyze(
        self,
        data: dict[str, Any],
        technical: dict[str, Any],
        relative_strength: dict[str, Any],
    ) -> dict[str, Any]:

        quote = data.get("quote", {})
        historical = data.get("historical", {})

        signals: list[str] = []
        warnings: list[str] = []

        exhaustion_points = 0
        distribution_points = 0

        # --------------------------------------------------
        # Multi-timeframe trend
        # --------------------------------------------------

        timeframes = technical.get("timeframes", {})

        trends = {
            tf: timeframes.get(tf, {}).get("trend")
            for tf in ("5m", "1h", "4h", "1d")
        }

        down_count = sum(
            1
            for trend in trends.values()
            if trend == "DOWN"
        )

        mixed_count = sum(
            1
            for trend in trends.values()
            if trend == "MIXED"
        )

        if down_count >= 3:
            exhaustion_points += 2
            warnings.append(
                "Multi-timeframe trend deterioration."
            )

        elif down_count >= 2:
            exhaustion_points += 1

        # --------------------------------------------------
        # Relative strength
        # --------------------------------------------------

        rs_overall = (
            relative_strength
            .get("relative_strength", {})
            .get("overall", {})
        )

        rs_signal = rs_overall.get("signal")

        if rs_signal == "WEAK":
            distribution_points += 2
            warnings.append(
                "Relative strength is weak versus available benchmarks."
            )

        elif rs_signal == "MIXED":
            distribution_points += 1

        # --------------------------------------------------
        # Volume behavior
        # --------------------------------------------------

        volume_warning = False

        for timeframe in ("5m", "1h", "4h", "1d"):
            info = timeframes.get(timeframe, {})

            volume_state = info.get("volume_state")
            volume_ratio = info.get("volume_ratio")

            if (
                volume_state == "EXPANSION"
                and volume_ratio is not None
                and volume_ratio >= 1.5
            ):
                volume_warning = True

        if volume_warning:
            signals.append(
                "Elevated volume detected on at least one timeframe."
            )

        # --------------------------------------------------
        # Order-book pressure
        # --------------------------------------------------

        depth = quote.get("depth") or {}

        buy_levels = depth.get("buy") or []
        sell_levels = depth.get("sell") or []

        buy_quantity = sum(
            float(level.get("quantity", 0))
            for level in buy_levels
        )

        sell_quantity = sum(
            float(level.get("quantity", 0))
            for level in sell_levels
        )

        order_book_ratio = None

        if buy_quantity > 0:
            order_book_ratio = (
                sell_quantity / buy_quantity
            )

        if order_book_ratio is not None:

            if order_book_ratio >= 2.0:
                distribution_points += 2
                warnings.append(
                    "Sell-side order-book pressure is elevated."
                )

            elif order_book_ratio >= 1.4:
                distribution_points += 1

            elif order_book_ratio <= 0.7:
                signals.append(
                    "Buy-side order-book pressure is stronger."
                )

        # --------------------------------------------------
        # Price weakness with volume
        # --------------------------------------------------

        price_volume_warning = False

        for timeframe in ("5m", "1h", "4h", "1d"):
            info = timeframes.get(timeframe, {})

            change = info.get("change_pct")
            volume_ratio = info.get("volume_ratio")

            if (
                change is not None
                and volume_ratio is not None
                and change < 0
                and volume_ratio >= 1.5
            ):
                price_volume_warning = True

        if price_volume_warning:
            distribution_points += 2
            warnings.append(
                "Price weakness is accompanied by elevated volume."
            )

        # --------------------------------------------------
        # Breakout failure
        # --------------------------------------------------

        breakout_data = relative_strength.get(
            "breakout",
            {},
        )

        failed_breakout = False

        for timeframe in ("5m", "1h", "4h", "1d"):
            breakout = breakout_data.get(timeframe, {})

            if breakout.get("state") == "BREAKOUT_WITHOUT_VOLUME":
                exhaustion_points += 1

            if (
                breakout.get("breakout") is True
                and breakout.get("volume_confirmed") is False
            ):
                failed_breakout = True

        if failed_breakout:
            warnings.append(
                "Breakout evidence lacks volume confirmation."
            )

        # --------------------------------------------------
        # Determine state
        # --------------------------------------------------

        if distribution_points >= 4:
            state = "ACTIVE_DISTRIBUTION"

        elif exhaustion_points >= 3:
            state = "MOMENTUM_EXHAUSTION"

        elif (
            exhaustion_points >= 1
            and distribution_points <= 1
        ):
            state = "NORMAL_PULLBACK"

        else:
            state = "NO_CLEAR_DISTRIBUTION"

        # Fundamental deterioration cannot be inferred from
        # technical market data alone.
        fundamental_state = "UNKNOWN"

        # --------------------------------------------------
        # Scores
        # --------------------------------------------------

        exhaustion_score = min(
            10,
            exhaustion_points * 2,
        )

        distribution_score = min(
            10,
            distribution_points * 2,
        )

        # --------------------------------------------------
        # Profit Protection implication
        # --------------------------------------------------

        if state == "ACTIVE_DISTRIBUTION":
            protection = "HIGH"

        elif state == "MOMENTUM_EXHAUSTION":
            protection = "ELEVATED"

        elif state == "NORMAL_PULLBACK":
            protection = "NORMAL"

        else:
            protection = "LOW"

        return {
            "state": state,
            "fundamental_deterioration": fundamental_state,
            "exhaustion_score": exhaustion_score,
            "distribution_score": distribution_score,
            "profit_protection_level": protection,
            "order_book_sell_buy_ratio": (
                round(order_book_ratio, 3)
                if order_book_ratio is not None
                else None
            ),
            "signals": signals,
            "warnings": warnings,
            "trend_snapshot": trends,
        }
