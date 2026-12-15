from datetime import datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    Index,
    Integer,
    String,
    func,
    true,
)
from sqlalchemy.orm import Mapped, mapped_column

from src.db.base import Base


class Resource(Base):
    __tablename__ = "resources"

    __table_args__ = (
        CheckConstraint(
            "capacity BETWEEN 1 AND 500",
            name="capacity_range",
        ),
        CheckConstraint(
            "char_length(name) BETWEEN 1 AND 120",
            name="name_length",
        ),
        Index(
            "ix_resources_is_active_id",
            "is_active",
            "id",
        ),
    )

    id: Mapped[int] = mapped_column(
        BigInteger,
        primary_key=True,
        autoincrement=True,
    )

    name: Mapped[str] = mapped_column(
        String(120),
        nullable=False,
    )

    capacity: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default=true(),
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
