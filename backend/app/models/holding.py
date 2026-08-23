from app.db.base import Base
from sqlalchemy import Float, Integer, String
from sqlalchemy.orm import Mapped, mapped_column


class Holding(Base):
    __tablename__ = "holdings"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        index=True,
    )

    symbol: Mapped[str] = mapped_column(
        String,
        nullable=False,
    )

    company: Mapped[str] = mapped_column(
        String,
        nullable=False,
    )

    quantity: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    average_price: Mapped[float] = mapped_column(
        Float,
        nullable=False,
    )

    current_price: Mapped[float] = mapped_column(
        Float,
        nullable=False,
    )

    sector: Mapped[str] = mapped_column(
        String,
        nullable=False,
        default="",
    )
