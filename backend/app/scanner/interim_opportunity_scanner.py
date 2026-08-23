from typing import Any

from sqlalchemy import DDL


class InterimOpportunityScanner:
    """
    Lightweight opportunity scanner for Kite Bridge.

    Interim decision-support layer while AlphaTrader v57.x
    intelligence is being implemented.

    Read-only. Does not place orders.
    """

    def __init__(self, market_data_engine):
        self.market_data = market_data_engine

    @staticmethod
    def _change(
        candles: list[dict[str, Any]],
        periods: int = 1,
    ) -> float | None:
        if len(candles) <= periods:
            return None

        old = candles[-periods - 1].get("close")
        new = candles[-1].get("close")

        if old in (None, 0) or new is None:
            return None

        return ((new / old) - 1) * 100

    @staticmethod
    def _volume_ratio(
        candles: list[dict[str, Any]],
        window: int = 20,
    ) -> float | None:
        if len(candles) <= window:
            return None

        recent = candles[-1].get("volume", 0) or 0

        history = [c.get("volume", 0) or 0 for c in candles[-window - 1 : -1]]

        if not history:
            return None

        average = sum(history) / len(history)

        if average == 0:
            return None

        return recent / average

    @staticmethod
    def _order_book_pressure(
        quote: dict[str, Any],
    ) -> dict[str, Any]:
        """
        Calculate basic live demand/supply pressure.
        """

        buy_quantity = (
            quote.get(
                "buy_quantity",
                0,
            )
            or 0
        )

        sell_quantity = (
            quote.get(
                "sell_quantity",
                0,
            )
            or 0
        )

        total_quantity = buy_quantity + sell_quantity

        if total_quantity > 0:
            imbalance_pct = ((buy_quantity - sell_quantity) / total_quantity) * 100
        else:
            imbalance_pct = None

        if sell_quantity > 0:
            buy_sell_ratio = buy_quantity / sell_quantity
        else:
            buy_sell_ratio = None

        depth = (
            quote.get(
                "depth",
                {},
            )
            or {}
        )

        buy_depth = (
            depth.get(
                "buy",
                [],
            )
            or []
        )

        sell_depth = (
            depth.get(
                "sell",
                [],
            )
            or []
        )

        valid_bids = [
            level
            for level in buy_depth
            if level.get("price", 0) > 0 and level.get("quantity", 0) > 0
        ]

        valid_asks = [
            level
            for level in sell_depth
            if level.get("price", 0) > 0 and level.get("quantity", 0) > 0
        ]

        best_bid = max(level["price"] for level in valid_bids) if valid_bids else None

        best_ask = min(level["price"] for level in valid_asks) if valid_asks else None

        spread_pct = None

        if best_bid is not None and best_ask is not None and best_bid > 0:
            spread_pct = ((best_ask - best_bid) / best_bid) * 100

        return {
            "buy_quantity": buy_quantity,
            "sell_quantity": sell_quantity,
            "buy_sell_ratio": buy_sell_ratio,
            "imbalance_pct": imbalance_pct,
            "best_bid": best_bid,
            "best_ask": best_ask,
            "spread_pct": spread_pct,
            "depth_available": bool(valid_bids or valid_asks),
        }

    @staticmethod
    def _trend_alignment(
        candles_by_timeframe: dict[
            str,
            list[dict[str, Any]],
        ],
    ) -> dict[str, Any]:
        """
        Multi-timeframe trend alignment using
        3-period and 5-period momentum.

        Interim scanner logic only.
        """

        directions = {}
        momentum = {}

        for timeframe, candles in candles_by_timeframe.items():
            if len(candles) < 6:
                directions[timeframe] = "UNAVAILABLE"
                momentum[timeframe] = {}
                continue

            latest = candles[-1].get("close")
            previous_3 = candles[-4].get("close")
            previous_5 = candles[-6].get("close")

            if (
                latest is None
                or previous_3 is None
                or previous_5 is None
                or previous_3 == 0
                or previous_5 == 0
            ):
                directions[timeframe] = "UNAVAILABLE"
                momentum[timeframe] = {}
                continue

            change_3 = ((latest / previous_3) - 1) * 100

            change_5 = ((latest / previous_5) - 1) * 100

            momentum[timeframe] = {
                "change_3": change_3,
                "change_5": change_5,
            }

            if change_3 > 0 and change_5 > 0:
                directions[timeframe] = "BULLISH"
            elif change_3 < 0 and change_5 < 0:
                directions[timeframe] = "BEARISH"
            else:
                directions[timeframe] = "MIXED"

        bullish = sum(value == "BULLISH" for value in directions.values())

        bearish = sum(value == "BEARISH" for value in directions.values())

        mixed = sum(value == "MIXED" for value in directions.values())

        available = sum(value != "UNAVAILABLE" for value in directions.values())

        if available == 0:
            alignment = "UNAVAILABLE"
        elif bullish == available:
            alignment = "BULLISH"
        elif bearish == available:
            alignment = "BEARISH"
        elif bullish > bearish:
            alignment = "BULLISH_BIASED"
        elif bearish > bullish:
            alignment = "BEARISH_BIASED"
        else:
            alignment = "MIXED"

        return {
            "alignment": alignment,
            "directions": directions,
            "momentum": momentum,
            "bullish_count": bullish,
            "bearish_count": bearish,
            "mixed_count": mixed,
            "available_timeframes": available,
        }

    def _breakout_signal(
        self,
        candles: list[dict[str, Any]],
        lookback: int = 20,
    ) -> dict[str, Any]:
        """
        Basic range-breakout and volume confirmation.
        """

        if len(candles) <= lookback:
            return {
                "available": False,
                "breakout": False,
                "volume_confirmed": False,
                "volume_ratio": None,
                "recent_high": None,
                "latest_close": None,
                "breakout_distance_pct": None,
            }

        latest = candles[-1]
        latest_close = latest.get("close")

        previous_candles = candles[-lookback - 1 : -1]

        highs = [
            candle.get("high")
            for candle in previous_candles
            if candle.get("high") is not None
        ]

        if not highs or latest_close is None:
            return {
                "available": False,
                "breakout": False,
                "volume_confirmed": False,
                "volume_ratio": None,
                "recent_high": None,
                "latest_close": latest_close,
                "breakout_distance_pct": None,
            }

        recent_high = max(highs)

        breakout = latest_close > recent_high

        volume_ratio = self._volume_ratio(
            candles,
            window=lookback,
        )

        volume_confirmed = volume_ratio is not None and volume_ratio >= 1.5

        breakout_distance_pct = None

        if recent_high:
            breakout_distance_pct = ((latest_close / recent_high) - 1) * 100

        return {
            "available": True,
            "breakout": breakout,
            "volume_confirmed": volume_confirmed,
            "volume_ratio": volume_ratio,
            "recent_high": recent_high,
            "latest_close": latest_close,
            "breakout_distance_pct": (breakout_distance_pct),
        }

    @staticmethod
    def _classify_opportunity(
        trend: dict[str, Any],
        breakout: dict[str, dict[str, Any]],
        order_book: dict[str, Any],
    ) -> dict[str, Any]:
        """
        Classify a candidate using transparent interim rules.

        This is NOT AlphaTrader v57.x scoring and does not
        authorize an order.
        """

        directions = trend.get(
            "directions",
            {},
        )

        available = trend.get(
            "available_timeframes",
            0,
        )

        if available < 4:
            return {
                "classification": "INSUFFICIENT_DATA",
                "reason": ("Required multi-timeframe data " "is incomplete."),
            }

        bullish_count = trend.get(
            "bullish_count",
            0,
        )

        bearish_count = trend.get(
            "bearish_count",
            0,
        )

        short_term_bearish = (
            directions.get("5m") == "BEARISH" and directions.get("1h") == "BEARISH"
        )

        higher_timeframe_bullish = (
            directions.get("4h") == "BULLISH" and directions.get("1d") == "BULLISH"
        )

        higher_timeframe_bearish = (
            directions.get("4h") == "BEARISH" and directions.get("1d") == "BEARISH"
        )

        breakout_4h = breakout.get(
            "4h",
            {},
        )

        breakout_1d = breakout.get(
            "1d",
            {},
        )

        breakout_confirmed = (
            breakout_4h.get("breakout") and breakout_4h.get("volume_confirmed")
        ) or (breakout_1d.get("breakout") and breakout_1d.get("volume_confirmed"))

        imbalance = order_book.get("imbalance_pct")

        strong_supply = imbalance is not None and imbalance <= -25

        strong_demand = imbalance is not None and imbalance >= 25

        if higher_timeframe_bearish:
            return {
                "classification": "AVOID",
                "reason": ("Both 4H and daily structure " "are bearish."),
            }

        if higher_timeframe_bullish and short_term_bearish and not strong_supply:
            return {
                "classification": ("PULLBACK_BULLISH"),
                "reason": (
                    "Higher-timeframe structure is "
                    "bullish while short-term momentum "
                    "is weakening."
                ),
            }

        if (
            higher_timeframe_bullish
            and (breakout_confirmed or (bullish_count >= 3 and strong_demand))
            and not strong_supply
        ):
            return {
                "classification": "ACTIONABLE",
                "reason": (
                    "Bullish higher-timeframe structure "
                    "has momentum/breakout confirmation "
                    "without significant supply pressure."
                ),
            }

        if bearish_count >= 3 and strong_supply:
            return {
                "classification": "AVOID",
                "reason": (
                    "Multiple timeframes are bearish "
                    "and live supply pressure is strong."
                ),
            }

        return {
            "classification": "WATCH",
            "reason": (
                "Signals are mixed or confirmation "
                "is insufficient for an actionable setup."
            ),
        }

    @staticmethod
    def _opportunity_score(
        trend: dict[str, Any],
        breakout: dict[str, dict[str, Any]],
        order_book: dict[str, Any],
    ) -> dict[str, Any]:
        score = 0.0

        directions = trend.get("directions", {})

        # Higher-timeframe trend: 30%
        if directions.get("4h") == "BULLISH":
            score += 15
        elif directions.get("4h") == "MIXED":
            score += 7

        if directions.get("1d") == "BULLISH":
            score += 15
        elif directions.get("1d") == "MIXED":
            score += 7

        # Short-term momentum: 20%
        short_term = 0

        for timeframe in ("5m", "1h"):
            if directions.get(timeframe) == "BULLISH":
                short_term += 10
            elif directions.get(timeframe) == "MIXED":
                short_term += 5

        score += short_term

        # Breakout + volume: 20%
        breakout_score = 0

        for timeframe, weight in (
            ("4h", 10),
            ("1d", 10),
        ):
            signal = breakout.get(timeframe, {})

            if signal.get("breakout") and signal.get("volume_confirmed"):
                breakout_score += weight
            elif signal.get("breakout"):
                breakout_score += weight * 0.5

        score += breakout_score

        # Order-book pressure: 20%
        imbalance = order_book.get("imbalance_pct")

        if imbalance is not None:
            if imbalance >= 50:
                score += 20
            elif imbalance >= 25:
                score += 15
            elif imbalance >= 10:
                score += 10
            elif imbalance >= 0:
                score += 7
            elif imbalance >= -10:
                score += 4

        # Cross-timeframe consistency: 10%
        bullish = trend.get(
            "bullish_count",
            0,
        )

        available = trend.get(
            "available_timeframes",
            0,
        )

        if available:
            consistency = (bullish / available) * 10
            score += consistency

        score = round(
            min(100.0, max(0.0, score)),
            2,
        )

        if score >= 70:
            rating = "HIGH"
        elif score >= 50:
            rating = "MEDIUM"
        elif score >= 30:
            rating = "LOW"
        else:
            rating = "VERY_LOW"

        return {
            "score": score,
            "rating": rating,
        }

    @staticmethod
    def compare_with_holdings(
        ranked_candidates: list[dict[str, Any]],
        holdings: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        holding_map = {
            item.get("instrument", item.get("tradingsymbol", "")): item
            for item in holdings
        }

        results = []

        for candidate in ranked_candidates:
            instrument = candidate.get(
                "instrument",
                "",
            )

            score = candidate.get(
                "opportunity_score",
                {},
            ).get("score", 0)

            holding = holding_map.get(instrument)

            candidate_copy = dict(candidate)

            if holding:
                candidate_copy["portfolio_status"] = "HELD"
                candidate_copy["rotation_candidate"] = False
                candidate_copy["comparison"] = "Already held."
            else:
                candidate_copy["portfolio_status"] = "NEW"
                candidate_copy["rotation_candidate"] = score >= 60
                candidate_copy["comparison"] = "New candidate."

            results.append(candidate_copy)

        return results

    def analyze(
        self,
        instrument: str,
        to_date: str,
        intraday_days: int = 3,
        hourly_days: int = 30,
        daily_days: int = 180,
        live_quote: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """
        Analyse one candidate using bounded Kite Bridge data.
        """

        package = self.market_data.get_interim_data_package_from_bridge(
            instrument=instrument,
            to_date=to_date,
            intraday_days=intraday_days,
            hourly_days=hourly_days,
            daily_days=daily_days,
            existing_quote=live_quote,
        )

        if not package:
            return {
                "status": "ERROR",
                "instrument": instrument,
                "error": "Empty market-data package.",
            }

        if package.get("status") == "ERROR":
            return {
                "status": "ERROR",
                "instrument": instrument,
                "error": package.get(
                    "error",
                    "Market-data package failed.",
                ),
            }

        historical = package.get(
            "historical",
            {},
        )

        candles_5m = historical.get(
            "5m",
            [],
        )

        candles_1h = historical.get(
            "1h",
            [],
        )

        candles_4h = historical.get(
            "4h",
            [],
        )

        candles_1d = historical.get(
            "1d",
            [],
        )

        quote = (
            live_quote
            if live_quote
            else package.get(
                "quote",
                {},
            )
        )

        trend_alignment = self._trend_alignment(
            {
                "5m": candles_5m,
                "1h": candles_1h,
                "4h": candles_4h,
                "1d": candles_1d,
            }
        )

        breakout = {
            "5m": self._breakout_signal(
                candles_5m,
                lookback=20,
            ),
            "1h": self._breakout_signal(
                candles_1h,
                lookback=20,
            ),
            "4h": self._breakout_signal(
                candles_4h,
                lookback=10,
            ),
            "1d": self._breakout_signal(
                candles_1d,
                lookback=20,
            ),
        }

        order_book = self._order_book_pressure(quote)

        classification = self._classify_opportunity(
            trend_alignment,
            breakout,
            order_book,
        )

        opportunity_score = self._opportunity_score(
            trend_alignment,
            breakout,
            order_book,
        )

        return {
            "status": "OK",
            "scanner": "KITE_BRIDGE_INTERIM_V0",
            "read_only": True,
            "instrument": instrument,
            "quote": quote,
            "market_data_package": package,
            "data_quality": {
                "5m": len(candles_5m) > 0,
                "1h": len(candles_1h) > 0,
                "4h": len(candles_4h) > 0,
                "1d": len(candles_1d) > 0,
                "counts": {
                    "5m": len(candles_5m),
                    "1h": len(candles_1h),
                    "4h": len(candles_4h),
                    "1d": len(candles_1d),
                },
            },
            "signals": {
                "change_5m": self._change(candles_5m),
                "change_1h": self._change(candles_1h),
                "change_4h": self._change(candles_4h),
                "change_1d": self._change(candles_1d),
                "volume_ratio_5m": (self._volume_ratio(candles_5m)),
                "volume_ratio_1h": (self._volume_ratio(candles_1h)),
                "volume_ratio_1d": (self._volume_ratio(candles_1d)),
            },
            "order_book": order_book,
            "trend_alignment": trend_alignment,
            "breakout": breakout,
            "opportunity": classification,
            "opportunity_score": opportunity_score,
        }

    def rank(
        self,
        instruments: list[str],
        to_date: str,
    ) -> list[dict[str, Any]]:
        results = []

        for instrument in instruments:
            try:
                result = self.analyze(
                    instrument,
                    to_date,
                )

                if result.get("status") == "OK":
                    results.append(result)

            except Exception as exc:
                results.append(
                    {
                        "status": "ERROR",
                        "instrument": instrument,
                        "error": str(exc),
                    }
                )

        results.sort(
            key=lambda item: item.get(
                "opportunity_score",
                {},
            ).get("score", -1),
            reverse=True,
        )

        return results
