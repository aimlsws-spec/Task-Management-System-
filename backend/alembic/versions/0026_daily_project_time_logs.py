"""Allow project-level and daily manual time logging on task_time_logs.

Revision ID: 0026_daily_project_time_logs
Revises: 0025_voice_notes
Create Date: 2026-12-01
"""

from alembic import op
import sqlalchemy as sa


revision = "0026"
down_revision = "0025"
branch_labels = None
depends_on = None


def _alter_task_id_nullability(nullable: bool) -> None:
    bind = op.get_bind()
    fks = [
        fk for fk in sa.inspect(bind).get_foreign_keys("task_time_logs")
        if fk.get("constrained_columns") == ["task_id"]
    ]
    for fk in fks:
        if fk.get("name"):
            op.drop_constraint(fk["name"], "task_time_logs", type_="foreignkey")
    op.alter_column("task_time_logs", "task_id", existing_type=sa.BigInteger(), nullable=nullable)
    for fk in fks:
        if fk.get("name"):
            op.create_foreign_key(
                fk["name"],
                "task_time_logs",
                fk["referred_table"],
                fk["constrained_columns"],
                fk["referred_columns"],
                ondelete=(fk.get("options") or {}).get("ondelete"),
            )


def upgrade() -> None:
    _alter_task_id_nullability(nullable=True)
    op.add_column("task_time_logs", sa.Column("project_id", sa.BigInteger(), nullable=True))
    op.add_column("task_time_logs", sa.Column("work_date", sa.Date(), nullable=True))
    op.create_foreign_key(
        "fk_tl_project",
        "task_time_logs",
        "projects",
        ["project_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_index("ix_tl_project", "task_time_logs", ["project_id"])
    op.create_index("ix_tl_emp_date", "task_time_logs", ["employee_id", "work_date"])

    op.execute("UPDATE task_time_logs SET work_date = DATE(started_at) WHERE work_date IS NULL")
    op.execute(
        "UPDATE task_time_logs tl JOIN tasks t ON t.id = tl.task_id "
        "SET tl.project_id = t.project_id WHERE tl.project_id IS NULL AND t.project_id IS NOT NULL"
    )


def downgrade() -> None:
    op.drop_index("ix_tl_emp_date", table_name="task_time_logs")
    op.drop_constraint("fk_tl_project", "task_time_logs", type_="foreignkey")
    op.drop_index("ix_tl_project", table_name="task_time_logs")
    op.drop_column("task_time_logs", "work_date")
    op.drop_column("task_time_logs", "project_id")
    op.execute("DELETE FROM task_time_logs WHERE task_id IS NULL")
    _alter_task_id_nullability(nullable=False)
