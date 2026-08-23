from datetime import datetime, timedelta
from typing import Any


class MarketOpportunityScanner:
    """
    Scans the filtered NSE universe.

    Pipeline:
    1. NSE universe
    2. Live quote prefilter
    3. Quote momentum ranking
    4. Bounded historical analysis
    5. AlphaTrader opportunity analysis

    Read-only. No orders.
    """

    def __init__(
        self,
        universe_scanner,
        opportunity_scanner,
        alphatrader_engine=None,
        holdings=None,
    ):
        self.universe_scanner = universe_scanner
        self.opportunity_scanner = opportunity_scanner
        self.alphatrader_engine = alphatrader_engine
        self.holdings = holdings or []

    @staticmethod
    def _prefilter(
        instruments: list[dict[str, Any]],
        quotes: dict[str, Any],
        min_volume: int = 100_000,
        min_price: float = 100.0,
        min_change_pct: float = 1.0,
    ) -> list[dict[str, Any]]:
        candidates = []

        for item in instruments:
            instrument = item.get("instrument")

            if not instrument:
                continue

            quote = quotes.get(
                instrument,
                {},
            )

            volume = (
                quote.get("volume", 0)
                or 0
            )

            last_price = (
                quote.get("last_price", 0)
                or 0
            )

            ohlc = (
                quote.get("ohlc", {})
                or {}
            )

            previous_close = (
                ohlc.get("close", 0)
                or 0
            )

            if (
                last_price <= 0
                or previous_close <= 0
            ):
                continue

            change_pct = (
                (last_price / previous_close) - 1
            ) * 100

            if (
                last_price >= min_price
                and change_pct >= min_change_pct
            ):
                candidates.append(
                    {
                        "instrument": instrument,
                        "volume": volume,
                        "last_price": last_price,
                        "change_pct": change_pct,
                        "volume_available": (
                            volume > 0
                        ),
                    }
                )

        return candidates

    @staticmethod
    def _rank_quote_candidates(
        candidates: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        def score(
            item: dict[str, Any],
        ) -> float:
            change = abs(
                item.get(
                    "change_pct",
                    0.0,
                )
            )

            momentum_score = min(
                change * 2.0,
                10.0,
            )

            return momentum_score

        return sorted(
            candidates,
            key=score,
            reverse=True,
        )

    def _apply_alphatrader_analysis(
        self,
        result: dict[str, Any],
        market_data: dict[str, Any],
        benchmark_data: dict[str, Any] | None = None,
    ) -> dict[str, Any]:

        """
        Add AlphaTrader opportunity analysis using
        the original bounded Kite Bridge market-data package
        and optionally pre-fetched benchmark data.
        """

        if self.alphatrader_engine is None:
            return result

        try:
            alpha_result = (
                self.alphatrader_engine.analyze(
                    market_data,
                    benchmark_data=benchmark_data,
                )
            )

            result["alphatrader"] = alpha_result

        except Exception as exc:
            result["alphatrader"] = {
                "status": "ERROR",
                "error": str(exc),
            }

        return result

    def scan(
        self,
        to_date: str,
        limit: int = 20,
        min_volume: int = 100_000,
        min_price: float = 100.0,
        min_change_pct: float = 1.0,
        historical_limit: int = 25,
        quote_limit: int | None = None,
    ) -> dict[str, Any]:

        started_at = datetime.now()

        holding_symbols = {
            (
                holding.get("tradingsymbol")
                or ""
            )
            for holding in self.holdings
            if holding.get("tradingsymbol")
        }

        universe = (
            self.universe_scanner
            .get_nse_equity_universe()
        )

        instruments = [
            item["instrument"]
            for item in universe
            if item.get("instrument")
        ]

        if quote_limit is not None:
            instruments = instruments[:quote_limit]

        if not instruments:
            return {
                "status": "ERROR",
                "results": [],
                "scan_metadata": {
                    "universe": 0,
                    "quotes": 0,
                    "candidates": 0,
                    "historical_attempts": 0,
                    "successful_analyses": 0,
                    "errors": 0,
                },
            }

        benchmark_data = None

        if self.alphatrader_engine is not None:
            try:
                from app.analytics.benchmark import (
                    BenchmarkEngine,
                )
                from app.analytics.sector_mapping import (
                    get_sector_benchmark,
                )

                benchmark_engine = BenchmarkEngine(
                    market_data=self.opportunity_scanner.market_data,
                )

                benchmark_from_date = (
                    datetime.fromisoformat(to_date)
                    - timedelta(days=180)
                ).strftime("%Y-%m-%d")

                market_benchmark = (
                    benchmark_engine.get_market_benchmark(
                        to_date=to_date,
                        from_date=benchmark_from_date,
                    )
                )

                benchmark_data = {
                    "market": market_benchmark,
                    "sector_benchmarks": {},
                }

            except Exception as exc:
                print(
                    "BENCHMARK ERROR:",
                    type(exc).__name__,
                    "|",
                    exc,
                )
                benchmark_data = None

        quotes = {}
        quote_errors = 0

        if quote_limit is not None:
            instruments = instruments[:quote_limit]

        batch_size = 100

        for i in range(
            0,
            len(instruments),
            batch_size,
        ):

            batch = instruments[
                i:i + batch_size
            ]

            try:
                batch_quotes = (
                    self.universe_scanner
                    .client
                    .quote(batch)
                )

                quotes.update(
                    batch_quotes
                )

            except Exception as exc:
                quote_errors += 1

                print(
                    "QUOTE BATCH ERROR:",
                    type(exc).__name__,
                    "|",
                    exc,
                )
        # ---------------------------------------------------------
        # Ensure portfolio holdings have live quotes available
        # for holding analysis and rotation decisions.
        # ---------------------------------------------------------

        holding_instruments = [
            (
                holding.get("tradingsymbol")
                if ":" in holding.get("tradingsymbol", "")
                else f"NSE:{holding.get('tradingsymbol')}"
            )
            for holding in self.holdings
            if holding.get("tradingsymbol")
        ]

        missing_holding_quotes = [
            instrument
            for instrument in holding_instruments
            if instrument not in quotes
        ]

        if missing_holding_quotes:
            try:
                holding_quotes = (
                    self.universe_scanner
                    .client
                    .quote(missing_holding_quotes)
                )

                quotes.update(
                    holding_quotes
                )

            except Exception as exc:
                quote_errors += 1

                print(
                    "HOLDING QUOTE ERROR:",
                    type(exc).__name__,
                    "|",
                    exc,
                )


        candidates = self._prefilter(
            [
                item
                for item in universe
                if item.get("instrument") in quotes
            ],
            quotes,
            min_volume=min_volume,
            min_price=min_price,
            min_change_pct=min_change_pct,
        )

        ranked_candidates = (
            self._rank_quote_candidates(
                candidates
            )
        )

        selected = ranked_candidates[
            :historical_limit
        ]

        print(
            "SCAN UNIVERSE:",
            len(universe),
            "| QUOTES:",
            len(quotes),
            "| CANDIDATES:",
            len(candidates),
            "| HISTORICAL:",
            len(selected),
        )

        if (
            benchmark_data is not None
            and self.alphatrader_engine is not None
        ):
            sector_benchmarks = (
                benchmark_data.get(
                    "sector_benchmarks",
                    {},
                )
            )

            sector_instruments = set()

            for candidate in selected:
                instrument = candidate.get(
                    "instrument"
                )

                if not instrument:
                    continue

                sector_instrument = (
                    get_sector_benchmark(
                        instrument
                    )
                )

                if sector_instrument:
                    sector_instruments.add(
                        sector_instrument
                    )

            for sector_instrument in sorted(
                sector_instruments
            ):
                if sector_instrument in (
                    sector_benchmarks
                ):
                    continue

                try:
                    sector_benchmarks[
                        sector_instrument
                    ] = (
                        benchmark_engine
                        .get_sector_benchmark(
                            sector_instrument,
                            benchmark_from_date,
                            to_date,
                        )
                    )

                except Exception as exc:
                    print(
                        "SECTOR BENCHMARK ERROR:",
                        sector_instrument,
                        "|",
                        type(exc).__name__,
                        "|",
                        exc,
                    )

        results = []
        historical_errors = 0

        for item in selected:

            instrument = item[
                "instrument"
            ]

            try:

                result = (
                    self.opportunity_scanner
                    .analyze(
                        instrument,
                        to_date,
                        live_quote=quotes.get(
                            instrument,
                            {},
                        ),
                    )
                )

                if result.get(
                    "status"
                ) == "OK":

                    result["quote_prefilter"] = item

                    candidate_benchmark_data = (
                        benchmark_data
                    )

                    if benchmark_data is not None:
                        sector_instrument = (
                            get_sector_benchmark(
                                instrument
                            )
                        )

                        sector_data = None

                        if sector_instrument:
                            sector_data = (
                                benchmark_data
                                .get(
                                    "sector_benchmarks",
                                    {},
                                )
                                .get(
                                    sector_instrument
                                )
                            )

                        candidate_benchmark_data = {
                            "market": benchmark_data.get(
                                "market"
                            ),
                            "sector": sector_data,
                        }

                    result = (
                        self._apply_alphatrader_analysis(
                            result,
                            result.get(
                                "market_data_package",
                                {},
                            ),
                            benchmark_data=(
                                candidate_benchmark_data
                            ),
                        )
                    )

                    results.append(
                        result
                    )

            except Exception as exc:

                historical_errors += 1

                print(
                    "SCAN ERROR:",
                    instrument,
                    "|",
                    type(exc).__name__,
                    "|",
                    exc,
                )

        rotation_engine = None

        if self.alphatrader_engine is not None and self.holdings:
            from app.analytics.rotation import RotationEngine
            from app.analytics.portfolio_engine import (
                AlphaTraderPortfolioEngine,
            )

            rotation_engine = RotationEngine()
            portfolio_engine = AlphaTraderPortfolioEngine(
                market_data=self.opportunity_scanner.market_data,
            )

            holding_analysis = {}

            for holding in self.holdings:

                try:
                    holding_symbol = holding.get(
                        "tradingsymbol"
                    )

                    holding_instrument = None

                    if holding_symbol:
                        holding_instrument = (
                            holding_symbol
                            if ":" in holding_symbol
                            else f"NSE:{holding_symbol}"
                        )

                    holding_quote = (
                        quotes.get(
                            holding_instrument,
                            {},
                        )
                        if holding_instrument
                        else {}
                    )

                    holding_market_data = (
                        self.opportunity_scanner.market_data
                        .get_v56_data_package_with_quality(
                            instrument=holding_instrument,
                            from_date=(
                                datetime.fromisoformat(to_date)
                                - timedelta(days=180)
                            ).strftime("%Y-%m-%d"),
                            to_date=to_date,
                            existing_quote=holding_quote,
                        )
                    )

                    holding_result = (
                        portfolio_engine.analyze_holding(
                            holding,
                            from_date=(
                                datetime.fromisoformat(to_date)
                                - timedelta(days=180)
                            ).strftime("%Y-%m-%d"),
                            to_date=to_date,
                            market_data=holding_market_data,
                            existing_quote=holding_quote,
                        )
                    )
                    if holding_result.get("status") == "OK":
                        holding_symbol = holding.get(
                            "tradingsymbol"
                        )

                        if holding_symbol:
                            holding_instrument = (
                                holding_symbol
                                if ":" in holding_symbol
                                else f"NSE:{holding_symbol}"
                            )

                            holding_analysis[
                                holding_instrument
                            ] = holding_result


                except Exception as exc:
                    print(
                        "HOLDING ANALYSIS ERROR:",
                        holding.get("tradingsymbol"),
                        "|",
                        type(exc).__name__,
                        "|",
                        exc,
                    )


            for result in results:
                instrument = result.get(
                    "instrument",
                    "",
                )

                symbol = instrument.split(
                    ":",
                    1,
                )[-1]

                if symbol in holding_symbols:
                    result["rotation"] = {
                        "status": "OK",
                        "action": "HOLD_CURRENT",
                        "reason": (
                            "Candidate is already a portfolio holding."
                        ),
                    }
                    continue

                alternative_score = (
                    result.get(
                        "alphatrader",
                        {},
                    )
                    .get(
                        "probability_return",
                        {},
                    )
                    .get(
                        "probability_return_score"
                    )
                )

                if alternative_score is None:
                    continue

                weakest_current = None
                weakest_current_score = None

                for (
                    current_instrument,
                    current_result,
                ) in holding_analysis.items():

                    current_score = (
                        current_result.get(
                            "probability_return",
                            {},
                        ).get(
                            "probability_return_score"
                        )
                    )

                    if current_score is None:
                        continue

                    if (
                        weakest_current_score is None
                        or current_score < weakest_current_score
                    ):
                        weakest_current_score = current_score
                        weakest_current = current_instrument

                if (
                    weakest_current is not None
                    and weakest_current_score is not None
                ):
                    comparison = rotation_engine.compare(
                        {
                            "probability_return_score": (
                                weakest_current_score
                            )
                        },
                        {
                            "probability_return_score": (
                                alternative_score
                            )
                        },
                    )

                    comparison["current_holding"] = (
                        weakest_current
                    )

                    result["rotation"] = comparison


        results.sort(
            key=lambda item: (
                item.get(
                    "alphatrader",
                    {},
                )
                .get(
                    "opportunity",
                    {},
                )
                .get(
                    "probability_return_score",
                    -1,
                )
            ),
            reverse=True,
        )

        elapsed_seconds = (
            datetime.now()
            - started_at
        ).total_seconds()

        return {
            "status": "OK",
            "results": results[:limit],
            "scan_metadata": {
                "universe": len(universe),
                "quotes": len(quotes),
                "candidates": len(candidates),
                "historical_attempts": len(
                    selected
                ),
                "successful_analyses": len(
                    results
                ),
                "quote_errors": quote_errors,
                "historical_errors": (
                    historical_errors
                ),
                "elapsed_seconds": round(
                    elapsed_seconds,
                    2,
                ),
                "alphatrader_enabled": (
                    self.alphatrader_engine
                    is not None
                ),
            },
        }
