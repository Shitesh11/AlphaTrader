from typing import Any

from app.analytics.exhaustion_distribution import (
    ExhaustionDistributionEngine,
)
from app.analytics.probability_return import (
    ProbabilityReturnEngine,
)
from app.analytics.relative_strength import (
    RelativeStrengthBreakoutEngine,
)
from app.analytics.technical_structure import (
    TechnicalStructureEngine,
)


class AlphaTraderOpportunityEngine:
    """
    AlphaTrader market-opportunity analysis adapter.

    Reuses the existing V56.9 analytical engines for
    market-wide opportunity scanning.

    This engine accepts the bounded/interim market-data
    package produced by Kite Bridge.

    Read-only. Never places or modifies orders.

    Benchmark data is deliberately optional. The first
    market-wide scanner pass uses stock-only relative
    strength/breakout analysis to avoid generating
    additional Zerodha API traffic for every candidate.
    """

    VERSION = "ALPHATRADER_OPPORTUNITY_V1"

    def __init__(self) -> None:
        self.technical = TechnicalStructureEngine()
        self.relative_strength = RelativeStrengthBreakoutEngine()
        self.exhaustion = ExhaustionDistributionEngine()
        self.probability_return = ProbabilityReturnEngine()

    def analyze(
        self,
        data: dict[str, Any],
        market_data: dict[str, Any] | None = None,
        sector_data: dict[str, Any] | None = None,
        benchmark_data: dict[str, Any] | None = None,
    ) -> dict[str, Any]:

        if not isinstance(data, dict):
            return {
                "status": "DATA_INSUFFICIENT",
                "error": "Market-data package is not a dictionary.",
            }

        instrument = data.get("instrument")

        if not instrument:
            return {
                "status": "DATA_INSUFFICIENT",
                "error": "Instrument is missing from market-data package.",
            }

        quote = data.get("quote", {})
        historical = data.get("historical", {})

        if not isinstance(quote, dict):
            quote = {}

        if not isinstance(historical, dict):
            historical = {}

        # --------------------------------------------------
        # Data-quality sanity check
        # --------------------------------------------------

        required_timeframes = (
            "5m",
            "1h",
            "4h",
            "1d",
        )

        available_timeframes = {
            timeframe: bool(
                historical.get(timeframe)
            )
            for timeframe in required_timeframes
        }

        available_count = sum(
            1
            for available in available_timeframes.values()
            if available
        )

        if available_count < 2:
            return {
                "status": "DATA_INSUFFICIENT",
                "instrument": instrument,
                "data_quality": {
                    "available_timeframes": available_timeframes,
                    "available_count": available_count,
                    "required_minimum": 2,
                },
                "error": (
                    "Insufficient historical timeframe data "
                    "for AlphaTrader opportunity analysis."
                ),
            }

        # --------------------------------------------------
        # Technical structure
        # --------------------------------------------------

        technical = self.technical.analyze(data)

        # --------------------------------------------------
        # Relative strength / breakout
        #
        # market_data and sector_data are optional.
        # The scanner initially supplies neither so that
        # we do not create additional benchmark API calls.
        # --------------------------------------------------

        relative_strength = self.relative_strength.analyze(
            stock_data=data,
            market_data=(
                benchmark_data.get("market")
                if benchmark_data
                else market_data
            ),
            sector_data=(
                benchmark_data.get("sector")
                if benchmark_data
                else sector_data
            ),
        )
        # --------------------------------------------------
        # Exhaustion / distribution
        # --------------------------------------------------

        distribution = self.exhaustion.analyze(
            data=data,
            technical=technical,
            relative_strength=relative_strength,
        )

        # --------------------------------------------------
        # Probability × Return
        # --------------------------------------------------

        probability_return = (
            self.probability_return.evaluate(
                data=data,
                technical=technical,
                relative_strength=relative_strength,
                distribution=distribution,
            )
        )

        # --------------------------------------------------
        # Derived opportunity state
        # --------------------------------------------------

        opportunity = self._classify(
            technical=technical,
            relative_strength=relative_strength,
            distribution=distribution,
            probability_return=probability_return,
        )

        # --------------------------------------------------
        # Final result
        # --------------------------------------------------

        return {
            "status": "OK",
            "engine": self.VERSION,
            "read_only": True,
            "instrument": instrument,
            "current_price": quote.get(
                "last_price"
            ),
            "data_quality": {
                "timeframes": available_timeframes,
                "available_count": available_count,
            },
            "technical": technical,
            "relative_strength": relative_strength,
            "distribution": distribution,
            "probability_return": probability_return,
            "opportunity": opportunity,
        }

    @staticmethod
    def _classify(
        technical: dict[str, Any],
        relative_strength: dict[str, Any],
        distribution: dict[str, Any],
        probability_return: dict[str, Any],
    ) -> dict[str, Any]:

        alignment = (
            technical
            .get("alignment", {})
            .get("alignment", "MIXED")
        )

        rs_signal = (
            relative_strength
            .get("relative_strength", {})
            .get("overall", {})
            .get("signal", "UNKNOWN")
        )

        distribution_state = distribution.get(
            "state",
            "NO_CLEAR_DISTRIBUTION",
        )

        probability = probability_return.get(
            "probability_of_success"
        )

        expected_return = probability_return.get(
            "expected_return_pct"
        )

        score = probability_return.get(
            "probability_return_score"
        )

        # Defensive handling when the probability engine
        # cannot produce a usable score.
        if score is None:
            return {
                "classification": "DATA_INSUFFICIENT",
                "reason": (
                    "Probability × Return score unavailable."
                ),
            }

        # --------------------------------------------------
        # Hard defensive exclusions
        # --------------------------------------------------

        if distribution_state == "ACTIVE_DISTRIBUTION":
            return {
                "classification": "AVOID",
                "reason": (
                    "Active distribution detected."
                ),
                "technical_alignment": alignment,
                "relative_strength": rs_signal,
                "distribution_state": distribution_state,
            }

        if alignment == "BEARISH":
            return {
                "classification": "AVOID",
                "reason": (
                    "Multi-timeframe technical structure "
                    "is bearish."
                ),
                "technical_alignment": alignment,
                "relative_strength": rs_signal,
                "distribution_state": distribution_state,
            }

        # --------------------------------------------------
        # Actionable opportunity
        # --------------------------------------------------

        if (
            score >= 70
            and alignment == "BULLISH"
            and distribution_state
            not in {
                "MOMENTUM_EXHAUSTION",
                "ACTIVE_DISTRIBUTION",
            }
        ):
            classification = "ACTIONABLE"
            reason = (
                "Strong technical structure with "
                "attractive Probability × Return evidence."
            )

        elif (
            score >= 60
            and alignment in {
                "BULLISH",
                "MIXED",
            }
        ):
            classification = "WATCH"
            reason = (
                "Promising opportunity, but confirmation "
                "is still required."
            )

        else:
            classification = "WATCH"
            reason = (
                "Opportunity evidence is not yet strong "
                "enough for an actionable classification."
            )

        # --------------------------------------------------
        # Exhaustion override
        # --------------------------------------------------

        if distribution_state == "MOMENTUM_EXHAUSTION":
            classification = "WATCH"
            reason = (
                "Momentum exhaustion detected; wait for "
                "confirmation before treating as actionable."
            )

        return {
            "classification": classification,
            "reason": reason,
            "technical_alignment": alignment,
            "relative_strength": rs_signal,
            "distribution_state": distribution_state,
            "probability_of_success": probability,
            "expected_return_pct": expected_return,
            "probability_return_score": score,
        }
