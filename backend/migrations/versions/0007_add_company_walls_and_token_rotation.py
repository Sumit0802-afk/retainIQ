"""separate companies inside the database, rotate session tokens and extend the audit log

Revision ID: 0007
Revises: 0006
Create Date: 2026-12-25 05:30:00

The API's own login still owns the tables and isn't restricted, so the version that ran before this one keeps working.
Signed-in requests switch to the role retainiq_app. See app/db/tenancy.py.
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = '0007'
down_revision: Union[str, None] = '0006'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

ROLE = 'retainiq_app'
COMPANY = "(SELECT nullif(current_setting('app.organization_id', true), '')::bigint)"
OWN = f'organization_id = {COMPANY}'
# These inner queries are limited to the same company by the rules of the tables they read.
# EXISTS, not IN: PostgreSQL then still finds single rows through their index. With IN, the dashboard took 40 times as long.
OWN_CUSTOMER = 'EXISTS (SELECT 1 FROM customers c WHERE c.id = customer_id)'
OWN_USER = 'EXISTS (SELECT 1 FROM users u WHERE u.id = user_id)'

ALL = 'SELECT, INSERT, UPDATE, DELETE'
# For each table: whose rows a request may touch, and what it may do with them.
RULES = {
    'organizations': (f'id = {COMPANY}', 'SELECT, UPDATE (name, website, industry, company_size, timezone, updated_at)'),
    # Nobody can change a role, a company or an email from a signed-in request.
    'users': (OWN, 'SELECT, UPDATE (full_name, phone, phone_verified_at, password_hash, totp_secret, totp_enabled_at, totp_last_step, recovery_codes, updated_at)'),
    'customers': (OWN, ALL),
    'campaigns': (OWN, ALL),
    'model_runs': (OWN, ALL),
    'dashboard_layouts': (OWN, ALL),
    'dashboard_insights': (OWN, ALL),
    # The audit log can be added to and read, but not rewritten.
    'audit_logs': (OWN, 'SELECT, INSERT'),
    'subscriptions': (OWN_CUSTOMER, ALL),
    'usage_events': (OWN_CUSTOMER, ALL),
    'invoices': (OWN_CUSTOMER, ALL),
    'customer_features': (OWN_CUSTOMER, ALL),
    'churn_predictions': (OWN_CUSTOMER, ALL),
    'ltv_predictions': (OWN_CUSTOMER, ALL),
    'payments': ('EXISTS (SELECT 1 FROM invoices i WHERE i.id = invoice_id)', ALL),
    'campaign_assignments': (f'EXISTS (SELECT 1 FROM campaigns g WHERE g.id = campaign_id) AND {OWN_CUSTOMER}', ALL),
    'campaign_outcomes': ('EXISTS (SELECT 1 FROM campaign_assignments a WHERE a.id = assignment_id)', ALL),
    'user_sessions': (OWN_USER, ALL),
    'auth_codes': (OWN_USER, ALL),
    'password_history': (OWN_USER, 'SELECT, INSERT'),
    'login_events': (OWN_USER, 'SELECT, INSERT'),
    'oauth_accounts': (OWN_USER, 'SELECT'),
}


def upgrade() -> None:
    op.add_column('user_sessions', sa.Column('previous_token_hash', sa.String(length=64), nullable=True))
    op.add_column('user_sessions', sa.Column('rotated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False))
    op.add_column('user_sessions', sa.Column('confirmed_at', sa.DateTime(timezone=True), nullable=True))
    op.create_unique_constraint(op.f('uq_user_sessions_previous_token_hash'), 'user_sessions', ['previous_token_hash'])
    # Encrypted secrets are longer.
    op.alter_column('users', 'totp_secret', existing_type=sa.String(length=64), type_=sa.String(length=255), existing_nullable=True)
    op.add_column('audit_logs', sa.Column('ip_address', sa.String(length=45), nullable=True))
    op.add_column('audit_logs', sa.Column('device', sa.String(length=80), nullable=True))

    # Roles belong to the whole server, so another database may have made it already. It has no password and can't sign in.
    op.execute(f"""
        DO $$ BEGIN
            IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = '{ROLE}') THEN CREATE ROLE {ROLE} NOLOGIN; END IF;
        END $$
    """)
    op.execute(f'GRANT {ROLE} TO CURRENT_USER')
    op.execute(f'GRANT USAGE ON SCHEMA public TO {ROLE}')
    op.execute(f"DO $$ BEGIN EXECUTE format('GRANT TEMPORARY ON DATABASE %I TO {ROLE}', current_database()); END $$")
    op.execute(f'GRANT USAGE ON ALL SEQUENCES IN SCHEMA public TO {ROLE}')
    for table, (rule, rights) in RULES.items():
        op.execute(f'GRANT {rights} ON {table} TO {ROLE}')
        op.execute(f'ALTER TABLE {table} ENABLE ROW LEVEL SECURITY')
        op.execute(f'CREATE POLICY own_company ON {table} TO {ROLE} USING ({rule}) WITH CHECK ({rule})')


def downgrade() -> None:
    for table in RULES:
        op.execute(f'DROP POLICY own_company ON {table}')
        op.execute(f'ALTER TABLE {table} DISABLE ROW LEVEL SECURITY')
        op.execute(f'REVOKE ALL ON {table} FROM {ROLE}')
    op.execute(f'REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM {ROLE}')
    op.execute(f'REVOKE ALL ON SCHEMA public FROM {ROLE}')
    op.execute(f"DO $$ BEGIN EXECUTE format('REVOKE ALL ON DATABASE %I FROM {ROLE}', current_database()); END $$")
    op.drop_column('audit_logs', 'device')
    op.drop_column('audit_logs', 'ip_address')
    # Fails when a secret is already encrypted, instead of cutting it off.
    op.alter_column('users', 'totp_secret', existing_type=sa.String(length=255), type_=sa.String(length=64), existing_nullable=True)
    op.drop_constraint(op.f('uq_user_sessions_previous_token_hash'), 'user_sessions', type_='unique')
    op.drop_column('user_sessions', 'confirmed_at')
    op.drop_column('user_sessions', 'rotated_at')
    op.drop_column('user_sessions', 'previous_token_hash')
