import csv
import io
import json
from pathlib import Path
from typing import Any

import requests


class MarketUniverseScanner:
    """
    Builds the NSE equity universe.

    NSE's official EQUITY_L.csv is the authoritative source
    for the listed NSE equity universe.

    Zerodha is used only to resolve the corresponding
    instrument metadata and instrument tokens.

    Included NSE equity series:
    - EQ
    - BE
    - BZ

    Read-only. No orders.
    """

    NSE_EQUITY_URL = (
        "https://nsearchives.nseindia.com/"
        "content/equities/EQUITY_L.csv"
    )

    CACHE_FILE = Path(".nse_equity_universe.json")

    ALLOWED_SERIES = {
        "EQ",
        "BE",
        "BZ",
    }

    def __init__(self, zerodha_client):
        self.client = zerodha_client

    def _download_nse_equity_list(self) -> list[dict[str, Any]]:
        """
        Download the official NSE equity security list.
        """

        response = requests.get(
            self.NSE_EQUITY_URL,
            headers={
                "User-Agent": "Mozilla/5.0",
                "Accept": "text/csv,*/*",
            },
            timeout=30,
        )

        response.raise_for_status()

        text = response.content.decode(
            "utf-8-sig",
            errors="replace",
        )

        reader = csv.DictReader(
            io.StringIO(text)
        )

        securities = []

        for row in reader:
            symbol = (
                row.get("SYMBOL") or ""
            ).strip()

            name = (
                row.get("NAME OF COMPANY") or ""
            ).strip()

            series = (
                row.get(" SERIES") or ""
            ).strip()

            isin = (
                row.get(" ISIN NUMBER") or ""
            ).strip()

            if not symbol:
                continue

            if series not in self.ALLOWED_SERIES:
                continue

            securities.append(
                {
                    "tradingsymbol": symbol,
                    "name": name,
                    "series": series,
                    "isin": isin,
                }
            )

        return securities

    def get_nse_equity_universe(
        self,
        tradable_only: bool = True,
        refresh: bool = False,
    ) -> list[dict[str, Any]]:

        if self.CACHE_FILE.exists() and not refresh:
            try:
                return json.loads(
                    self.CACHE_FILE.read_text()
                )
            except Exception:
                pass

        try:
            nse_securities = (
                self._download_nse_equity_list()
            )

        except Exception as exc:
            print(
                "NSE EQUITY LIST ERROR:",
                type(exc).__name__,
                "|",
                exc,
            )
            return []

        try:
            instruments = self.client.instruments(
                "NSE"
            )

        except Exception as exc:
            print(
                "ZERODHA INSTRUMENT ERROR:",
                type(exc).__name__,
                "|",
                exc,
            )
            return []

        zerodha_by_symbol = {}

        for item in instruments:
            symbol = (
                item.get("tradingsymbol") or ""
            ).strip()

            if not symbol:
                continue

            zerodha_by_symbol[symbol] = item

        universe = []

        for security in nse_securities:

            symbol = security["tradingsymbol"]

            item = zerodha_by_symbol.get(
                symbol
            )

            if not item:
                continue

            if (
                tradable_only
                and not item.get("tradingsymbol")
            ):
                continue

            universe.append(
                {
                    "instrument": (
                        f"NSE:{symbol}"
                    ),
                    "tradingsymbol": symbol,
                    "name": security["name"],
                    "series": security["series"],
                    "isin": security["isin"],
                    "instrument_token": (
                        item.get(
                            "instrument_token"
                        )
                    ),
                    "exchange": "NSE",
                    "segment": item.get(
                        "segment"
                    ),
                    "tick_size": item.get(
                        "tick_size"
                    ),
                    "lot_size": item.get(
                        "lot_size"
                    ),
                }
            )

        universe.sort(
            key=lambda x: (
                x["tradingsymbol"] or ""
            )
        )

        try:
            self.CACHE_FILE.write_text(
                json.dumps(
                    universe,
                    indent=2,
                )
            )

            print(
                "UNIVERSE CACHE CREATED:",
                len(universe),
            )

        except Exception as exc:
            print(
                "CACHE WRITE ERROR:",
                type(exc).__name__,
                "|",
                exc,
            )

        return universe

    def summary(self) -> dict[str, Any]:

        universe = (
            self.get_nse_equity_universe()
        )

        if not universe:
            return {
                "status": "UNAVAILABLE",
                "source": "NSE_EQUITY_L",
                "zerodha_mapping": "ZERODHA_KITE",
                "read_only": True,
                "exchange": "NSE",
                "instrument_count": 0,
                "cached": self.CACHE_FILE.exists(),
            }

        return {
            "status": "OK",
            "source": "NSE_EQUITY_L",
            "zerodha_mapping": "ZERODHA_KITE",
            "read_only": True,
            "exchange": "NSE",
            "instrument_count": len(
                universe
            ),
            "cached": self.CACHE_FILE.exists(),
            "sample": universe[:10],
        }
