from typing import Any

import requests
import time
from app.core.version import ALPHATRADER_VERSION

class KiteBridgeClient:
    """
    Read-only client for the local Kite Bridge MCP server.

    AlphaTrader uses Kite Bridge as its authoritative market-data
    gateway instead of connecting directly to Zerodha.
    """

    def __init__(
        self,
        base_url: str = "http://127.0.0.1:8001",
        bridge_key: str = "kite-bridge-dev-key",
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.bridge_key = bridge_key
        self.session_id: str | None = None
        self._historical_cache: dict[
            tuple[str, str, str, str, str, bool],
            tuple[float, dict[str, Any]],
        ] = {}
        self._historical_cache_ttl = 300

    def _headers(self) -> dict[str, str]:
        headers = {
            "X-Kite-Bridge-Key": self.bridge_key,
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
        }

        if self.session_id:
            headers["Mcp-Session-Id"] = self.session_id

        return headers

    def initialize(self) -> None:
        """
        Establish a new MCP session with Kite Bridge.
        """

        response = requests.post(
            f"{self.base_url}/mcp",
            headers=self._headers(),
            json={
                "jsonrpc": "2.0",
                "id": 1,
                "method": "initialize",
                "params": {
                    "protocolVersion": "2025-03-26",
                    "capabilities": {},
                    "clientInfo": {
                        "name": "AlphaTrader",
                        "version": ALPHATRADER_VERSION,
                    },
                },
            },
            timeout=30,
        )

        response.raise_for_status()

        self.session_id = response.headers.get("mcp-session-id")

        requests.post(
            f"{self.base_url}/mcp",
            headers=self._headers(),
            json={
                "jsonrpc": "2.0",
                "method": "notifications/initialized",
                "params": {},
            },
            timeout=30,
        )

    def _call(
        self,
        name: str,
        arguments: dict[str, Any],
        request_id: int = 2,
    ) -> Any:
        """
        Call an MCP tool on Kite Bridge.
        """

        if not self.session_id:
            self.initialize()

        response = requests.post(
            f"{self.base_url}/mcp",
            headers=self._headers(),
            json={
                "jsonrpc": "2.0",
                "id": request_id,
                "method": "tools/call",
                "params": {
                    "name": name,
                    "arguments": arguments,
                },
            },
            timeout=60,
        )

        if response.status_code == 404:
            self.session_id = None
            self.initialize()

        response.raise_for_status()
        payload = self._parse_response(
            response.text
        )

        if "error" in payload:
            error_message = payload["error"].get(
                "message",
                "Kite Bridge MCP error.",
            )

            if (
                "Session not found" in error_message
                or "Missing session ID" in error_message
            ):
                self.session_id = None
                self.initialize()

                response = requests.post(
                    f"{self.base_url}/mcp",
                    headers=self._headers(),
                    json={
                        "jsonrpc": "2.0",
                        "id": request_id,
                        "method": "tools/call",
                        "params": {
                            "name": name,
                            "arguments": arguments,
                        },
                    },
                    timeout=60,
                )

                response.raise_for_status()
                payload = self._parse_response(
                    response.text
                )

            if "error" in payload:
                raise RuntimeError(
                    payload["error"].get(
                        "message",
                        "Kite Bridge MCP error.",
                    )
                )


        result = payload.get(
            "result",
            {},
        )

        if result.get("isError"):
            raise RuntimeError(
                "Kite Bridge tool returned an error."
            )

        content = result.get(
            "content",
            [],
        )

        return self._parse_tool_content(content)

    @staticmethod
    def _parse_response(
        text: str,
    ) -> dict[str, Any]:
        """
        Parse the JSON-RPC payload from a Streamable HTTP
        response.
        """

        import json

        for line in text.splitlines():
            if line.startswith("data: "):
                return json.loads(
                    line[6:]
                )

        return json.loads(text)

    @staticmethod
    def _parse_tool_content(
        content: list[dict[str, Any]],
    ) -> Any:
        """
        Parse MCP text content into Python data.

        The current Kite Bridge tools return each candle or
        structured result as a JSON text item.
        """

        import json

        values = []

        for item in content:
            text = item.get("text", "")

            try:
                values.append(
                    json.loads(text)
                )
            except json.JSONDecodeError:
                values.append(text)

        if len(values) == 1:
            return values[0]

        return values

    def get_instrument_quote(
        self,
        instrument: str,
    ) -> dict[str, Any]:
        """
        Retrieve the current live quote from Kite Bridge.
        """

        result = self._call(
            "get_instrument_quote",
            {
                "instrument": instrument,
            },
            request_id=15,
        )

        if not isinstance(result, dict):
            raise RuntimeError(
                "Invalid quote returned by Kite Bridge."
            )

        if result.get("status") != "OK":
            raise RuntimeError(
                result.get(
                    "error",
                    "Kite Bridge quote request failed.",
                )
            )

        return result

    def get_market_data_package(
        self,
        instrument: str,
        intraday_from: str,
        hourly_from: str,
        daily_from: str,
        to_date: str,
        oi: bool = False,
    ) -> dict[str, Any]:
        """
        Retrieve the authoritative V56.9 market-data package
        from Kite Bridge.
        """
        cache_key = (
            instrument,
            intraday_from,
            hourly_from,
            daily_from,
            to_date,
            oi,
        )

        cached = self._historical_cache.get(cache_key)

        if cached:
            cached_at, cached_result = cached

            if time.time() - cached_at < self._historical_cache_ttl:
                return cached_result

        result = self._call(
            "get_market_data_package",
            {
                "instrument": instrument,
                "intraday_from": intraday_from,
                "hourly_from": hourly_from,
                "daily_from": daily_from,
                "to_date": to_date,
                "oi": oi,
            },
            request_id=10,
        )

        if not isinstance(result, dict):
            raise RuntimeError(
                "Invalid market-data package returned "
                "by Kite Bridge."
            )

        if result.get("status") != "OK":
            raise RuntimeError(
                result.get(
                    "error",
                    "Kite Bridge market-data package failed.",
                )
            )

        self._historical_cache[cache_key] = (
            time.time(),
            result,
        )

        return result

    def get_kite_status(self) -> dict[str, Any]:
        """Return current Kite Bridge authentication status."""

        return self._call(
            "get_kite_status",
            {},
            request_id=20,
        )
