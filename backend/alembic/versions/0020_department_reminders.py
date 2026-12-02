"""Add department_reminders table and employee date_of_birth

Revision ID: 0020
Revises: 0019
Create Date: 2026-11-30 10:45:00
"""
from alembic import op
import sqlalchemy as sa

revision = '0020'
down_revision = '0019'
branch_labels = None
depends_on = None


def upgrade() -> None:
    conn = op.get_bind()
    insp = sa.inspect(conn)

    # 1. Add date_of_birth to employees
    emp_cols = [c['name'] for c in insp.get_columns('employees')]
    if 'date_of_birth' not in emp_cols:
        conn.execute(sa.text("""
            ALTER TABLE employees
            ADD COLUMN date_of_birth DATE NULL AFTER joined_on;
        """))

    # 2. Create department_reminders table
    tables = insp.get_table_names()
    if 'department_reminders' not in tables:
        conn.execute(sa.text("""
            CREATE TABLE department_reminders (
                id BIGINT NOT NULL AUTO_INCREMENT,
                company_id BIGINT NOT NULL DEFAULT 1,
                department_id BIGINT NOT NULL,
                category VARCHAR(50) NOT NULL,
                custom_category VARCHAR(100) NULL,
                title VARCHAR(200) NOT NULL,
                description TEXT NULL,
                amount DECIMAL(12, 2) NULL,
                target_date DATE NOT NULL,
                target_time VARCHAR(10) NOT NULL DEFAULT '09:00',
                recurrence VARCHAR(20) NOT NULL DEFAULT 'none',
                advance_notice_days VARCHAR(100) NOT NULL DEFAULT '[0]',
                target_employee_id BIGINT NULL,
                last_fired_date DATE NULL,
                next_due_date DATE NOT NULL,
                is_active BOOLEAN NOT NULL DEFAULT TRUE,
                created_by_user_id BIGINT NOT NULL,
                created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                PRIMARY KEY (id),
                INDEX ix_dept_rem_dept (department_id),
                INDEX ix_dept_rem_company (company_id),
                INDEX ix_dept_rem_due (next_due_date, is_active),
                CONSTRAINT fk_dept_rem_company FOREIGN KEY (company_id) REFERENCES companies(id) ON DELETE CASCADE,
                CONSTRAINT fk_dept_rem_dept FOREIGN KEY (department_id) REFERENCES departments(id) ON DELETE CASCADE,
                CONSTRAINT fk_dept_rem_emp FOREIGN KEY (target_employee_id) REFERENCES employees(id) ON DELETE SET NULL,
                CONSTRAINT fk_dept_rem_creator FOREIGN KEY (created_by_user_id) REFERENCES users(id) ON DELETE CASCADE
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
        """))


def downgrade() -> None:
    conn = op.get_bind()
    insp = sa.inspect(conn)

    tables = insp.get_table_names()
    if 'department_reminders' in tables:
        conn.execute(sa.text("DROP TABLE department_reminders;"))

    emp_cols = [c['name'] for c in insp.get_columns('employees')]
    if 'date_of_birth' in emp_cols:
        conn.execute(sa.text("ALTER TABLE employees DROP COLUMN date_of_birth;"))
