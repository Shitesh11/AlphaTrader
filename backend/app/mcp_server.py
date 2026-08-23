from datetime import datetime, timezone
from mcp.server.transport_security import TransportSecuritySettings
from datetime import datetime, timedelta
from typing import Any

from mcp.server.mcpserver import MCPServer
import time

from app.brokers.zerodha.client import ZerodhaClient

mcp = MCPServer("Kite Bridge")
_SHARED_MARKET_DATA_ENGINE = None

_MARKET_DATA_REQUEST_GAP = 2.0
_LAST_MARKET_DATA_REQUEST = 0.0

def _aggregate_4h_candles(
    hourly_candles: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Aggregate sequential 1H candles into 4H candles."""

    if not hourly_candles:
        return []

    result = []
    bucket = []

    for candle in hourly_candles:
        bucket.append(candle)

        if len(bucket) == 4:
            result.append(
                {
                    "date": bucket[0]["date"],
                    "open": bucket[0]["open"],
                    "high": max(
                        item["high"]
                        for item in bucket
                    ),
                    "low": min(
                        item["low"]
                        for item in bucket
                    ),
                    "close": bucket[-1]["close"],
                    "volume": sum(
                        item.get("volume", 0)
                        for item in bucket
                    ),
                }
            )

            if "oi" in bucket[0]:
                result[-1]["oi"] = bucket[-1].get(
                    "oi",
                    0,
                )

            bucket = []

    if bucket:
        result.append(
            {
                "date": bucket[0]["date"],
                "open": bucket[0]["open"],
                "high": max(
                    item["high"]
                    for item in bucket
                ),
                "low": min(
                    item["low"]
                    for item in bucket
                ),
                "close": bucket[-1]["close"],
                "volume": sum(
                    item.get("volume", 0)
                    for item in bucket
                ),
            }
        )

        if "oi" in bucket[0]:
            result[-1]["oi"] = bucket[-1].get(
                "oi",
                0,
            )

    return result

def client() -> ZerodhaClient:
    return ZerodhaClient()


@mcp.tool()
def get_portfolio_snapshot() -> dict:
    """
    Return one authoritative live Zerodha portfolio snapshot.

    This is the canonical live-data input for AlphaTrader V56.9.

    Includes:
    - snapshot timestamp
    - authentication status
    - long-term holdings
    - current positions
    - live market quotes and depth
    - data-quality status for each component

    This tool is read-only and never places or modifies orders.
    """

    snapshot_time = datetime.now(timezone.utc).isoformat()

    kite = client()

    result = {
        "snapshot_timestamp": snapshot_time,
        "source": "ZERODHA_KITE",
        "read_only": True,
        "status": "OK",
        "data_quality": {},
        "holdings": [],
        "positions": {},
        "live_quotes": {},
    }

    # ---------------------------------------------------------
    # Holdings
    # ---------------------------------------------------------

    try:
        holdings = kite.holdings()

        result["holdings"] = holdings
        result["data_quality"]["holdings"] = {
            "status": "OK",
            "count": len(holdings),
        }

    except Exception as exc:
        result["data_quality"]["holdings"] = {
            "status": "ERROR",
            "error": str(exc),
        }
        result["status"] = "PARTIAL"

    # ---------------------------------------------------------
    # Positions
    # ---------------------------------------------------------

    try:
        positions = kite.positions()

        result["positions"] = positions
        result["data_quality"]["positions"] = {
            "status": "OK",
        }

    except Exception as exc:
        result["data_quality"]["positions"] = {
            "status": "ERROR",
            "error": str(exc),
        }
        result["status"] = "PARTIAL"

    # ---------------------------------------------------------
    # Build instrument universe
    # ---------------------------------------------------------

    instruments = set()

    for holding in result["holdings"]:
        if not isinstance(holding, dict):
            continue

        symbol = holding.get("tradingsymbol")

        if not symbol:
            continue

        exchange = holding.get("exchange", "NSE")

        instruments.add(
            f"{exchange}:{symbol}"
        )

    # Positions contain "net" and "day" lists.
    position_groups = (
        result["positions"]
        if isinstance(result["positions"], dict)
        else {}
    )

    for group_name in ("net", "day"):
        group = position_groups.get(
            group_name,
            [],
        )

        if not isinstance(group, list):
            continue

        for position in group:
            if not isinstance(position, dict):
                continue

            symbol = position.get("tradingsymbol")

            if not symbol:
                continue

            exchange = position.get(
                "exchange",
                "NSE",
            )

            instruments.add(
                f"{exchange}:{symbol}"
            )

    # ---------------------------------------------------------
    # Live quotes
    # ---------------------------------------------------------

    if instruments:
        try:
            quote_data = kite.quote(
                sorted(instruments)
            )

            result["live_quotes"] = quote_data

            result["data_quality"]["live_quotes"] = {
                "status": "OK",
                "requested": len(instruments),
                "received": len(quote_data),
            }

        except Exception as exc:
            result["data_quality"]["live_quotes"] = {
                "status": "ERROR",
                "error": str(exc),
            }
            result["status"] = "PARTIAL"

    else:
        result["data_quality"]["live_quotes"] = {
            "status": "NOT_AVAILABLE",
            "reason": "No instruments found.",
        }

    # ---------------------------------------------------------
    # Final data-quality assessment
    # ---------------------------------------------------------

    failed_components = [
        name
        for name, quality in result["data_quality"].items()
        if quality.get("status") == "ERROR"
    ]

    if failed_components:
        result["status"] = "PARTIAL"
        result["data_quality"]["overall"] = {
            "status": "PARTIAL",
            "failed_components": failed_components,
        }
    else:
        result["data_quality"]["overall"] = {
            "status": "OK",
        }

    return result

@mcp.tool()
def get_kite_status() -> dict:
    """Return the current Zerodha authentication status."""
    try:
        data = client().profile()
        return {
            "authenticated": True,
            "profile": data,
        }
    except Exception as exc:
        return {
            "authenticated": False,
            "error": str(exc),
        }


@mcp.tool()
def get_live_prices(instruments: list[str]) -> dict:
    """
    Get the latest live traded prices from Zerodha Kite.

    Instruments use Kite format such as NSE:KAYNES.
    """
    try:
        return client().ltp(instruments)
    except Exception as exc:
        return {
            "error": f"Unable to fetch live prices: {exc}"
        }


@mcp.tool()
def get_market_quote(instruments: list[str]) -> dict:
    """
    Get full live market quotes from Zerodha Kite.

    Includes LTP, OHLC, volume, OI where available,
    buy/sell quantities and bid/ask market depth.

    Instruments use Kite format such as NSE:KAYNES.
    """
    try:
        return client().quote(instruments)
    except Exception as exc:
        return {
            "error": f"Unable to fetch market quotes: {exc}"
        }


@mcp.tool()
def get_historical_data(
    instrument_token: int,
    from_date: str,
    to_date: str,
    interval: str,
    oi: bool = False,
) -> list:
    """
    Get historical OHLCV/OI candle data from Zerodha Kite.

    Supported intervals include:
    5minute, 15minute, 30minute, 60minute and day.

    Dates use YYYY-MM-DD format.
    """
    try:
        return client().historical_data(
            instrument_token=instrument_token,
            from_date=from_date,
            to_date=to_date,
            interval=interval,
            oi=oi,
        )
    except Exception as exc:
        return [
            {
                "error": (
                    f"Unable to fetch historical data: {exc}"
                )
            }
        ]


@mcp.tool()
def get_instrument_historical_data(
    instrument: str,
    from_date: str,
    to_date: str,
    interval: str,
    oi: bool = False,
) -> list:
    """
    Resolve an NSE/BSE instrument and return its historical
    OHLCV/OI candles from Zerodha Kite.

    Instruments use Kite format such as NSE:KAYNES.

    Supported intervals include:
    5minute, 15minute, 30minute, 60minute and day.
    """
    try:
        if ":" in instrument:
            exchange, symbol = instrument.split(":", 1)
        else:
            exchange = "NSE"
            symbol = instrument

        instruments = client().instruments(exchange)

        metadata = None

        for item in instruments:
            if item.get("tradingsymbol") == symbol:
                metadata = item
                break

        if metadata is None:
            return [
                {
                    "error": (
                        f"Instrument not found: {instrument}"
                    )
                }
            ]

        return client().historical_data(
            instrument_token=metadata["instrument_token"],
            from_date=from_date,
            to_date=to_date,
            interval=interval,
            oi=oi,
        )

    except Exception as exc:
        return [
            {
                "error": (
                    "Unable to fetch historical data: "
                    f"{exc}"
                )
            }
        ]
@mcp.tool()
def get_instrument_quote(
    instrument: str,
) -> dict[str, Any]:
    """
    Resolve an NSE/BSE instrument and return its current
    live Kite quote.

    This is read-only market data.
    """

    try:
        if ":" in instrument:
            exchange, symbol = instrument.split(
                ":",
                1,
            )
        else:
            exchange = "NSE"
            symbol = instrument

        instruments = client().instruments(exchange)

        metadata = None

        for item in instruments:
            if item.get("tradingsymbol") == symbol:
                metadata = item
                break

        if metadata is None:
            return {
                "status": "ERROR",
                "instrument": instrument,
                "error": (
                    f"Instrument not found: {instrument}"
                ),
            }

        quote = client().quote([instrument])

        if instrument not in quote:
            return {
                "status": "ERROR",
                "instrument": instrument,
                "error": (
                    f"No quote returned for {instrument}"
                ),
            }

        return {
            "status": "OK",
            "source": "ZERODHA_KITE",
            "read_only": True,
            "instrument": instrument,
            "instrument_token": metadata[
                "instrument_token"
            ],
            "quote": quote[instrument],
        }

    except Exception as exc:
        return {
            "status": "ERROR",
            "source": "ZERODHA_KITE",
            "read_only": True,
            "instrument": instrument,
            "error": (
                f"Unable to fetch quote: {exc}"
            ),
        }

# ---------------------------------------------------------
# Market-data package cache
# ---------------------------------------------------------

_MARKET_DATA_PACKAGE_CACHE = {}
_MARKET_DATA_PACKAGE_CACHE_TTL = 300


@mcp.tool()
def get_market_data_package(
    instrument: str,
    intraday_from: str,
    hourly_from: str,
    daily_from: str,
    to_date: str,
    oi: bool = False,
) -> dict[str, Any]:
    """
    Return the consolidated market-data package required by
    AlphaTrader V56.9.

    Includes:
    - 5-minute candles
    - 60-minute candles
    - derived 4-hour candles
    - daily candles

    Read-only. Uses a short-lived Bridge-side cache to avoid
    repeated Zerodha historical requests.
    """
    global _LAST_MARKET_DATA_REQUEST

    import time

    cache_key = (
        instrument,
        intraday_from,
        hourly_from,
        daily_from,
        to_date,
        oi,
    )

    cached = _MARKET_DATA_PACKAGE_CACHE.get(
        cache_key
    )

    if cached is not None:
        cached_at, cached_result = cached

        if (
            time.time() - cached_at
            < _MARKET_DATA_PACKAGE_CACHE_TTL
        ):
            return cached_result

        del _MARKET_DATA_PACKAGE_CACHE[cache_key]

    try:
        if ":" in instrument:
            exchange, symbol = instrument.split(
                ":",
                1,
            )
        else:
            exchange = "NSE"
            symbol = instrument

        instruments = client().instruments(exchange)

        metadata = None

        for item in instruments:
            if item.get("tradingsymbol") == symbol:
                metadata = item
                break

        if metadata is None:
            return {
                "status": "ERROR",
                "instrument": instrument,
                "error": (
                    f"Instrument not found: {instrument}"
                ),
            }

        token = metadata["instrument_token"]

        client_instance = client()

        elapsed = (
            time.time()
            - _LAST_MARKET_DATA_REQUEST
        )

        if elapsed < _MARKET_DATA_REQUEST_GAP:
            time.sleep(
                _MARKET_DATA_REQUEST_GAP
                - elapsed
            )

        _LAST_MARKET_DATA_REQUEST = time.time()
        candles_5m = client_instance.historical_data(
            instrument_token=token,
            from_date=intraday_from,
            to_date=to_date,
            interval="5minute",
            oi=oi,
        )

        time.sleep(0.25)

        elapsed = (
            time.time()
            - _LAST_MARKET_DATA_REQUEST
        )

        if elapsed < _MARKET_DATA_REQUEST_GAP:
            time.sleep(
                _MARKET_DATA_REQUEST_GAP
                - elapsed
            )

        _LAST_MARKET_DATA_REQUEST = time.time()
        candles_1h = client_instance.historical_data(
            instrument_token=token,
            from_date=hourly_from,
            to_date=to_date,
            interval="60minute",
            oi=oi,
        )

        time.sleep(0.25)

        elapsed = (
            time.time()
            - _LAST_MARKET_DATA_REQUEST
        )

        if elapsed < _MARKET_DATA_REQUEST_GAP:
            time.sleep(
                _MARKET_DATA_REQUEST_GAP
                - elapsed
            )

        _LAST_MARKET_DATA_REQUEST = time.time()
        candles_1d = client_instance.historical_data(
            instrument_token=token,
            from_date=daily_from,
            to_date=to_date,
            interval="day",
            oi=oi,
        )

        elapsed = (
            time.time()
            - _LAST_MARKET_DATA_REQUEST
        )

        if elapsed < _MARKET_DATA_REQUEST_GAP:
            time.sleep(
                _MARKET_DATA_REQUEST_GAP
                - elapsed
            )

        _LAST_MARKET_DATA_REQUEST = time.time()
        candles_4h = _aggregate_4h_candles(
            candles_1h
        )

        result = {
            "status": "OK",
            "source": "ZERODHA_KITE",
            "read_only": True,
            "instrument": instrument,
            "instrument_token": token,
            "from_date": intraday_from,
            "hourly_from": hourly_from,
            "daily_from": daily_from,
            "to_date": to_date,
            "data": {
                "5minute": candles_5m,
                "60minute": candles_1h,
                "4hour": candles_4h,
                "day": candles_1d,
            },
            "counts": {
                "5minute": len(candles_5m),
                "60minute": len(candles_1h),
                "4hour": len(candles_4h),
                "day": len(candles_1d),
            },
        }

        _MARKET_DATA_PACKAGE_CACHE[
            cache_key
        ] = (
            time.time(),
            result,
        )

        return result

    except Exception as exc:
        return {
            "status": "ERROR",
            "source": "ZERODHA_KITE",
            "read_only": True,
            "instrument": instrument,
            "error": (
                "Unable to build market-data package: "
                f"{exc}"
            ),
        }

@mcp.tool()
def get_interim_market_data_package(
    instrument: str,
    to_date: str,
    intraday_days: int = 3,
    hourly_days: int = 30,
    daily_days: int = 180,
) -> dict:
    """
    Return a bounded read-only market-data package for the
    Kite Bridge Interim Scanner.

    This limits historical payload size while providing:
    - 5-minute candles
    - 60-minute candles
    - derived 4-hour candles
    - daily candles
    - current live quote

    The full AlphaTrader historical-data path remains unchanged.
    """
    try:
        from app.market.market_data import MarketDataEngine

        engine = MarketDataEngine()

        return engine.get_interim_data_package_from_bridge(
            instrument=instrument,
            to_date=to_date,
            intraday_days=intraday_days,
            hourly_days=hourly_days,
            daily_days=daily_days,
        )

    except Exception as exc:
        return {
            "status": "ERROR",
            "source": "ZERODHA_KITE",
            "read_only": True,
            "instrument": instrument,
            "scanner": "KITE_BRIDGE_INTERIM_V0",
            "error": (
                f"Unable to fetch interim market data: {exc}"
            ),
        }


@mcp.tool()
def get_holdings() -> list:
    """Return long-term equity holdings from Zerodha."""
    try:
        return client().holdings()
    except Exception as exc:
        return [{"error": f"Unable to fetch holdings: {exc}"}]


@mcp.tool()
def get_positions() -> dict:
    """Return current net and day positions from Zerodha."""
    try:
        return client().positions()
    except Exception as exc:
        return {"error": f"Unable to fetch positions: {exc}"}


@mcp.tool()
def get_orders() -> list:
    """Return today's Zerodha orders."""
    try:
        return client().orders()
    except Exception as exc:
        return [{"error": f"Unable to fetch orders: {exc}"}]


@mcp.tool()
def get_trades() -> list:
    """Return today's executed Zerodha trades."""
    try:
        return client().trades()
    except Exception as exc:
        return [{"error": f"Unable to fetch trades: {exc}"}]


if __name__ == "__main__":

    transport_security = TransportSecuritySettings(
        allowed_hosts=[
            "127.0.0.1:*",
            "localhost:*",
            "[::1]:*",
            "transcript-mandate-over-residents.trycloudflare.com",        ],
        
        allowed_origins=[
            "http://127.0.0.1:*",
            "http://localhost:*",
        ],
    )

    mcp.run(
        transport="streamable-http",
        host="127.0.0.1",
        port=8001,
        transport_security=transport_security,
        stateless_http=True,
    )


@mcp.tool()
def scan_market_opportunities(
    to_date: str,
    limit: int = 10,
    min_volume: int = 100_000,
    min_price: float = 100.0,
    min_change_pct: float = 1.0,
    historical_limit: int = 25,
    quote_limit: int | None = None,
) -> dict:


    """
    Scan the NSE equity universe for market opportunities.

    Uses cached NSE universe data, live Zerodha quotes,
    and bounded historical analysis.

    Read-only. No orders.
    """

    from app.scanner.market_universe_scanner import (
        MarketUniverseScanner,
    )
    from app.scanner.market_opportunity_scanner import (
        MarketOpportunityScanner,
    )
    from app.market.market_data import (
        MarketDataEngine,
    )
    from app.scanner.interim_opportunity_scanner import (
        InterimOpportunityScanner,
    )
    from app.analytics.opportunity_engine import (
        AlphaTraderOpportunityEngine,
    )


    try:
        zerodha = client()

        universe_scanner = (
            MarketUniverseScanner(
                zerodha
            )
        )

        global _SHARED_MARKET_DATA_ENGINE

        if _SHARED_MARKET_DATA_ENGINE is None:
            _SHARED_MARKET_DATA_ENGINE = MarketDataEngine()

        opportunity_scanner = (
            InterimOpportunityScanner(
                _SHARED_MARKET_DATA_ENGINE
            )
        )

        alphatrader_engine = AlphaTraderOpportunityEngine()

        holdings = zerodha.holdings()

        scanner = MarketOpportunityScanner(
            universe_scanner,
            opportunity_scanner,
            alphatrader_engine,
            holdings=holdings,
        )

        scan_result = scanner.scan(
            to_date=to_date,
            limit=limit,
            min_volume=min_volume,
            min_price=min_price,
            min_change_pct=min_change_pct,
            historical_limit=historical_limit,
            quote_limit=quote_limit,
        )

        results = scan_result.get(
            "results",
            [],
        )

        return {
            "status": scan_result.get(
                "status",
                "OK",
            ),
            "source": "ZERODHA_KITE",
            "scanner": "KITE_BRIDGE_INTERIM_V0",
            "read_only": True,
            "requested_limit": limit,
            "historical_limit": historical_limit,
            "result_count": len(results),
            "scan_metadata": scan_result.get(
                "scan_metadata",
                {},
            ),
            "results": results,
        }

    except Exception as exc:
        return {
            "status": "ERROR",
            "source": "ZERODHA_KITE",
            "scanner": "KITE_BRIDGE_INTERIM_V0",
            "read_only": True,
            "error": (
                f"{type(exc).__name__}: {exc}"
            ),
        }
