from typing import Any


class PortfolioSnapshotAdapter:
    """
    Normalizes the authoritative Kite Bridge portfolio snapshot
    into the structure consumed by AlphaTrader.

    This adapter NEVER connects directly to Zerodha.

    The authoritative live-data source is Kite Bridge.
    """

    SOURCE = "ZERODHA_KITE"

    @staticmethod
    def validate_snapshot(
        snapshot: dict[str, Any],
    ) -> dict[str, Any]:
        """
        Validate the authoritative Kite Bridge snapshot.
        """

        if not isinstance(snapshot, dict):
            return {
                "status": "INVALID",
                "reason": "Snapshot is not a dictionary.",
            }

        required_fields = {
            "snapshot_timestamp",
            "source",
            "holdings",
            "positions",
            "live_quotes",
            "data_quality",
        }

        missing = sorted(
            required_fields
            - set(snapshot.keys())
        )

        if missing:
            return {
                "status": "INVALID",
                "reason": "Required snapshot fields missing.",
                "missing_fields": missing,
            }

        if snapshot.get("source") != "ZERODHA_KITE":
            return {
                "status": "INVALID",
                "reason": "Snapshot source is not Zerodha Kite.",
            }

        if not snapshot.get("read_only", False):
            return {
                "status": "INVALID",
                "reason": "Snapshot is not marked read-only.",
            }

        overall_quality = (
            snapshot
            .get("data_quality", {})
            .get("overall", {})
            .get("status")
        )

        if overall_quality != "OK":
            return {
                "status": "INSUFFICIENT",
                "reason": (
                    "Authoritative snapshot failed "
                    "the overall data-quality check."
                ),
                "data_quality": snapshot.get(
                    "data_quality",
                    {},
                ),
            }

        return {
            "status": "OK",
        }

    @staticmethod
    def enrich_holdings(
        snapshot: dict[str, Any],
    ) -> list[dict[str, Any]]:
        """
        Add current live price to each holding.

        Prices come exclusively from the authoritative
        Kite Bridge snapshot.
        """

        validation = (
            PortfolioSnapshotAdapter
            .validate_snapshot(snapshot)
        )

        if validation["status"] != "OK":
            raise ValueError(
                validation["reason"]
            )

        holdings = snapshot.get(
            "holdings",
            [],
        )

        quotes = snapshot.get(
            "live_quotes",
            {},
        )

        enriched = []

        for holding in holdings:

            if not isinstance(
                holding,
                dict,
            ):
                continue

            item = dict(holding)

            symbol = item.get(
                "tradingsymbol"
            )

            if not symbol:
                continue

            exchange = item.get(
                "exchange",
                "NSE",
            )

            instrument = (
                f"{exchange}:{symbol}"
            )

            quote = quotes.get(
                instrument,
                {},
            )

            item["instrument"] = instrument

            item["current_price"] = (
                quote.get("last_price")
            )

            item["live_quote"] = quote

            enriched.append(item)

        return enriched

    @staticmethod
    def get_holdings(
        snapshot: dict[str, Any],
    ) -> list[dict[str, Any]]:
        """
        Return holdings from the authoritative snapshot
        after validation.
        """

        validation = (
            PortfolioSnapshotAdapter
            .validate_snapshot(snapshot)
        )

        if validation["status"] != "OK":
            raise ValueError(
                validation["reason"]
            )

        return (
            PortfolioSnapshotAdapter
            .enrich_holdings(snapshot)
        )
