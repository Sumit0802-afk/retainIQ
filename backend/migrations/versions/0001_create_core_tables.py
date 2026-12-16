"""create core tables

Revision ID: 0001
Revises: 
Create Date: 2026-12-17 00:51:41.984024
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = '0001'
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table('organizations',
    sa.Column('name', sa.String(length=120), nullable=False),
    sa.Column('slug', sa.String(length=80), nullable=False),
    sa.Column('website', sa.String(length=255), nullable=True),
    sa.Column('industry', sa.String(length=80), nullable=True),
    sa.Column('company_size', sa.String(length=40), nullable=True),
    sa.Column('timezone', sa.String(length=64), server_default='Asia/Kolkata', nullable=False),
    sa.Column('id', sa.BigInteger(), sa.Identity(always=False), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_organizations')),
    sa.UniqueConstraint('slug', name=op.f('uq_organizations_slug'))
    )
    op.create_table('customers',
    sa.Column('organization_id', sa.BigInteger(), nullable=False),
    sa.Column('code', sa.String(length=20), nullable=False),
    sa.Column('name', sa.String(length=120), nullable=False),
    sa.Column('company', sa.String(length=120), nullable=True),
    sa.Column('email', sa.String(length=255), nullable=False),
    sa.Column('city', sa.String(length=80), nullable=True),
    sa.Column('status', sa.Enum('active', 'past_due', 'cancelled', name='status', native_enum=False, create_constraint=True, length=40), server_default='active', nullable=False),
    sa.Column('signup_date', sa.Date(), nullable=False),
    sa.Column('cancelled_date', sa.Date(), nullable=True),
    sa.Column('is_synthetic', sa.Boolean(), server_default=sa.text('false'), nullable=False),
    sa.Column('id', sa.BigInteger(), sa.Identity(always=False), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("(status = 'cancelled') = (cancelled_date IS NOT NULL)", name=op.f('ck_customers_cancelled_has_date')),
    sa.CheckConstraint('cancelled_date >= signup_date', name=op.f('ck_customers_cancelled_after_signup')),
    sa.ForeignKeyConstraint(['organization_id'], ['organizations.id'], name=op.f('fk_customers_organization_id_organizations'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_customers')),
    sa.UniqueConstraint('organization_id', 'code', name=op.f('uq_customers_organization_id_code'))
    )
    op.create_index('ix_customers_organization_id_cancelled_date', 'customers', ['organization_id', 'cancelled_date'], unique=False)
    op.create_index('ix_customers_organization_id_signup_date', 'customers', ['organization_id', 'signup_date'], unique=False)
    op.create_index('ix_customers_organization_id_status', 'customers', ['organization_id', 'status'], unique=False)
    op.create_table('model_runs',
    sa.Column('organization_id', sa.BigInteger(), nullable=False),
    sa.Column('model_type', sa.Enum('churn', 'ltv', name='model_type', native_enum=False, create_constraint=True, length=40), nullable=False),
    sa.Column('version', sa.String(length=40), nullable=False),
    sa.Column('algorithm', sa.String(length=80), nullable=False),
    sa.Column('baseline_algorithm', sa.String(length=80), nullable=True),
    sa.Column('status', sa.Enum('running', 'completed', 'deployed', 'archived', 'failed', name='status', native_enum=False, create_constraint=True, length=40), server_default='running', nullable=False),
    sa.Column('metrics', postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'{}'::jsonb"), nullable=False),
    sa.Column('baseline_metrics', postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'{}'::jsonb"), nullable=False),
    sa.Column('parameters', postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'{}'::jsonb"), nullable=False),
    sa.Column('data_split', postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'{}'::jsonb"), nullable=False),
    sa.Column('training_rows', sa.Integer(), nullable=True),
    sa.Column('trained_on_synthetic', sa.Boolean(), nullable=False),
    sa.Column('artifact_path', sa.String(length=255), nullable=True),
    sa.Column('error', sa.String(), nullable=True),
    sa.Column('started_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('finished_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('id', sa.BigInteger(), sa.Identity(always=False), nullable=False),
    sa.CheckConstraint('finished_at >= started_at', name=op.f('ck_model_runs_finishes_after_start')),
    sa.ForeignKeyConstraint(['organization_id'], ['organizations.id'], name=op.f('fk_model_runs_organization_id_organizations'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_model_runs')),
    sa.UniqueConstraint('organization_id', 'model_type', 'version', name=op.f('uq_model_runs_organization_id_model_type_version'))
    )
    op.create_index('uq_model_runs_one_deployed', 'model_runs', ['organization_id', 'model_type'], unique=True, postgresql_where=sa.text("status = 'deployed'"))
    op.create_table('users',
    sa.Column('organization_id', sa.BigInteger(), nullable=False),
    sa.Column('email', sa.String(length=255), nullable=False),
    sa.Column('full_name', sa.String(length=120), nullable=False),
    sa.Column('role', sa.Enum('admin', 'member', 'viewer', name='role', native_enum=False, create_constraint=True, length=40), server_default='member', nullable=False),
    sa.Column('phone', sa.String(length=20), nullable=True),
    sa.Column('password_hash', sa.String(length=255), nullable=True),
    sa.Column('is_active', sa.Boolean(), server_default=sa.text('true'), nullable=False),
    sa.Column('id', sa.BigInteger(), sa.Identity(always=False), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['organization_id'], ['organizations.id'], name=op.f('fk_users_organization_id_organizations'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_users'))
    )
    op.create_index(op.f('ix_users_organization_id'), 'users', ['organization_id'], unique=False)
    op.create_index('uq_users_email_lower', 'users', [sa.literal_column('lower(email)')], unique=True)
    op.create_table('audit_logs',
    sa.Column('organization_id', sa.BigInteger(), nullable=False),
    sa.Column('user_id', sa.BigInteger(), nullable=True),
    sa.Column('action', sa.String(length=80), nullable=False),
    sa.Column('entity_type', sa.String(length=60), nullable=False),
    sa.Column('entity_id', sa.BigInteger(), nullable=True),
    sa.Column('changes', postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'{}'::jsonb"), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('id', sa.BigInteger(), sa.Identity(always=False), nullable=False),
    sa.ForeignKeyConstraint(['organization_id'], ['organizations.id'], name=op.f('fk_audit_logs_organization_id_organizations'), ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_audit_logs_user_id_users'), ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_audit_logs'))
    )
    op.create_index('ix_audit_logs_entity_type_entity_id', 'audit_logs', ['entity_type', 'entity_id'], unique=False)
    op.create_index('ix_audit_logs_organization_id_created_at', 'audit_logs', ['organization_id', 'created_at'], unique=False)
    op.create_index(op.f('ix_audit_logs_user_id'), 'audit_logs', ['user_id'], unique=False)
    op.create_table('campaigns',
    sa.Column('organization_id', sa.BigInteger(), nullable=False),
    sa.Column('created_by_id', sa.BigInteger(), nullable=True),
    sa.Column('name', sa.String(length=80), nullable=False),
    sa.Column('segment', sa.Enum('premium', 'business', 'free', 'high-value', 'at-risk', 'power-users', 'steady', 'drifting', 'dormant', name='segment', native_enum=False, create_constraint=True, length=40), nullable=False),
    sa.Column('channel', sa.Enum('Email', 'In-app', 'WhatsApp', 'Account manager call', name='channel', native_enum=False, create_constraint=True, length=40), nullable=False),
    sa.Column('offer', sa.Enum('Discount', 'Plan upgrade trial', 'Onboarding session', 'No offer', name='offer', native_enum=False, create_constraint=True, length=40), nullable=False),
    sa.Column('discount_percent', sa.Integer(), server_default=sa.text('0'), nullable=False),
    sa.Column('holdout_percent', sa.Integer(), server_default=sa.text('10'), nullable=False),
    sa.Column('message', sa.String(length=600), nullable=False),
    sa.Column('status', sa.Enum('draft', 'scheduled', 'active', 'paused', 'completed', name='status', native_enum=False, create_constraint=True, length=40), server_default='draft', nullable=False),
    sa.Column('start_date', sa.Date(), nullable=False),
    sa.Column('end_date', sa.Date(), nullable=False),
    sa.Column('id', sa.BigInteger(), sa.Identity(always=False), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("(offer = 'Discount' AND discount_percent BETWEEN 5 AND 50) OR (offer <> 'Discount' AND discount_percent = 0)", name=op.f('ck_campaigns_discount_matches_offer')),
    sa.CheckConstraint('end_date > start_date', name=op.f('ck_campaigns_ends_after_start')),
    sa.CheckConstraint('holdout_percent BETWEEN 0 AND 30', name=op.f('ck_campaigns_holdout_range')),
    sa.ForeignKeyConstraint(['created_by_id'], ['users.id'], name=op.f('fk_campaigns_created_by_id_users'), ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['organization_id'], ['organizations.id'], name=op.f('fk_campaigns_organization_id_organizations'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_campaigns'))
    )
    op.create_index(op.f('ix_campaigns_created_by_id'), 'campaigns', ['created_by_id'], unique=False)
    op.create_index('ix_campaigns_organization_id_status', 'campaigns', ['organization_id', 'status'], unique=False)
    op.create_table('churn_predictions',
    sa.Column('customer_id', sa.BigInteger(), nullable=False),
    sa.Column('model_run_id', sa.BigInteger(), nullable=False),
    sa.Column('snapshot_date', sa.Date(), nullable=False),
    sa.Column('probability', sa.Numeric(precision=5, scale=4), nullable=False),
    sa.Column('risk_band', sa.String(length=10), sa.Computed("CASE WHEN probability >= 0.6 THEN 'critical' WHEN probability >= 0.35 THEN 'high' WHEN probability >= 0.15 THEN 'medium' ELSE 'low' END", persisted=True), nullable=False),
    sa.Column('drivers', postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'[]'::jsonb"), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('id', sa.BigInteger(), sa.Identity(always=False), nullable=False),
    sa.CheckConstraint('probability BETWEEN 0 AND 1', name=op.f('ck_churn_predictions_probability_range')),
    sa.ForeignKeyConstraint(['customer_id'], ['customers.id'], name=op.f('fk_churn_predictions_customer_id_customers'), ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['model_run_id'], ['model_runs.id'], name=op.f('fk_churn_predictions_model_run_id_model_runs'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_churn_predictions')),
    sa.UniqueConstraint('customer_id', 'model_run_id', 'snapshot_date', name=op.f('uq_churn_predictions_customer_id_model_run_id_snapshot_date'))
    )
    op.create_index('ix_churn_predictions_model_run_id_snapshot_date', 'churn_predictions', ['model_run_id', 'snapshot_date', 'probability'], unique=False)
    op.create_table('customer_features',
    sa.Column('customer_id', sa.BigInteger(), nullable=False),
    sa.Column('snapshot_date', sa.Date(), nullable=False),
    sa.Column('plan', sa.Enum('Free', 'Premium', 'Business', name='plan', native_enum=False, create_constraint=True, length=40), nullable=False),
    sa.Column('billing_cycle', sa.Enum('Monthly', 'Annual', name='billing_cycle', native_enum=False, create_constraint=True, length=40), nullable=False),
    sa.Column('seats', sa.Integer(), nullable=False),
    sa.Column('mrr', sa.Numeric(precision=12, scale=2), nullable=False),
    sa.Column('tenure_days', sa.Integer(), nullable=False),
    sa.Column('engagement_score', sa.Integer(), nullable=False),
    sa.Column('sessions_30d', sa.Integer(), nullable=False),
    sa.Column('sessions_previous_30d', sa.Integer(), nullable=False),
    sa.Column('last_active_days', sa.Integer(), nullable=True),
    sa.Column('payment_failures_90d', sa.Integer(), nullable=False),
    sa.Column('support_tickets_90d', sa.Integer(), nullable=False),
    sa.Column('revenue_to_date', sa.Numeric(precision=14, scale=2), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('id', sa.BigInteger(), sa.Identity(always=False), nullable=False),
    sa.CheckConstraint('engagement_score BETWEEN 0 AND 100', name=op.f('ck_customer_features_engagement_range')),
    sa.ForeignKeyConstraint(['customer_id'], ['customers.id'], name=op.f('fk_customer_features_customer_id_customers'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_customer_features')),
    sa.UniqueConstraint('customer_id', 'snapshot_date', name=op.f('uq_customer_features_customer_id_snapshot_date'))
    )
    op.create_index('ix_customer_features_snapshot_date', 'customer_features', ['snapshot_date'], unique=False)
    op.create_table('ltv_predictions',
    sa.Column('customer_id', sa.BigInteger(), nullable=False),
    sa.Column('model_run_id', sa.BigInteger(), nullable=False),
    sa.Column('snapshot_date', sa.Date(), nullable=False),
    sa.Column('predicted_revenue_12m', sa.Numeric(precision=14, scale=2), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('id', sa.BigInteger(), sa.Identity(always=False), nullable=False),
    sa.CheckConstraint('predicted_revenue_12m >= 0', name=op.f('ck_ltv_predictions_revenue_not_negative')),
    sa.ForeignKeyConstraint(['customer_id'], ['customers.id'], name=op.f('fk_ltv_predictions_customer_id_customers'), ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['model_run_id'], ['model_runs.id'], name=op.f('fk_ltv_predictions_model_run_id_model_runs'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_ltv_predictions')),
    sa.UniqueConstraint('customer_id', 'model_run_id', 'snapshot_date', name=op.f('uq_ltv_predictions_customer_id_model_run_id_snapshot_date'))
    )
    op.create_index('ix_ltv_predictions_model_run_id_snapshot_date', 'ltv_predictions', ['model_run_id', 'snapshot_date'], unique=False)
    op.create_table('subscriptions',
    sa.Column('customer_id', sa.BigInteger(), nullable=False),
    sa.Column('plan', sa.Enum('Free', 'Premium', 'Business', name='plan', native_enum=False, create_constraint=True, length=40), nullable=False),
    sa.Column('billing_cycle', sa.Enum('Monthly', 'Annual', name='billing_cycle', native_enum=False, create_constraint=True, length=40), nullable=False),
    sa.Column('seats', sa.Integer(), server_default=sa.text('1'), nullable=False),
    sa.Column('mrr', sa.Numeric(precision=12, scale=2), nullable=False),
    sa.Column('start_date', sa.Date(), nullable=False),
    sa.Column('end_date', sa.Date(), nullable=True),
    sa.Column('id', sa.BigInteger(), sa.Identity(always=False), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("plan <> 'Free' OR mrr = 0", name=op.f('ck_subscriptions_free_has_no_mrr')),
    sa.CheckConstraint('end_date >= start_date', name=op.f('ck_subscriptions_ends_after_start')),
    sa.CheckConstraint('mrr >= 0', name=op.f('ck_subscriptions_mrr_not_negative')),
    sa.CheckConstraint('seats >= 1', name=op.f('ck_subscriptions_seats_positive')),
    sa.ForeignKeyConstraint(['customer_id'], ['customers.id'], name=op.f('fk_subscriptions_customer_id_customers'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_subscriptions'))
    )
    op.create_index('ix_subscriptions_customer_id_start_date', 'subscriptions', ['customer_id', 'start_date'], unique=False)
    op.create_index('uq_subscriptions_one_open', 'subscriptions', ['customer_id'], unique=True, postgresql_where=sa.text('end_date IS NULL'))
    op.create_table('usage_events',
    sa.Column('customer_id', sa.BigInteger(), nullable=False),
    sa.Column('event_type', sa.Enum('session', 'feature_used', 'support_ticket', name='event_type', native_enum=False, create_constraint=True, length=40), nullable=False),
    sa.Column('occurred_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('quantity', sa.Integer(), server_default=sa.text('1'), nullable=False),
    sa.Column('details', postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'{}'::jsonb"), nullable=False),
    sa.Column('id', sa.BigInteger(), sa.Identity(always=False), nullable=False),
    sa.CheckConstraint('quantity > 0', name=op.f('ck_usage_events_quantity_positive')),
    sa.ForeignKeyConstraint(['customer_id'], ['customers.id'], name=op.f('fk_usage_events_customer_id_customers'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_usage_events'))
    )
    op.create_index('ix_usage_events_customer_id_event_type_occurred_at', 'usage_events', ['customer_id', 'event_type', 'occurred_at'], unique=False)
    op.create_table('campaign_assignments',
    sa.Column('campaign_id', sa.BigInteger(), nullable=False),
    sa.Column('customer_id', sa.BigInteger(), nullable=False),
    sa.Column('assignment_group', sa.Enum('treatment', 'holdout', name='assignment_group', native_enum=False, create_constraint=True, length=40), nullable=False),
    sa.Column('assigned_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('contacted_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('id', sa.BigInteger(), sa.Identity(always=False), nullable=False),
    sa.CheckConstraint("assignment_group <> 'holdout' OR contacted_at IS NULL", name=op.f('ck_campaign_assignments_holdout_not_contacted')),
    sa.ForeignKeyConstraint(['campaign_id'], ['campaigns.id'], name=op.f('fk_campaign_assignments_campaign_id_campaigns'), ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['customer_id'], ['customers.id'], name=op.f('fk_campaign_assignments_customer_id_customers'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_campaign_assignments')),
    sa.UniqueConstraint('campaign_id', 'customer_id', name=op.f('uq_campaign_assignments_campaign_id_customer_id'))
    )
    op.create_index(op.f('ix_campaign_assignments_customer_id'), 'campaign_assignments', ['customer_id'], unique=False)
    op.create_table('invoices',
    sa.Column('customer_id', sa.BigInteger(), nullable=False),
    sa.Column('subscription_id', sa.BigInteger(), nullable=False),
    sa.Column('amount', sa.Numeric(precision=12, scale=2), nullable=False),
    sa.Column('currency', sa.String(length=3), server_default='INR', nullable=False),
    sa.Column('status', sa.Enum('open', 'paid', 'void', name='status', native_enum=False, create_constraint=True, length=40), nullable=False),
    sa.Column('period_start', sa.Date(), nullable=False),
    sa.Column('period_end', sa.Date(), nullable=False),
    sa.Column('issued_date', sa.Date(), nullable=False),
    sa.Column('paid_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('id', sa.BigInteger(), sa.Identity(always=False), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("(status = 'paid') = (paid_at IS NOT NULL)", name=op.f('ck_invoices_paid_has_date')),
    sa.CheckConstraint('amount >= 0', name=op.f('ck_invoices_amount_not_negative')),
    sa.CheckConstraint('period_end > period_start', name=op.f('ck_invoices_period_order')),
    sa.ForeignKeyConstraint(['customer_id'], ['customers.id'], name=op.f('fk_invoices_customer_id_customers'), ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['subscription_id'], ['subscriptions.id'], name=op.f('fk_invoices_subscription_id_subscriptions'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_invoices')),
    sa.UniqueConstraint('subscription_id', 'period_start', name=op.f('uq_invoices_subscription_id_period_start'))
    )
    op.create_index('ix_invoices_customer_id_issued_date', 'invoices', ['customer_id', 'issued_date'], unique=False)
    op.create_table('campaign_outcomes',
    sa.Column('assignment_id', sa.BigInteger(), nullable=False),
    sa.Column('opened_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('accepted_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('retained', sa.Boolean(), nullable=True),
    sa.Column('revenue_after', sa.Numeric(precision=12, scale=2), nullable=True),
    sa.Column('cost', sa.Numeric(precision=10, scale=2), server_default=sa.text('0'), nullable=False),
    sa.Column('measured_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('id', sa.BigInteger(), sa.Identity(always=False), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint('cost >= 0', name=op.f('ck_campaign_outcomes_cost_not_negative')),
    sa.ForeignKeyConstraint(['assignment_id'], ['campaign_assignments.id'], name=op.f('fk_campaign_outcomes_assignment_id_campaign_assignments'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_campaign_outcomes')),
    sa.UniqueConstraint('assignment_id', name=op.f('uq_campaign_outcomes_assignment_id'))
    )
    op.create_table('payments',
    sa.Column('invoice_id', sa.BigInteger(), nullable=False),
    sa.Column('amount', sa.Numeric(precision=12, scale=2), nullable=False),
    sa.Column('status', sa.Enum('succeeded', 'failed', name='status', native_enum=False, create_constraint=True, length=40), nullable=False),
    sa.Column('method', sa.String(length=40), nullable=True),
    sa.Column('failure_reason', sa.String(length=120), nullable=True),
    sa.Column('attempted_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('id', sa.BigInteger(), sa.Identity(always=False), nullable=False),
    sa.CheckConstraint('amount > 0', name=op.f('ck_payments_amount_positive')),
    sa.ForeignKeyConstraint(['invoice_id'], ['invoices.id'], name=op.f('fk_payments_invoice_id_invoices'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_payments'))
    )
    op.create_index('ix_payments_failed_at', 'payments', ['attempted_at'], unique=False, postgresql_where=sa.text("status = 'failed'"))
    op.create_index('ix_payments_invoice_id_attempted_at', 'payments', ['invoice_id', 'attempted_at'], unique=False)


def downgrade() -> None:
    op.drop_index('ix_payments_invoice_id_attempted_at', table_name='payments')
    op.drop_index('ix_payments_failed_at', table_name='payments', postgresql_where=sa.text("status = 'failed'"))
    op.drop_table('payments')
    op.drop_table('campaign_outcomes')
    op.drop_index('ix_invoices_customer_id_issued_date', table_name='invoices')
    op.drop_table('invoices')
    op.drop_index(op.f('ix_campaign_assignments_customer_id'), table_name='campaign_assignments')
    op.drop_table('campaign_assignments')
    op.drop_index('ix_usage_events_customer_id_event_type_occurred_at', table_name='usage_events')
    op.drop_table('usage_events')
    op.drop_index('uq_subscriptions_one_open', table_name='subscriptions', postgresql_where=sa.text('end_date IS NULL'))
    op.drop_index('ix_subscriptions_customer_id_start_date', table_name='subscriptions')
    op.drop_table('subscriptions')
    op.drop_index('ix_ltv_predictions_model_run_id_snapshot_date', table_name='ltv_predictions')
    op.drop_table('ltv_predictions')
    op.drop_index('ix_customer_features_snapshot_date', table_name='customer_features')
    op.drop_table('customer_features')
    op.drop_index('ix_churn_predictions_model_run_id_snapshot_date', table_name='churn_predictions')
    op.drop_table('churn_predictions')
    op.drop_index('ix_campaigns_organization_id_status', table_name='campaigns')
    op.drop_index(op.f('ix_campaigns_created_by_id'), table_name='campaigns')
    op.drop_table('campaigns')
    op.drop_index(op.f('ix_audit_logs_user_id'), table_name='audit_logs')
    op.drop_index('ix_audit_logs_organization_id_created_at', table_name='audit_logs')
    op.drop_index('ix_audit_logs_entity_type_entity_id', table_name='audit_logs')
    op.drop_table('audit_logs')
    op.drop_index('uq_users_email_lower', table_name='users')
    op.drop_index(op.f('ix_users_organization_id'), table_name='users')
    op.drop_table('users')
    op.drop_index('uq_model_runs_one_deployed', table_name='model_runs', postgresql_where=sa.text("status = 'deployed'"))
    op.drop_table('model_runs')
    op.drop_index('ix_customers_organization_id_status', table_name='customers')
    op.drop_index('ix_customers_organization_id_signup_date', table_name='customers')
    op.drop_index('ix_customers_organization_id_cancelled_date', table_name='customers')
    op.drop_table('customers')
    op.drop_table('organizations')
