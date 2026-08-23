from app.services.holding_service import create_holding, get_holding
from sqlalchemy.orm import Session


class HoldingEngine:

    def __init__(self, db: Session):

        self.db = db

    def buy(
        self,
        symbol,
        company,
        quantity,
        price,
        sector="",
    ):

        holding = get_holding(
            self.db,
            symbol,
        )

        if holding is None:

            return create_holding(
                self.db,
                symbol,
                company,
                quantity,
                price,
                sector,
            )

        return holding
