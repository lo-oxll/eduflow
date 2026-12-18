"""commercial foundation tables

Revision ID: 20261114_0001
Revises:
Create Date: 2026-11-14

"""
from alembic import op
import sqlalchemy as sa

revision = '20261114_0001'
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
    CREATE TABLE IF NOT EXISTS plans (
      id SERIAL PRIMARY KEY,
      code VARCHAR(50) UNIQUE NOT NULL,
      name VARCHAR(255) NOT NULL,
      max_students INT DEFAULT 100,
      max_teachers INT DEFAULT 20,
      price_note VARCHAR(255),
      is_active INT DEFAULT 1,
      created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)
    op.execute("""
    CREATE TABLE IF NOT EXISTS school_subscriptions (
      id SERIAL PRIMARY KEY,
      school_id INT NOT NULL REFERENCES schools(id) ON DELETE CASCADE,
      plan_id INT NOT NULL REFERENCES plans(id),
      status VARCHAR(32) NOT NULL DEFAULT 'trial',
      starts_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
      ends_at TIMESTAMP NULL,
      notes TEXT,
      updated_by INT,
      created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
      updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)
    op.execute("""
    CREATE TABLE IF NOT EXISTS school_applications (
      id SERIAL PRIMARY KEY,
      school_name VARCHAR(255) NOT NULL,
      contact_name VARCHAR(255) NOT NULL,
      contact_email VARCHAR(255) NOT NULL,
      contact_phone VARCHAR(50),
      study_type VARCHAR(100),
      level VARCHAR(100),
      gender_type VARCHAR(50),
      status VARCHAR(32) DEFAULT 'pending',
      review_notes TEXT,
      reviewed_at TIMESTAMP NULL,
      school_id INT NULL,
      created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)
    op.execute("""
    CREATE TABLE IF NOT EXISTS parents (
      id SERIAL PRIMARY KEY,
      full_name VARCHAR(255) NOT NULL,
      email VARCHAR(255) UNIQUE NOT NULL,
      password_hash VARCHAR(255) NOT NULL,
      phone VARCHAR(50),
      created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)
    op.execute("""
    CREATE TABLE IF NOT EXISTS parent_students (
      id SERIAL PRIMARY KEY,
      parent_id INT NOT NULL REFERENCES parents(id) ON DELETE CASCADE,
      student_id INT NOT NULL REFERENCES students(id) ON DELETE CASCADE,
      UNIQUE(parent_id, student_id)
    )
    """)
    op.execute("""
    CREATE TABLE IF NOT EXISTS student_fees (
      id SERIAL PRIMARY KEY,
      school_id INT NOT NULL REFERENCES schools(id) ON DELETE CASCADE,
      student_id INT NOT NULL REFERENCES students(id) ON DELETE CASCADE,
      title VARCHAR(255) NOT NULL,
      amount DECIMAL(12,2) NOT NULL DEFAULT 0,
      status VARCHAR(32) DEFAULT 'unpaid',
      due_date DATE NULL,
      paid_at TIMESTAMP NULL,
      notes TEXT,
      created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)
    op.execute("""
    INSERT INTO plans (code, name, max_students, max_teachers, price_note, is_active)
    SELECT 'starter', 'Starter', 100, 20, 'Manual billing', 1
    WHERE NOT EXISTS (SELECT 1 FROM plans WHERE code = 'starter')
    """)
    op.execute("""
    INSERT INTO plans (code, name, max_students, max_teachers, price_note, is_active)
    SELECT 'growth', 'Growth', 500, 80, 'Manual billing', 1
    WHERE NOT EXISTS (SELECT 1 FROM plans WHERE code = 'growth')
    """)
    op.execute("""
    INSERT INTO plans (code, name, max_students, max_teachers, price_note, is_active)
    SELECT 'enterprise', 'Enterprise', 5000, 500, 'Custom contract', 1
    WHERE NOT EXISTS (SELECT 1 FROM plans WHERE code = 'enterprise')
    """)
    # Auth columns used by portal hardening / 2FA
    op.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS must_change_password BOOLEAN DEFAULT TRUE")
    op.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS two_factor_enabled BOOLEAN DEFAULT FALSE")
    op.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS two_factor_secret VARCHAR(255)")
    op.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS two_factor_enforced BOOLEAN DEFAULT FALSE")


def downgrade() -> None:
    op.execute('DROP TABLE IF EXISTS student_fees')
    op.execute('DROP TABLE IF EXISTS parent_students')
    op.execute('DROP TABLE IF EXISTS parents')
    op.execute('DROP TABLE IF EXISTS school_applications')
    op.execute('DROP TABLE IF EXISTS school_subscriptions')
    op.execute('DROP TABLE IF EXISTS plans')
