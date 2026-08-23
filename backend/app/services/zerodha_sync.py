from sqlalchemy.orm import Session

from app.models.holding import Holding
from app.brokers.zerodha.client import ZerodhaClient


def sync_zerodha_holdings(db: Session):
    """
    Synchronize the local AlphaTrader holdings table
    with the current Zerodha equity holdings.
    """

    client = ZerodhaClient()
    zerodha_holdings = client.holdings()

    synced_symbols = set()

    for item in zerodha_holdings:
        symbol = item.get("tradingsymbol")
        quantity = item.get("quantity", 0)
        average_price = item.get("average_price", 0.0)
        current_price = item.get("last_price", 0.0)

        if not symbol:
            continue

        # Ignore positions with no actual holding quantity.
        if quantity <= 0:
            continue

        synced_symbols.add(symbol)

        holding = (
            db.query(Holding)
            .filter(Holding.symbol == symbol)
            .first()
        )

        if holding is None:
            holding = Holding(
                symbol=symbol,
                company=symbol,
                quantity=quantity,
                average_price=average_price,
                current_price=current_price,
                sector="",
            )
            db.add(holding)

        else:
            holding.quantity = quantity
            holding.average_price = average_price
            holding.current_price = current_price

    # Remove local holdings that no longer exist in Zerodha.
    local_holdings = db.query(Holding).all()

    for holding in local_holdings:
        if holding.symbol not in synced_symbols:
            db.delete(holding)

    db.commit()

    return db.query(Holding).all()
