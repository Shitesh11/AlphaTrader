from app.providers.market_data import MarketQuote
from app.providers.yfinance_provider import YahooFinanceProvider


class ProviderManager:

    def __init__(self):
        self.yahoo = YahooFinanceProvider()

    def get_quote(self, symbol: str) -> MarketQuote:
        return self.yahoo.get_quote(symbol)
