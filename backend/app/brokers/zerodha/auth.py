from app.brokers.zerodha.client import ZerodhaClient


def get_login_url() -> str:
    """Return the URL used to start Zerodha authentication."""
    client = ZerodhaClient()
    return client.login_url()


def authenticate(request_token: str) -> dict:
    """Exchange a Zerodha request token for an authenticated session."""
    client = ZerodhaClient()
    return client.generate_session(request_token)
