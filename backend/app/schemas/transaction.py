from pydantic import BaseModel


class TransactionCreate(BaseModel):
    symbol: str
    transaction_type: str
    quantity: int
    price: float


class TransactionResponse(TransactionCreate):
    id: int

    class Config:
        from_attributes = True