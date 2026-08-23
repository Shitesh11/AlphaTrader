import yfinance as yf
from app.providers.market_data import MarketQuote


class YahooFinanceProvider:

    def get_quote(self, symbol: str) -> MarketQuote:

        ticker = yf.Ticker(symbol)

        info = ticker.fast_info

        return MarketQuote(
            symbol=symbol,
            price=float(info["lastPrice"]),
            change=0,
            change_percent=0,
            volume=int(info["lastVolume"]),
        )
