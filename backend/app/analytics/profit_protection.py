from typing import Any


class ProfitProtectionEngine:
    """
    AlphaTrader V56.9 Profit Protection Engine.

    Converts technical/exhaustion/distribution evidence into
    a risk-management action.

    This engine does NOT place trades.
    """

    def evaluate(
        self,
        holding: dict[str, Any],
        technical: dict[str, Any],
        relative_strength: dict[str, Any],
        distribution: dict[str, Any],
    ) -> dict[str, Any]:

        quantity = float(holding.get("quantity", 0))
        average_price = float(
            holding.get("average_price", 0)
        )

        current_price = holding.get("current_price")

        if current_price is None:
            return {
                "status": "DATA_INSUFFICIENT",
                "action": "WAIT",
                "reason": "Current price unavailable.",
            }

        current_price = float(current_price)

        if average_price <= 0:
            return {
                "status": "DATA_INSUFFICIENT",
                "action": "WAIT",
                "reason": "Average acquisition price unavailable.",
            }

        # --------------------------------------------------
        # Profit position
        # --------------------------------------------------

        pnl_pct = (
            (current_price / average_price) - 1
        ) * 100

        pnl_value = (
            current_price - average_price
        ) * quantity

        # --------------------------------------------------
        # Distribution state
        # --------------------------------------------------

        distribution_state = distribution.get(
            "state",
            "NO_CLEAR_DISTRIBUTION",
        )

        protection_level = distribution.get(
            "profit_protection_level",
            "LOW",
        )

        exhaustion_score = float(
            distribution.get("exhaustion_score", 0)
        )

        distribution_score = float(
            distribution.get("distribution_score", 0)
        )

        # --------------------------------------------------
        # Relative strength
        # --------------------------------------------------

        rs_overall = (
            relative_strength
            .get("relative_strength", {})
            .get("overall", {})
        )

        rs_signal = rs_overall.get(
            "signal",
            "UNKNOWN",
        )

        # --------------------------------------------------
        # Daily trend
        # --------------------------------------------------

        daily = (
            technical
            .get("timeframes", {})
            .get("1d", {})
        )

        daily_trend = daily.get(
            "trend",
            "UNKNOWN",
        )

        # --------------------------------------------------
        # Decision
        # --------------------------------------------------

        action = "HOLD"
        reason = "No significant profit-protection trigger."

        # Active distribution + meaningful profit.
        if (
            distribution_state == "ACTIVE_DISTRIBUTION"
            and pnl_pct >= 10
        ):
            action = "PARTIAL_BOOK"
            reason = (
                "Active distribution detected while the position "
                "has a meaningful unrealized gain."
            )

        # Strong distribution but small profit / no profit.
        elif (
            distribution_state == "ACTIVE_DISTRIBUTION"
            and pnl_pct < 10
        ):
            action = "REDUCE"
            reason = (
                "Active distribution detected without sufficient "
                "profit cushion."
            )

        # Momentum exhaustion.
        elif (
            distribution_state == "MOMENTUM_EXHAUSTION"
            and pnl_pct >= 15
        ):
            action = "TIGHTEN"
            reason = (
                "Momentum exhaustion detected with substantial "
                "unrealized profit."
            )

        elif (
            distribution_state == "MOMENTUM_EXHAUSTION"
            and pnl_pct >= 5
        ):
            action = "TIGHTEN"
            reason = (
                "Momentum exhaustion detected with a positive "
                "profit position."
            )

        # Weak RS + trend deterioration.
        elif (
            rs_signal == "WEAK"
            and daily_trend == "DOWN"
        ):
            action = "REDUCE"
            reason = (
                "Weak relative strength combined with a declining "
                "daily trend."
            )

        # Normal pullback.
        elif distribution_state == "NORMAL_PULLBACK":
            action = "HOLD"
            reason = (
                "Evidence is consistent with a normal pullback; "
                "no profit-distribution trigger."
            )

        # --------------------------------------------------
        # Protection score
        # --------------------------------------------------

        protection_score = 0

        protection_score += min(
            4,
            int(distribution_score / 2),
        )

        protection_score += min(
            3,
            int(exhaustion_score / 3),
        )

        if rs_signal == "WEAK":
            protection_score += 2

        if daily_trend == "DOWN":
            protection_score += 1

        protection_score = min(
            10,
            protection_score,
        )

        return {
            "status": "OK",
            "action": action,
            "protection_score": protection_score,
            "pnl_pct": round(pnl_pct, 3),
            "pnl_value": round(pnl_value, 2),
            "quantity": quantity,
            "average_price": average_price,
            "current_price": current_price,
            "distribution_state": distribution_state,
            "protection_level": protection_level,
            "exhaustion_score": exhaustion_score,
            "distribution_score": distribution_score,
            "relative_strength": rs_signal,
            "daily_trend": daily_trend,
            "reason": reason,
        }
