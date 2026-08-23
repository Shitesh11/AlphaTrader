from typing import Any


class RotationEngine:
    """
    AlphaTrader V56.9 Capital Rotation Engine.

    Compares an existing holding against an alternative
    opportunity.

    Rotation is recommended only when the alternative offers
    a materially better risk-adjusted opportunity.
    """

    MATERIAL_IMPROVEMENT = 0.15

    def compare(
        self,
        current: dict[str, Any],
        alternative: dict[str, Any],
    ) -> dict[str, Any]:

        current_score = current.get(
            "probability_return_score"
        )

        alternative_score = alternative.get(
            "probability_return_score"
        )

        if current_score is None or alternative_score is None:
            return {
                "status": "DATA_INSUFFICIENT",
                "action": "WAIT",
                "reason": (
                    "Probability × Return score unavailable "
                    "for one or both candidates."
                ),
            }

        current_score = float(current_score)
        alternative_score = float(alternative_score)


        if current_score == 0:
            improvement = (
                float("inf")
                if alternative_score > 0
                else 0.0
            )

        elif current_score < 0:
            if alternative_score > current_score:
                improvement = float("inf")
            else:
                improvement = (
                    alternative_score
                    / abs(current_score)
                ) - 1

        else:
            improvement = (
                alternative_score
                / current_score
            ) - 1

        # --------------------------------------------------
        # Rotation score
        # --------------------------------------------------

        if alternative_score <= current_score:
            rotation_score = 0.0

        elif current_score < 0:
            rotation_score = 10.0

        elif improvement == float("inf"):
            rotation_score = 10.0

        else:
            rotation_score = min(
                10.0,
                improvement * 10,
            )

        # --------------------------------------------------
        # Decision
        # --------------------------------------------------

        # --------------------------------------------------
        # Decision
        # --------------------------------------------------

        if (
            alternative_score > current_score
            and improvement >= self.MATERIAL_IMPROVEMENT
        ):
            action = "ROTATE"
            reason = (
                "Alternative offers materially superior "
                "risk-adjusted opportunity."
            )

        elif alternative_score > current_score:
            action = "HOLD_CURRENT"
            reason = (
                "Alternative is better, but the improvement "
                "does not meet the material rotation threshold."
            )

        else:
            action = "HOLD_CURRENT"
            reason = (
                "Current holding offers equal or better "
                "risk-adjusted opportunity."
            )

        return {
            "status": "OK",
            "action": action,
            "current_score": round(
                current_score,
                2,
            ),
            "alternative_score": round(
                alternative_score,
                2,
            ),
            "improvement_pct": round(
                improvement * 100,
                2,
            ) if improvement != float("inf") else None,
            "rotation_score": round(
                rotation_score,
                2,
            ),
            "threshold_pct": (
                self.MATERIAL_IMPROVEMENT * 100
            ),
            "reason": reason,
        }
