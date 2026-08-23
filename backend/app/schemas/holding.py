from pydantic import BaseModel


class HoldingCreate(BaseModel):
    symbol: str
    company: str
    quantity: int
    average_price: float
    current_price: float
    sector: str


class HoldingResponse(BaseModel):
    id: int
    symbol: str
    company: str
    quantity: int
    average_price: float
    current_price: float
    sector: str

    class Config:
        from_attributes = True