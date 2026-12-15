from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.database.base import Base

if TYPE_CHECKING:
    from src.modules.categories.model import CategoryModel
    from src.modules.products.model import ProductModel
    from src.modules.users.model import UserModel


class StockModel(Base):

    __tablename__ = "stocks"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    remark: Mapped[str | None] = mapped_column(String)
    count: Mapped[int] = mapped_column(Integer)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    category_id: Mapped[int] = mapped_column(ForeignKey("categories.id"))
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"))

    user: Mapped["UserModel"] = relationship(back_populates="stocks")
    category: Mapped["CategoryModel"] = relationship(back_populates="stocks")
    product: Mapped["ProductModel"] = relationship(back_populates="stocks")
