import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()
ACCESS_TOKEN_FILE = Path(".kite_access_token")

class ZerodhaConfig:
    """Configuration for the Zerodha Kite Connect integration."""

    api_key: str = os.getenv("KITE_API_KEY", "")
    api_secret: str = os.getenv("KITE_API_SECRET", "")
    access_token: str = os.getenv(
        "KITE_ACCESS_TOKEN",
        ACCESS_TOKEN_FILE.read_text().strip()
        if ACCESS_TOKEN_FILE.exists()
        else "",
    )
    @classmethod
    def validate_credentials(cls) -> None:
        if not cls.api_key:
            raise ValueError("KITE_API_KEY is not configured.")

        if not cls.api_secret:
            raise ValueError("KITE_API_SECRET is not configured.")
