from sqlalchemy import String,Float
from sqlalchemy.orm import Mapped, mapped_column
from src.database.base import Base


class ProductModel(Base):

    __tablename__ = "products"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    price: Mapped[float] = mapped_column(Float)