from sqlalchemy.orm import Session

from app.models.holding import Holding


def build_portfolio(db: Session):
    holdings = db.query(Holding).filter(Holding.quantity > 0).all()

    portfolio = []

    for holding in holdings:
        portfolio.append(
            {
                "symbol": holding.symbol,
                "quantity": holding.quantity,
                "invested": holding.quantity * holding.average_price,
                "average_price": holding.average_price,
                "current_price": holding.current_price,
                "pnl": (
                    (holding.current_price - holding.average_price)
                    * holding.quantity
                ),
                "sector": holding.sector,
            }
        )

    return portfolio
