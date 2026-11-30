from sqlalchemy import String, Integer
from sqlalchemy.orm import Mapped, mapped_column

from src.database.base import Base

class StockModel(Base):

    __tablename__ = "stocks"

    id: Mapped[int]= mapped_column(primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String)
    count: Mapped[int] = mapped_column(Integer)
    categorie: Mapped[str] = mapped_column(String)