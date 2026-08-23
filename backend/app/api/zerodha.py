from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import RedirectResponse

from app.brokers.zerodha.client import ZerodhaClient


router = APIRouter(
    prefix="/zerodha",
    tags=["Zerodha"],
)

client = ZerodhaClient()


@router.get("/login")
def zerodha_login():
    """Start the Zerodha Kite authentication flow."""
    return RedirectResponse(url=client.login_url())


@router.get("/callback")
def zerodha_callback(
    request_token: str = Query(...),
    status: str = Query(default=""),
):
    """Receive Zerodha's redirect and create an authenticated Kite session."""

    if status != "success":
        raise HTTPException(
            status_code=400,
            detail=f"Zerodha authentication failed: {status}",
        )

    try:
        session = client.generate_session(request_token)

        return {
            "status": "authenticated",
            "message": "Zerodha Kite authentication successful.",
            "user_id": session.get("user_id"),
            "user_name": session.get("user_name"),
        }

    except Exception as exc:
        raise HTTPException(
            status_code=401,
            detail=f"Zerodha authentication failed: {str(exc)}",
        )


@router.get("/status")
def zerodha_status():
    """Return whether the current Kite Bridge session is authenticated."""

    try:
        profile = client.profile()

        return {
            "authenticated": True,
            "user_id": profile.get("user_id"),
            "user_name": profile.get("user_name"),
        }

    except Exception:
        return {
            "authenticated": False,
        }


@router.get("/holdings")
def zerodha_holdings():
    """Return Zerodha equity holdings."""

    try:
        return {
            "authenticated": True,
            "holdings": client.holdings(),
        }

    except Exception as exc:
        raise HTTPException(
            status_code=401,
            detail=f"Unable to fetch holdings: {str(exc)}",
        )


@router.get("/positions")
def zerodha_positions():
    """Return current Zerodha positions."""

    try:
        return {
            "authenticated": True,
            "positions": client.positions(),
        }

    except Exception as exc:
        raise HTTPException(
            status_code=401,
            detail=f"Unable to fetch positions: {str(exc)}",
        )


@router.get("/orders")
def zerodha_orders():
    """Return today's Zerodha orders."""

    try:
        return {
            "authenticated": True,
            "orders": client.orders(),
        }

    except Exception as exc:
        raise HTTPException(
            status_code=401,
            detail=f"Unable to fetch orders: {str(exc)}",
        )


@router.get("/trades")
def zerodha_trades():
    """Return today's executed Zerodha trades."""

    try:
        return {
            "authenticated": True,
            "trades": client.trades(),
        }

    except Exception as exc:
        raise HTTPException(
            status_code=401,
            detail=f"Unable to fetch trades: {str(exc)}",
        )

@router.get("/ltp")
def zerodha_ltp(instruments: str):
    """Return live last-traded prices from Zerodha."""
    try:
        instrument_list = [
            item.strip()
            for item in instruments.split(",")
            if item.strip()
        ]

        if not instrument_list:
            raise HTTPException(
                status_code=400,
                detail="At least one instrument is required.",
            )

        return {
            "authenticated": True,
            "ltp": client.ltp(instrument_list),
        }

    except Exception as exc:
        raise HTTPException(
            status_code=401,
            detail=f"Unable to fetch live prices: {str(exc)}",
        )
