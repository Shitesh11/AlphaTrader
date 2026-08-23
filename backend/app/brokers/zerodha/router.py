from fastapi import APIRouter, HTTPException

from app.brokers.zerodha.client import ZerodhaClient


router = APIRouter(
    prefix="/api/broker/zerodha",
    tags=["Zerodha"],
)

client = ZerodhaClient()


@router.get("/login")
def login():
    """Return the Zerodha login URL."""
    return {
        "login_url": client.login_url(),
        "status": "login_required",
    }


@router.get("/callback")
def callback(request_token: str):
    """Handle the Zerodha OAuth callback and create an authenticated session."""
    try:
        session = client.generate_session(request_token)

        return {
            "status": "authenticated",
            "user_id": session.get("user_id"),
            "message": "Zerodha authentication successful.",
        }

    except Exception as exc:
        raise HTTPException(
            status_code=400,
            detail=f"Zerodha authentication failed: {exc}",
        )


@router.get("/status")
def status():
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
def holdings():
    """Return Zerodha equity holdings."""
    try:
        return {
            "authenticated": True,
            "holdings": client.holdings(),
        }
    except Exception as exc:
        raise HTTPException(
            status_code=401,
            detail=f"Unable to fetch holdings: {exc}",
        )


@router.get("/positions")
def positions():
    """Return current Zerodha positions."""
    try:
        return {
            "authenticated": True,
            "positions": client.positions(),
        }
    except Exception as exc:
        raise HTTPException(
            status_code=401,
            detail=f"Unable to fetch positions: {exc}",
        )
