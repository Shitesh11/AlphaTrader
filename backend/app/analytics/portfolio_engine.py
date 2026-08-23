from typing import Any
from app.core.version import ALPHATRADER_VERSION

from app.analytics.exhaustion_distribution import (
    ExhaustionDistributionEngine,
)
from app.analytics.market_regime import (
    MarketRegimeEngine,
)
from app.analytics.probability_return import (
    ProbabilityReturnEngine,
)
from app.analytics.profit_protection import (
    ProfitProtectionEngine,
)
from app.analytics.relative_strength import (
    RelativeStrengthBreakoutEngine,
)
from app.analytics.rotation import RotationEngine
from app.analytics.technical_structure import (
    TechnicalStructureEngine,
)
from app.market.market_data import MarketDataEngine
from app.market.portfolio_snapshot import (
    PortfolioSnapshotAdapter,
)

class AlphaTraderPortfolioEngine:
    """
    AlphaTrader V56.9 portfolio-analysis orchestrator.

    This engine combines the individual V56.9 analytical
    modules into one portfolio-level result.

    It is read-only and never submits trades.
    """

    def __init__(
        self,
        market_data: MarketDataEngine | None = None,
    ) -> None:
        self.market_data = (
            market_data
            if market_data is not None
            else MarketDataEngine()
        )
        self.market_regime = MarketRegimeEngine()
        self.technical = TechnicalStructureEngine()
        self.relative_strength = RelativeStrengthBreakoutEngine()
        self.exhaustion = ExhaustionDistributionEngine()
        self.protection = ProfitProtectionEngine()
        self.probability_return = ProbabilityReturnEngine()
        self.rotation = RotationEngine()

    def analyze_holding(
        self,
        holding: dict[str, Any],
        from_date: str,
        to_date: str,
        market_data: dict[str, Any] | None = None,
        existing_quote: dict[str, Any] | None = None,
    ) -> dict[str, Any]:

        symbol = holding.get("tradingsymbol")

        if not symbol:
            return {
                "status": "DATA_INSUFFICIENT",
                "action": "WAIT",
                "reason": "Holding has no tradingsymbol.",
            }

        instrument = (
            symbol
            if ":" in symbol
            else f"NSE:{symbol}"
        )

        # --------------------------------------------------
        # Market data
        # --------------------------------------------------

        if market_data is not None:
            data = market_data
        else:
            data = (
                self.market_data
                .get_v56_data_package_with_quality(
                    instrument,
                    from_date,
                    to_date,
                    existing_quote=existing_quote,
                )
            )

        quality = data.get(
            "data_quality",
            {},
        )

        if not quality.get("passed"):
            return {
                "status": "DATA_INSUFFICIENT",
                "instrument": instrument,
                "data_quality": quality,
                "action": "WAIT",
                "reason": (
                    "Required market data did not pass "
                    "the V56.9 Data Quality Gate."
                ),
            }

        # --------------------------------------------------
        # Technical
        # --------------------------------------------------

        technical = self.technical.analyze(data)

        # --------------------------------------------------
        # Relative strength / breakout
        # --------------------------------------------------

        relative_strength = (
            self.relative_strength
            .analyze_with_benchmarks(
                instrument,
                data,
                from_date,
                to_date,
            )
        )

        # --------------------------------------------------
        # Exhaustion / distribution
        # --------------------------------------------------

        distribution = (
            self.exhaustion.analyze(
                data,
                technical,
                relative_strength,
            )
        )

        # --------------------------------------------------
        # Current price
        # --------------------------------------------------

        current_price = data[
            "quote"
        ].get("last_price")

        enriched_holding = {
            **holding,
            "current_price": current_price,
        }

        # --------------------------------------------------
        # Profit protection
        # --------------------------------------------------

        protection = (
            self.protection.evaluate(
                enriched_holding,
                technical,
                relative_strength,
                distribution,
            )
        )

        # --------------------------------------------------
        # Probability × Return
        # --------------------------------------------------

        probability_return = (
            self.probability_return.evaluate(
                data,
                technical,
                relative_strength,
                distribution,
            )
        )

        # --------------------------------------------------
        # Base action
        # --------------------------------------------------

        action = protection.get(
            "action",
            "HOLD",
        )

        # Defensive override
        if distribution.get("state") == "ACTIVE_DISTRIBUTION":
            if protection.get("action") in {
                "REDUCE",
                "PARTIAL_BOOK",
            }:
                action = protection["action"]

        return {
            "framework_version": ALPHATRADER_VERSION,
            "status": "OK",
            "instrument": instrument,
            "holding": enriched_holding,
            "data_quality": quality,
            "technical": technical,
            "relative_strength": relative_strength,
            "distribution": distribution,
            "profit_protection": protection,
            "probability_return": probability_return,
            "action": action,
        }


    def analyze_portfolio(
        self,
        holdings: list[dict[str, Any]],
        from_date: str,
        to_date: str,
    ) -> dict[str, Any]:

        # --------------------------------------------------
        # Market regime
        # --------------------------------------------------

        nifty_data = (
            self.market_data
            .get_v56_data_package_with_quality(
                "NSE:NIFTY 50",
                from_date,
                to_date,
            )
        )

        market_regime = (
            self.market_regime
            .analyze(nifty_data)
        )

        results = []

        for holding in holdings:
            results.append(
                self.analyze_holding(
                    holding,
                    from_date,
                    to_date,
                )
            )


        actionable = [
            item
            for item in results
            if item.get("status") == "OK"
        ]

        # Highest probability-return opportunity first.
        ranked = sorted(
            actionable,
            key=lambda x: (
                x.get("probability_return", {})
                .get("probability_return_score", -999)
            ),
            reverse=True,
        )

        return {
            "framework_version": ALPHATRADER_VERSION,
            "status": "OK",
            "market_regime": market_regime,
            "holdings_analyzed": len(results),
            "successful_analyses": len(actionable),
            "ranked_holdings": ranked,
        }
    def analyze_snapshot(
        self,
        snapshot: dict[str, Any],
        from_date: str,
        to_date: str,
    ) -> dict[str, Any]:
        """
        Analyze an authoritative Kite Bridge portfolio snapshot.

        Kite Bridge is the source of portfolio state.
        AlphaTrader is the decision layer.

        This method never creates a Zerodha connection.
        """

        validation = (
            PortfolioSnapshotAdapter
            .validate_snapshot(snapshot)
        )

        if validation["status"] != "OK":
            return {
                "status": validation["status"],
                "data_quality": snapshot.get(
                    "data_quality",
                    {},
                ),
                "reason": validation.get(
                    "reason",
                    "Invalid portfolio snapshot.",
                ),
            }

        holdings = (
            PortfolioSnapshotAdapter
            .get_holdings(snapshot)
        )

        result = self.analyze_portfolio(
            holdings,
            from_date,
            to_date,
        )

        result["snapshot_timestamp"] = (
            snapshot.get("snapshot_timestamp")
        )

        result["snapshot_source"] = (
            snapshot.get("source")
        )

        result["snapshot_read_only"] = (
            snapshot.get("read_only", False)
        )

        result["snapshot_data_quality"] = (
            snapshot.get("data_quality", {})
        )

        return result
