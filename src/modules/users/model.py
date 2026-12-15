from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.database.base import Base

if TYPE_CHECKING:
    from src.modules.categories.model import CategoryModel
    from src.modules.images.model import ImageModel
    from src.modules.products.model import ProductModel
    from src.modules.roles.model import RoleModel
    from src.modules.stock.model import StockModel


class UserModel(Base):

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(100))
    email: Mapped[str] = mapped_column(String(255), unique=True)
    hashed_password: Mapped[str | None] = mapped_column(String(255))
    role_id: Mapped[int] = mapped_column(ForeignKey("roles.id"))
    image_id: Mapped[int | None] = mapped_column(
        ForeignKey("images.id", ondelete="SET NULL"),
        nullable=True,
    )

    role: Mapped["RoleModel"] = relationship(back_populates="users")
    image: Mapped["ImageModel | None"] = relationship(
        foreign_keys="UserModel.image_id"
    )
    products: Mapped[list["ProductModel"]] = relationship(back_populates="user")
    categories: Mapped[list["CategoryModel"]] = relationship(back_populates="user")
    stocks: Mapped[list["StockModel"]] = relationship(back_populates="user")
