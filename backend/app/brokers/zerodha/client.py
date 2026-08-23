import time
from pathlib import Path

from app.brokers.zerodha.config import ZerodhaConfig

from kiteconnect import KiteConnect


class ZerodhaClient:

    """Read-only gateway to the Zerodha Kite Connect API."""

    _last_request_time = 0.0
    _min_request_interval = 0.35

    def __init__(self) -> None:
        ZerodhaConfig.validate_credentials()

        self.kite = KiteConnect(
            api_key=ZerodhaConfig.api_key
        )

        self.kite.reqsession.timeout = (
            15,
            30,
        )

        if ZerodhaConfig.access_token:
            self.kite.set_access_token(
                ZerodhaConfig.access_token
            )

    @classmethod
    def _throttle(cls) -> None:

        now = time.monotonic()

        elapsed = (
            now - cls._last_request_time
        )

        if elapsed < cls._min_request_interval:

            time.sleep(
                cls._min_request_interval
                - elapsed
            )

        cls._last_request_time = (
            time.monotonic()
        )

    def login_url(self) -> str:

        """Return the Zerodha login URL."""

        self._throttle()

        return self.kite.login_url()

    def generate_session(
        self,
        request_token: str,
    ) -> dict:

        """Exchange a request token for an authenticated session."""

        self._throttle()

        data = self.kite.generate_session(
            request_token,
            api_secret=ZerodhaConfig.api_secret,
        )

        access_token = data["access_token"]

        ZerodhaConfig.access_token = (
            access_token
        )

        token_file = Path(
            ".kite_access_token"
        )

        token_file.write_text(
            access_token
        )

        token_file.chmod(0o600)

        self.kite.set_access_token(
            access_token
        )

        return data

    def profile(self) -> dict:

        """Return the authenticated Zerodha profile."""

        self._throttle()

        return self.kite.profile()

    def holdings(self) -> list:

        """Return long-term equity holdings."""

        self._throttle()

        return self.kite.holdings()

    def positions(self) -> dict:

        """Return current net and day positions."""

        self._throttle()

        return self.kite.positions()

    def orders(self) -> list:

        """Return today's orders."""

        self._throttle()

        return self.kite.orders()

    def trades(self) -> list:

        """Return today's executed trades."""

        self._throttle()

        return self.kite.trades()

    def ltp(
        self,
        instruments: list[str],
    ) -> dict:

        """Return latest traded prices for instruments."""

        self._throttle()

        return self.kite.ltp(
            instruments
        )

    def quote(
        self,
        instruments: list[str],
    ) -> dict:

        """Return full market quotes including OHLC, volume, OI and market depth."""

        self._throttle()

        return self.kite.quote(
            instruments
        )

    def historical_data(
        self,
        instrument_token: int,
        from_date: str,
        to_date: str,
        interval: str,
        oi: bool = False,
    ) -> list:

        """Return historical OHLCV/OI candles for an instrument."""

        self._throttle()

        return self.kite.historical_data(
            instrument_token,
            from_date,
            to_date,
            interval,
            oi=oi,
        )

    def instruments(
        self,
        exchange: str = "NSE",
    ) -> list:

        """Return instrument master for an exchange."""

        self._throttle()

        return self.kite.instruments(
            exchange
        )
