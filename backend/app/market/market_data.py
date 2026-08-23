from app.analytics.data_quality import DataQualityGate
from datetime import datetime, timedelta
from typing import Any

from app.brokers.zerodha.client import ZerodhaClient
from app.market.kite_bridge_client import KiteBridgeClient

class MarketDataEngine:
    """
    Normalized market-data layer for AlphaTrader.

    Responsibilities:
    - Resolve NSE/BSE symbols to instrument tokens
    - Fetch live quotes and market depth
    - Fetch historical OHLCV/OI candles
    - Build 4H candles from 1H data
    """

    def __init__(self) -> None:
        self.client = ZerodhaClient()
        self.kite_bridge = KiteBridgeClient()
        self._instrument_master_cache: dict[str, dict[str, dict[str, Any]]] = {}
        self._instrument_cache: dict[str, dict[str, Any]] = {}
        
        self.quality_gate = DataQualityGate()

    # ---------------------------------------------------------
    # Instrument resolution
    # ---------------------------------------------------------

    def resolve_instrument(
        self,
        instrument: str,
    ) -> dict[str, Any]:
        """
        Resolve an instrument such as NSE:KAYNES to its Kite
        instrument metadata.

        The exchange instrument master is cached once per
        MarketDataEngine instance to avoid repeated Zerodha
        instrument-master requests during scanning.
        """

        if instrument in self._instrument_cache:
            return self._instrument_cache[instrument]

        if ":" in instrument:
            exchange, symbol = instrument.split(
                ":",
                1,
            )
        else:
            exchange = "NSE"
            symbol = instrument
            instrument = f"{exchange}:{symbol}"

        if exchange not in self._instrument_master_cache:
            instruments = self.client.instruments(exchange)

            master = {}

            for item in instruments:
                tradingsymbol = item.get(
                    "tradingsymbol"
                )

                if not tradingsymbol:
                    continue

                master[tradingsymbol] = item

            self._instrument_master_cache[exchange] = master

        item = self._instrument_master_cache[exchange].get(
            symbol
        )

        if item is None:
            raise ValueError(
                f"Instrument not found: {instrument}"
            )

        result = {
            "instrument": f"{exchange}:{symbol}",
            "exchange": exchange,
            "tradingsymbol": symbol,
            "instrument_token": item["instrument_token"],
            "exchange_token": item.get("exchange_token"),
            "name": item.get("name"),
            "segment": item.get("segment"),
            "instrument_type": item.get("instrument_type"),
        }

        self._instrument_cache[instrument] = result

        return result

    # ---------------------------------------------------------
    # Live market quote
    # ---------------------------------------------------------

    def get_quote(self, instrument: str) -> dict[str, Any]:
        """Return live quote including order-book depth."""

        quote = self.client.quote([instrument])

        if instrument not in quote:
            raise ValueError(
                f"No quote returned for {instrument}"
            )

        return quote[instrument]

    # ---------------------------------------------------------
    # Historical candles
    # ---------------------------------------------------------

    def get_historical(
        self,
        instrument: str,
        interval: str,
        from_date: str,
        to_date: str,
        oi: bool = False,
    ) -> list:
        """
        Fetch historical candles.

        Supported intervals include:
        5minute
        15minute
        30minute
        60minute
        day
        """

        metadata = self.resolve_instrument(instrument)

        return self.client.historical_data(
            instrument_token=metadata["instrument_token"],
            from_date=from_date,
            to_date=to_date,
            interval=interval,
            oi=oi,
        )

    # ---------------------------------------------------------
    # 4H candles
    # ---------------------------------------------------------

    @staticmethod
    def build_4h_candles(hourly_candles: list) -> list:
        """
        Aggregate 1H candles into 4H candles.

        Expected input format from Kite:

        [
            {
                "date": ...,
                "open": ...,
                "high": ...,
                "low": ...,
                "close": ...,
                "volume": ...,
                "oi": ...
            }
        ]
        """

        if not hourly_candles:
            return []

        result = []
        bucket = []

        for candle in hourly_candles:
            bucket.append(candle)

            if len(bucket) == 4:
                result.append(
                    MarketDataEngine._aggregate_candles(bucket)
                )
                bucket = []

        # Preserve an incomplete final candle group.
        if bucket:
            result.append(
                MarketDataEngine._aggregate_candles(bucket)
            )

        return result

    @staticmethod
    def _aggregate_candles(candles: list) -> dict:
        """Aggregate a group of hourly candles."""

        first = candles[0]
        last = candles[-1]

        result = {
            "date": first["date"],
            "open": first["open"],
            "high": max(c["high"] for c in candles),
            "low": min(c["low"] for c in candles),
            "close": last["close"],
            "volume": sum(c.get("volume", 0) for c in candles),
        }

        if "oi" in first:
            result["oi"] = last.get("oi", 0)

        return result

    def get_interim_data_package_from_bridge(
        self,
        instrument: str,
        to_date: str,
        intraday_days: int = 3,
        hourly_days: int = 30,
        daily_days: int = 180,
        existing_quote: dict[str, Any] | None = None,
    ):

        """
        Bounded market-data package for the Kite Bridge Interim Scanner.

        This deliberately limits historical payload size while preserving
        the full historical package used by the evolving AlphaTrader engine.
        Read-only; Kite Bridge remains the authoritative market-data source.
        """
        end = datetime.fromisoformat(to_date)

        intraday_from = (
            end - timedelta(days=intraday_days)
        ).strftime("%Y-%m-%d")

        hourly_from = (
            end - timedelta(days=hourly_days)
        ).strftime("%Y-%m-%d")

        daily_from = (
            end - timedelta(days=daily_days)
        ).strftime("%Y-%m-%d")

        bridge_package = (
            self.kite_bridge.get_market_data_package(
                instrument=instrument,
                intraday_from=intraday_from,
                hourly_from=hourly_from,
                daily_from=daily_from,
                to_date=to_date,
            )
        )

        if existing_quote is not None:
            quote_data = existing_quote
        else:
            quote_result = (
                self.kite_bridge.get_instrument_quote(
                    instrument=instrument,
                )
            )
            quote_data = quote_result.get(
                "quote",
                {},
            )

        historical = bridge_package.get("data", {})
        package = {
            "instrument": instrument,
            "metadata": {
                "instrument_token": bridge_package.get(
                    "instrument_token"
                ),
            },
            "quote": quote_data,

            "historical": {
                "5m": historical.get("5minute", []),
                "1h": historical.get("60minute", []),
                "4h": historical.get("4hour", []),
                "1d": historical.get("day", []),
            },
            "lookbacks": {
                "5m": intraday_from,
                "1h": hourly_from,
                "4h": hourly_from,
                "1d": daily_from,
                "to": to_date,
            },
            "retrieved_at": bridge_package.get("retrieved_at"),
            "source": bridge_package.get(
                "source",
                "ZERODHA_KITE",
            ),
            "read_only": True,
            "scanner": "KITE_BRIDGE_INTERIM_V0",
        }

        return package


    # ---------------------------------------------------------
    # Complete V56.9 data package
    # ---------------------------------------------------------

    def get_v56_data_package(
        self,
        instrument: str,
        from_date: str,
        to_date: str,
    ) -> dict[str, Any]:
        """
        Retrieve the complete V56.9 market-data package.

        The caller-supplied date range is retained for compatibility,
        but each timeframe uses an appropriate historical lookback.
        """
        return self.get_v56_data_package_from_bridge(
            instrument=instrument,
            from_date=from_date,
            to_date=to_date,
        )

        metadata = self.resolve_instrument(instrument)

        quote = self.get_quote(instrument)

        end = datetime.fromisoformat(to_date)

        # Appropriate analytical lookbacks.
        intraday_from = (
            end - timedelta(days=30)
        ).strftime("%Y-%m-%d")

        hourly_from = (
            end - timedelta(days=180)
        ).strftime("%Y-%m-%d")

        daily_from = (
            end - timedelta(days=365)
        ).strftime("%Y-%m-%d")

        candles_5m = self.get_historical(
            instrument,
            "5minute",
            intraday_from,
            to_date,
        )

        candles_1h = self.get_historical(
            instrument,
            "60minute",
            hourly_from,
            to_date,
        )

        candles_1d = self.get_historical(
            instrument,
            "day",
            daily_from,
            to_date,
        )

        candles_4h = self.build_4h_candles(
            candles_1h
        )

        return {
            "instrument": instrument,
            "metadata": metadata,
            "quote": quote,
            "historical": {
                "5m": candles_5m,
                "1h": candles_1h,
                "4h": candles_4h,
                "1d": candles_1d,
            },
            "lookbacks": {
                "5m": intraday_from,
                "1h": hourly_from,
                "4h": hourly_from,
                "1d": daily_from,
                "to": to_date, 
            },
            "retrieved_at": datetime.now().isoformat(),
        }

    def get_v56_data_package_with_quality(
        self,
        instrument: str,
        from_date: str,
        to_date: str,
        existing_quote: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """
        Retrieve the complete V56.9 market-data package and
        immediately run the Data Quality Gate.

        An existing quote may be supplied to avoid an
        additional live quote request.
        """
        package = self.get_v56_data_package_from_bridge(
            instrument=instrument,
            from_date=from_date,
            to_date=to_date,
            existing_quote=existing_quote,
        )

        quality = self.quality_gate.evaluate(package)
        package["data_quality"] = quality

        return package

    def get_v56_data_package_from_bridge(
        self,
        instrument: str,
        from_date: str,
        to_date: str,
        existing_quote: dict[str, Any] | None = None,
    ) -> dict[str, Any]:

        end = datetime.fromisoformat(to_date)

        intraday_from = (
            end - timedelta(days=30)
        ).strftime("%Y-%m-%d")

        hourly_from = (
            end - timedelta(days=180)
        ).strftime("%Y-%m-%d")

        daily_from = (
            end - timedelta(days=365)
        ).strftime("%Y-%m-%d")

        """
        Retrieve the V56.9 market-data package through
        Kite Bridge.

        Kite Bridge is the authoritative market-data source.
        AlphaTrader remains responsible for analysis and
        decision-making.
        """

        bridge_package = (
            self.kite_bridge.get_market_data_package(
                instrument=instrument,
                intraday_from=intraday_from,
                hourly_from=hourly_from,
                daily_from=daily_from,
                to_date=to_date,
            )
        )

        if existing_quote is not None:
            quote_data = existing_quote
        else:
            quote_result = (
                self.kite_bridge.get_instrument_quote(
                    instrument=instrument,
                )
            )
            quote_data = quote_result.get(
                "quote",
                {},
            )

        historical = bridge_package.get(
            "data",
            {},
        )

        package = {
            "instrument": instrument,
            "metadata": {
                "instrument_token": bridge_package.get(
                    "instrument_token"
                ),
            },

            "quote": quote_data,

            "historical": {
                "5m": historical.get(
                    "5minute",
                    [],
                ),
                "1h": historical.get(
                    "60minute",
                    [],
                ),
                "4h": historical.get(
                    "4hour",
                    [],
                ),
                "1d": historical.get(
                    "day",
                    [],
                ),
            },
            "lookbacks": {
                 "5m": intraday_from,
                 "1h": hourly_from,
                 "4h": hourly_from,
                 "1d": daily_from,
                 "to": to_date,
            },
            "retrieved_at": (
                bridge_package.get(
                    "retrieved_at"
                )
            ),
            "source": bridge_package.get(
                "source",
                "ZERODHA_KITE",
            ),
            "read_only": bridge_package.get(
                "read_only",
                True,
            ),
        }

        quality = self.quality_gate.evaluate(
            package
        )

        package["data_quality"] = quality

        return package
