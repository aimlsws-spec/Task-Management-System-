"""Add customer_tenants table and founder_id to companies

Revision ID: 0022
Revises: 0021
Create Date: 2026-11-30 18:00:00
"""
from alembic import op
import sqlalchemy as sa

revision = '0022'
down_revision = '0021'
branch_labels = None
depends_on = None


def upgrade() -> None:
    conn = op.get_bind()
    insp = sa.inspect(conn)

    # 1. Add founder_id to companies if not present
    cols = [c['name'] for c in insp.get_columns('companies')]
    if 'founder_id' not in cols:
        conn.execute(sa.text("""
            ALTER TABLE companies
            ADD COLUMN founder_id BIGINT NULL AFTER logo_url,
            ADD CONSTRAINT fk_company_founder FOREIGN KEY (founder_id) REFERENCES users(id) ON DELETE SET NULL;
        """))

    # 2. Create customer_tenants table if not exists
    tables = insp.get_table_names()
    if 'customer_tenants' not in tables:
        conn.execute(sa.text("""
            CREATE TABLE customer_tenants (
                id BIGINT AUTO_INCREMENT PRIMARY KEY,
                founder_user_id BIGINT NOT NULL UNIQUE,
                organization_name VARCHAR(150) NOT NULL,
                contact_phone VARCHAR(30) NULL,
                subscription_tier VARCHAR(50) NOT NULL DEFAULT 'starter',
                billing_cycle VARCHAR(20) NOT NULL DEFAULT 'monthly',
                billing_status VARCHAR(30) NOT NULL DEFAULT 'active',
                subscription_amount DECIMAL(10, 2) NOT NULL DEFAULT 0.00,
                currency VARCHAR(10) NOT NULL DEFAULT 'INR',
                valid_until DATETIME NULL,
                max_companies INT NOT NULL DEFAULT 5,
                max_employees INT NOT NULL DEFAULT 50,
                finance_notes TEXT NULL,
                is_suspended TINYINT(1) NOT NULL DEFAULT 0,
                created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                CONSTRAINT fk_ct_founder FOREIGN KEY (founder_user_id) REFERENCES users(id) ON DELETE CASCADE
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
        """))

    # 3. Backfill founder_id on existing companies and seed initial customer_tenants row
    conn.execute(sa.text("""
        UPDATE companies c
        JOIN users u ON u.id = (
            SELECT ur.user_id FROM user_roles ur
            JOIN roles r ON r.id = ur.role_id
            WHERE r.code IN ('owner', 'admin')
            ORDER BY r.rank DESC, ur.user_id ASC LIMIT 1
        )
        SET c.founder_id = u.id
        WHERE c.founder_id IS NULL;
    """))

    conn.execute(sa.text("""
        INSERT IGNORE INTO customer_tenants (founder_user_id, organization_name, subscription_tier, billing_cycle, billing_status, subscription_amount, currency, max_companies, max_employees)
        SELECT u.id, COALESCE(e.full_name, 'Enterprise Customer'), 'enterprise', 'yearly', 'active', 49999.00, 'INR', 10, 100
        FROM users u
        JOIN user_roles ur ON ur.user_id = u.id
        JOIN roles r ON r.id = ur.role_id
        LEFT JOIN employees e ON e.user_id = u.id
        WHERE r.code = 'owner'
        LIMIT 1;
    """))


def downgrade() -> None:
    conn = op.get_bind()
    insp = sa.inspect(conn)
    tables = insp.get_table_names()
    if 'customer_tenants' in tables:
        conn.execute(sa.text("DROP TABLE customer_tenants;"))
    cols = [c['name'] for c in insp.get_columns('companies')]
    if 'founder_id' in cols:
        conn.execute(sa.text("ALTER TABLE companies DROP FOREIGN KEY fk_company_founder, DROP COLUMN founder_id;"))
