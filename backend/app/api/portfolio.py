from app.db.database import SessionLocal
from app.portfolio.engine import build_portfolio
from app.providers.provider_manager import ProviderManager
from app.services.zerodha_sync import sync_zerodha_holdings
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

provider = ProviderManager()
router = APIRouter(prefix="/portfolio", tags=["Portfolio"])


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@router.get("")
def portfolio(db: Session = Depends(get_db)):
    return build_portfolio(db)


@router.get("/quote/{symbol}")
def get_quote(symbol: str):
    return provider.get_quote(symbol)


@router.get("/sync")
def sync_portfolio(db: Session = Depends(get_db)):
    return sync_zerodha_holdings(db)
