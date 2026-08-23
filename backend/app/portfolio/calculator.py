from collections import defaultdict

from app.models.transaction import Transaction


def calculate_holdings(transactions):
    holdings = defaultdict(lambda: {
        "symbol": "",
        "quantity": 0,
        "invested": 0.0
    })

    for tx in transactions:

        symbol = tx.symbol

        holdings[symbol]["symbol"] = symbol

        if tx.transaction_type.upper() == "BUY":

            holdings[symbol]["quantity"] += tx.quantity

            holdings[symbol]["invested"] += (
                tx.quantity * tx.price
            )

        elif tx.transaction_type.upper() == "SELL":

            holdings[symbol]["quantity"] -= tx.quantity

    return list(holdings.values())