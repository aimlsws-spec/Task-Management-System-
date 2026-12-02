"""Remove Product Owner role, platform permissions, productowner user, and customer_tenants table.

Revision ID: 0029
Revises: 0028
Create Date: 2026-12-02
"""

from alembic import op
import sqlalchemy as sa


revision = "0029"
down_revision = "0028"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)
    tables = set(insp.get_table_names())

    if "customer_tenants" in tables:
        op.drop_table("customer_tenants")

    if "user_roles" in tables and "roles" in tables:
        op.execute(
            sa.text(
                "DELETE ur FROM user_roles ur "
                "JOIN roles r ON r.id = ur.role_id "
                "WHERE r.code = 'product_owner'"
            )
        )
    if "role_permissions" in tables and "roles" in tables:
        op.execute(
            sa.text(
                "DELETE rp FROM role_permissions rp "
                "JOIN roles r ON r.id = rp.role_id "
                "WHERE r.code = 'product_owner'"
            )
        )
    if "role_permissions" in tables and "permissions" in tables:
        op.execute(
            sa.text(
                "DELETE rp FROM role_permissions rp "
                "JOIN permissions p ON p.id = rp.permission_id "
                "WHERE p.code IN ('platform.manage', 'customer.manage', 'finance.manage')"
            )
        )
    if "permissions" in tables:
        op.execute(
            sa.text(
                "DELETE FROM permissions WHERE code IN ('platform.manage', 'customer.manage', 'finance.manage')"
            )
        )
    if "roles" in tables:
        op.execute(sa.text("DELETE FROM roles WHERE code = 'product_owner'"))

    if "users" in tables:
        po_id = "(SELECT id FROM (SELECT id FROM users WHERE LOWER(email) = 'productowner@tms.com') AS tmp)"
        if "login_otps" in tables:
            op.execute(sa.text(f"DELETE FROM login_otps WHERE user_id IN {po_id}"))
        if "password_reset_tokens" in tables:
            op.execute(sa.text(f"DELETE FROM password_reset_tokens WHERE user_id IN {po_id}"))
        if "refresh_tokens" in tables:
            op.execute(sa.text(f"DELETE FROM refresh_tokens WHERE user_id IN {po_id}"))
        if "activity_logs" in tables:
            op.execute(sa.text(f"UPDATE activity_logs SET actor_user_id = NULL WHERE actor_user_id IN {po_id}"))
        op.execute(sa.text("DELETE FROM users WHERE LOWER(email) = 'productowner@tms.com'"))


def downgrade() -> None:
    pass
