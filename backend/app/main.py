from fastapi import FastAPI
from app.db.database import engine, SessionLocal
from app.db.base import Base
from app.api.portfolio import router as portfolio_router
from app.framework.engine.framework_loader import FrameworkLoader
from app.framework.engine.portfolio_engine import PortfolioEngine
from app.portfolio.engine import build_portfolio
from app.api.transaction import router as transaction_router
from app.api.zerodha import router as zerodha_router

app = FastAPI(
    title="AlphaTrader Copilot",
    version="0.1.0",
    description="AI-powered trading copilot"
)

app.include_router(portfolio_router)
app.include_router(transaction_router)
app.include_router(zerodha_router)

Base.metadata.create_all(bind=engine)
framework = FrameworkLoader().load()
portfolio_engine = PortfolioEngine(framework)
@app.get("/framework")
def get_framework():

    return framework


@app.get("/analyse")
def analyse():

    db = SessionLocal()
    try:
        portfolio = build_portfolio(db)
        return portfolio_engine.analyse(portfolio)
    finally:
        db.close()
@app.get("/")
async def root():
    return {
        "application": "AlphaTrader Copilot",
        "version": "0.1.0",
        "status": "running"
    }

@app.get("/health")
async def health():
    return {
        "status": "healthy"
    }
