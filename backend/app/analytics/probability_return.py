from typing import Any


class ProbabilityReturnEngine:
    """
    AlphaTrader Probability × Return engine.

    Converts technical, relative-strength, breakout and
    risk evidence into a normalized opportunity estimate.

    Analytical only. No trading actions.
    """

    def evaluate(
        self,
        data: dict[str, Any],
        technical: dict[str, Any],
        relative_strength: dict[str, Any],
        distribution: dict[str, Any],
    ) -> dict[str, Any]:

        quote = data.get("quote", {})
        current_price = quote.get("last_price")

        if current_price is None:
            return {
                "status": "DATA_INSUFFICIENT",
                "score": None,
                "reason": "Current price unavailable.",
            }

        current_price = float(current_price)

        alignment = (
            technical
            .get("alignment", {})
            .get("alignment", "MIXED")
        )

        rs = (
            relative_strength
            .get("relative_strength", {})
            .get("overall", {})
            .get("signal", "UNKNOWN")
        )

        breakout_states = relative_strength.get(
            "breakout",
            {},
        )

        confirmed_breakouts = sum(
            1
            for tf in ("5m", "1h", "4h", "1d")
            if breakout_states
            .get(tf, {})
            .get("state") == "CONFIRMED_BREAKOUT"
        )

        exhaustion = float(
            distribution.get(
                "exhaustion_score",
                0,
            )
        )

        distribution_score = float(
            distribution.get(
                "distribution_score",
                0,
            )
        )

        distribution_state = distribution.get(
            "state",
            "NO_CLEAR_DISTRIBUTION",
        )

        # --------------------------------------------------
        # Probability
        # --------------------------------------------------

        probability = 0.50

        if alignment == "BULLISH":
            probability += 0.10
        elif alignment == "BEARISH":
            probability -= 0.10

        if rs == "STRONG":
            probability += 0.10
        elif rs == "WEAK":
            probability -= 0.10

        probability += min(
            0.10,
            confirmed_breakouts * 0.025,
        )

        probability -= min(
            0.15,
            exhaustion * 0.015,
        )

        # Distribution penalty is applied only when the
        # distribution engine identifies an actual risk state.
        if distribution_state == "ACTIVE_DISTRIBUTION":
            probability -= min(
                0.15,
                distribution_score * 0.015,
            )
        elif distribution_state == "MOMENTUM_EXHAUSTION":
            probability -= min(
                0.10,
                distribution_score * 0.0075,
            )

        probability = max(
            0.20,
            min(
                0.80,
                probability,
            ),
        )

        # --------------------------------------------------
        # Expected upside
        # --------------------------------------------------

        upside = 5.0

        if alignment == "BULLISH":
            upside += 3.0

        if rs == "STRONG":
            upside += 3.0

        upside += confirmed_breakouts * 1.5

        # --------------------------------------------------
        # Expected downside
        # --------------------------------------------------

        downside = 4.0

        if alignment == "BEARISH":
            downside += 3.0

        if rs == "WEAK":
            downside += 2.0

        downside += exhaustion * 0.5

        if distribution_state == "ACTIVE_DISTRIBUTION":
            downside += distribution_score * 0.5
        elif distribution_state == "MOMENTUM_EXHAUSTION":
            downside += distribution_score * 0.25

        # --------------------------------------------------
        # Probability × Return
        # --------------------------------------------------

        expected_return = (
            probability * upside
            - (1 - probability) * downside
        )

        score = (
            probability
            * expected_return
            * 100
        )

        return {
            "status": "OK",
            "probability_of_success": round(
                probability,
                3,
            ),
            "expected_upside_pct": round(
                upside,
                2,
            ),
            "expected_downside_pct": round(
                downside,
                2,
            ),
            "expected_return_pct": round(
                expected_return,
                2,
            ),
            "probability_return_score": round(
                score,
                2,
            ),
            "current_price": current_price,
            "evidence": {
                "alignment": alignment,
                "relative_strength": rs,
                "confirmed_breakouts": confirmed_breakouts,
                "exhaustion_score": exhaustion,
                "distribution_score": distribution_score,
                "distribution_state": distribution_state,
            },
        }
