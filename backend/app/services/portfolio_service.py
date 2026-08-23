from sqlalchemy.orm import Session

from app.models.holding import Holding


def get_holdings(db: Session):
    return db.query(Holding).all()


def create_holding(db: Session, holding):
    db_holding = Holding(**holding.model_dump())
    db.add(db_holding)
    db.commit()
    db.refresh(db_holding)
    return db_holding