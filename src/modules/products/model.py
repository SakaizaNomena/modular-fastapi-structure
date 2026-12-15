from typing import TYPE_CHECKING

from sqlalchemy import Float, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.database.base import Base

if TYPE_CHECKING:
    from src.modules.images.model import ImageModel
    from src.modules.stock.model import StockModel
    from src.modules.users.model import UserModel


class ProductModel(Base):

    __tablename__ = "products"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    price: Mapped[float] = mapped_column(Float)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    image_id: Mapped[int | None] = mapped_column(
        ForeignKey("images.id", ondelete="SET NULL"),
        nullable=True,
    )

    user: Mapped["UserModel"] = relationship(back_populates="products")
    image: Mapped["ImageModel | None"] = relationship()
    stocks: Mapped[list["StockModel"]] = relationship(back_populates="product")
