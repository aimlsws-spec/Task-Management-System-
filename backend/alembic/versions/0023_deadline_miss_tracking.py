"""Add deadline miss tracking fields to task_deadline_history and employees.

Revision ID: 0023_deadline_miss_tracking
Revises: 0022_customer_tenants_founder
Create Date: 2026-12-01
"""

from alembic import op
import sqlalchemy as sa


revision = "0023"
down_revision = "0022"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "task_deadline_history",
        sa.Column("was_overdue", sa.Boolean(), nullable=False, server_default=sa.text("0")),
    )
    op.add_column(
        "task_deadline_history",
        sa.Column("delay_reason_id", sa.BigInteger(), nullable=True),
    )
    op.create_foreign_key(
        "fk_tdh_delay_reason",
        "task_deadline_history",
        "task_delay_reasons",
        ["delay_reason_id"],
        ["id"],
        ondelete="SET NULL",
    )

    op.add_column(
        "employees",
        sa.Column("missed_deadline_count", sa.Integer(), nullable=False, server_default=sa.text("0")),
    )

    # Backfill existing revised deadline links from task_delay_reviews
    op.execute(
        """
        UPDATE task_deadline_history tdh
        JOIN task_delay_reviews rev ON rev.deadline_history_id = tdh.id
        SET tdh.was_overdue = 1,
            tdh.delay_reason_id = rev.delay_reason_id
        """
    )

    # Backfill missed_deadline_count per employee from distinct (task_id, deadline_version) in task_delay_reasons
    op.execute(
        """
        UPDATE employees e
        LEFT JOIN (
            SELECT employee_id, COUNT(DISTINCT CONCAT(task_id, ':', deadline_version)) AS miss_cnt
            FROM task_delay_reasons
            GROUP BY employee_id
        ) m ON m.employee_id = e.id
        SET e.missed_deadline_count = COALESCE(m.miss_cnt, 0)
        """
    )


def downgrade() -> None:
    op.drop_column("employees", "missed_deadline_count")
    op.drop_constraint("fk_tdh_delay_reason", "task_deadline_history", type_="foreignkey")
    op.drop_column("task_deadline_history", "delay_reason_id")
    op.drop_column("task_deadline_history", "was_overdue")
