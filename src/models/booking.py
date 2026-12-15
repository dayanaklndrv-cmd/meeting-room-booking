from datetime import datetime
from enum import StrEnum

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    false,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from src.db.base import Base


class BookingStatus(StrEnum):
    PENDING = "pending"
    CONFIRMED = "confirmed"
    CANCELLED = "cancelled"


class Booking(Base):
    __tablename__ = "bookings"

    __table_args__ = (
        CheckConstraint(
            "status IN ('pending', 'confirmed', 'cancelled')",
            name="valid_status",
        ),
        CheckConstraint(
            "ends_at > starts_at",
            name="valid_interval",
        ),
        CheckConstraint(
            "ends_at - starts_at >= INTERVAL '15 minutes' "
            "AND ends_at - starts_at <= INTERVAL '8 hours'",
            name="duration_range",
        ),
        Index(
            "ix_bookings_user_id_starts_at",
            "user_id",
            "starts_at",
        ),
        Index(
            "ix_bookings_user_id_created_at",
            "user_id",
            "created_at",
        ),
        Index(
            "ix_bookings_user_id_status",
            "user_id",
            "status",
        ),
        Index(
            "ix_bookings_resource_id_starts_at",
            "resource_id",
            "starts_at",
        ),
        Index(
            "ix_bookings_status_created_at",
            "status",
            "created_at",
        ),
    )

    id: Mapped[int] = mapped_column(
        BigInteger,
        primary_key=True,
        autoincrement=True,
    )

    user_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )

    resource_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("resources.id", ondelete="RESTRICT"),
        nullable=False,
    )

    starts_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    ends_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    status: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        default=BookingStatus.PENDING.value,
        server_default=BookingStatus.PENDING.value,
    )

    comment: Mapped[str | None] = mapped_column(
        String(500),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    calendar_data_stale: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default=false(),
    )
