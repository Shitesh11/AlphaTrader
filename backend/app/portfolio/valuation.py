from app.providers.provider_manager import ProviderManager

provider = ProviderManager()


def calculate_position(holding):

    quote = provider.get_quote(f"{holding.symbol}.NS")

    current_price = quote.price

    invested = holding.quantity * holding.average_price

    current_value = holding.quantity * current_price

    profit = current_value - invested

    profit_percent = (profit / invested) * 100

    return {
        "symbol": holding.symbol,
        "quantity": holding.quantity,
        "buy_price": holding.average_price,
        "current_price": current_price,
        "invested": invested,
        "current_value": current_value,
        "profit": profit,
        "profit_percent": round(profit_percent, 2),
    }
