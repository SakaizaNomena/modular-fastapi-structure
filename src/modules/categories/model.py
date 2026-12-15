from datetime import datetime, timezone
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.database.base import Base

if TYPE_CHECKING:
    from src.modules.stock.model import StockModel
    from src.modules.users.model import UserModel


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class CategoryModel(Base):

    __tablename__ = "categories"
    __table_args__ = (
        UniqueConstraint("user_id", "nom", name="uq_categories_user_id_nom"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    nom: Mapped[str] = mapped_column(String(100))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=_utcnow,
        server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=_utcnow,
        server_default=func.now(),
        onupdate=_utcnow,
    )

    user: Mapped["UserModel"] = relationship(back_populates="categories")
    stocks: Mapped[list["StockModel"]] = relationship(back_populates="category")
