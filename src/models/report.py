from datetime import datetime

from sqlalchemy import BigInteger, CheckConstraint, DateTime, Float, ForeignKey, func
from sqlalchemy.orm import Mapped, mapped_column

from src.db.base import Base


class UtilizationReport(Base):
    __tablename__ = "utilization_reports"
    __table_args__ = (
        CheckConstraint(
            "ends_at > starts_at AND ends_at - starts_at <= INTERVAL '366 days'",
            name="period_range",
        ),
        CheckConstraint("booking_count >= 0", name="nonnegative_count"),
        CheckConstraint(
            "occupied_hours >= 0 AND occupied_hours <= 8784",
            name="hours_range",
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    resource_id: Mapped[int] = mapped_column(
        ForeignKey("resources.id", ondelete="RESTRICT"),
        index=True,
    )
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    ends_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    occupied_hours: Mapped[float] = mapped_column(Float)
    booking_count: Mapped[int]
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
    )
