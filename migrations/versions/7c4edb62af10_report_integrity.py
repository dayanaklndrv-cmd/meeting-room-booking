"""enforce utilization report invariants

Revision ID: 7c4edb62af10
Revises: 490473fa4d46
"""

from collections.abc import Sequence

from alembic import op

revision: str = "7c4edb62af10"
down_revision: str | Sequence[str] | None = "490473fa4d46"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_check_constraint(
        op.f("ck_utilization_reports_period_range"),
        "utilization_reports",
        "ends_at > starts_at AND ends_at - starts_at <= INTERVAL '366 days'",
    )
    op.create_check_constraint(
        op.f("ck_utilization_reports_nonnegative_count"),
        "utilization_reports",
        "booking_count >= 0",
    )
    op.create_check_constraint(
        op.f("ck_utilization_reports_hours_range"),
        "utilization_reports",
        "occupied_hours >= 0 AND occupied_hours <= 8784",
    )


def downgrade() -> None:
    for name in ("hours_range", "nonnegative_count", "period_range"):
        op.drop_constraint(
            op.f(f"ck_utilization_reports_{name}"), "utilization_reports", type_="check"
        )
