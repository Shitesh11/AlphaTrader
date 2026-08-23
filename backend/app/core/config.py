from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    APP_NAME: str = "AlphaTrader Copilot"

    DATABASE_URL: str = "sqlite:///alphatrader.db"

    FRAMEWORK_VERSION: str = "v12"

    DEBUG: bool = True

    KITE_API_KEY: str = ""
    KITE_API_SECRET: str = ""
    KITE_ACCESS_TOKEN: str = ""
    class Config:
        env_file = ".env"


settings = Settings()
