from app.models.holding import Holding
from app.utils.calculations import calculate_average_price
from sqlalchemy.orm import Session


def get_holding(db: Session, symbol: str):
    return db.query(Holding).filter(Holding.symbol == symbol).first()


def create_holding(
    db: Session,
    symbol: str,
    company: str,
    quantity: int,
    price: float,
    sector: str = "",
):
    if quantity <= 0:
        raise ValueError("Quantity must be greater than zero.")

    holding = Holding(
        symbol=symbol,
        company=company,
        quantity=quantity,
        average_price=price,
        current_price=price,
        sector=sector,
    )

    db.add(holding)
    db.commit()
    db.refresh(holding)

    return holding


def update_buy(
    db: Session,
    holding: Holding,
    quantity: int,
    price: float,
):
    if quantity <= 0:
        raise ValueError("Quantity must be greater than zero.")

    holding.average_price = calculate_average_price(
        holding.quantity,
        holding.average_price,
        quantity,
        price,
    )

    holding.quantity += quantity
    holding.current_price = price

    db.commit()
    db.refresh(holding)

    return holding


def update_sell(
    db: Session,
    holding: Holding,
    quantity: int,
    price: float,
):
    if quantity <= 0:
        raise ValueError("Quantity must be greater than zero.")

    if quantity > holding.quantity:
        raise ValueError("Cannot sell more shares than currently held.")

    holding.current_price = price
    holding.quantity -= quantity

    if holding.quantity == 0:
        db.delete(holding)
        db.commit()
        return None

    db.commit()
    db.refresh(holding)

    return holding
