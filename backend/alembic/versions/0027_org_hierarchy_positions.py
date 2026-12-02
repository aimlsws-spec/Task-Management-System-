"""Add org_positions blueprint table and hierarchy wiring fields on role_invites.

Revision ID: 0027
Revises: 0026
Create Date: 2026-12-01
"""

from alembic import op
import sqlalchemy as sa


revision = "0027"
down_revision = "0026"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "org_positions",
        sa.Column("id", sa.BigInteger(), primary_key=True),
        sa.Column("company_id", sa.BigInteger(), sa.ForeignKey("companies.id", ondelete="CASCADE"), nullable=False),
        sa.Column("title", sa.String(120), nullable=False),
        sa.Column("role_code", sa.String(30), nullable=False, server_default="employee"),
        sa.Column("department_id", sa.BigInteger(), sa.ForeignKey("departments.id", ondelete="SET NULL"), nullable=True),
        sa.Column(
            "parent_position_id",
            sa.BigInteger(),
            sa.ForeignKey("org_positions.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "reports_to_employee_id",
            sa.BigInteger(),
            sa.ForeignKey("employees.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "assigned_employee_id",
            sa.BigInteger(),
            sa.ForeignKey("employees.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_by", sa.BigInteger(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_org_pos_company", "org_positions", ["company_id"])

    op.add_column("role_invites", sa.Column("position_id", sa.BigInteger(), nullable=True))
    op.add_column("role_invites", sa.Column("reports_to_employee_id", sa.BigInteger(), nullable=True))
    op.create_foreign_key(
        "fk_inv_position",
        "role_invites",
        "org_positions",
        ["position_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_foreign_key(
        "fk_inv_reports_to",
        "role_invites",
        "employees",
        ["reports_to_employee_id"],
        ["id"],
        ondelete="SET NULL",
    )


def downgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)
    if "role_invites" in insp.get_table_names():
        fks = {fk["name"] for fk in insp.get_foreign_keys("role_invites") if fk.get("name")}
        cols = {c["name"] for c in insp.get_columns("role_invites")}
        if "fk_inv_reports_to" in fks:
            op.drop_constraint("fk_inv_reports_to", "role_invites", type_="foreignkey")
        if "fk_inv_position" in fks:
            op.drop_constraint("fk_inv_position", "role_invites", type_="foreignkey")
        if "reports_to_employee_id" in cols:
            op.drop_column("role_invites", "reports_to_employee_id")
        if "position_id" in cols:
            op.drop_column("role_invites", "position_id")
    if "org_positions" in insp.get_table_names():
        op.drop_table("org_positions")
