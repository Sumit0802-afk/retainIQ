"""Builds customer_features from raw history. Only data from before the snapshot is read."""

from datetime import date

from sqlalchemy import text
from sqlalchemy.orm import Session

# 45 sessions in 30 days earns the full engagement score.
FULL_ENGAGEMENT_SESSIONS = 45

_BUILD = text("""
INSERT INTO customer_features (
    customer_id, snapshot_date, plan, billing_cycle, seats, mrr, tenure_days, engagement_score, sessions_30d,
    sessions_previous_30d, last_active_days, payment_failures_90d, support_tickets_90d, revenue_to_date
)
SELECT c.id, :day, s.plan, s.billing_cycle, s.seats, s.mrr, CAST(:day AS date) - c.signup_date,
    LEAST(100, ROUND(100.0 * u.recent / :full))::int, u.recent, u.previous,
    CAST(:day AS date) - (u.last_seen AT TIME ZONE 'UTC')::date, p.failures, u.tickets, p.revenue
FROM customers c
JOIN LATERAL (
    SELECT * FROM subscriptions s
    WHERE s.customer_id = c.id AND s.start_date < :day AND (s.end_date IS NULL OR s.end_date >= :day)
    ORDER BY s.start_date DESC LIMIT 1
) s ON true
CROSS JOIN LATERAL (
    SELECT
        COALESCE(SUM(e.quantity) FILTER (WHERE e.event_type = 'session' AND e.occurred_at >= b.day - INTERVAL '30 days'), 0)::int AS recent,
        COALESCE(SUM(e.quantity) FILTER (WHERE e.event_type = 'session' AND e.occurred_at < b.day - INTERVAL '30 days'
            AND e.occurred_at >= b.day - INTERVAL '60 days'), 0)::int AS previous,
        MAX(e.occurred_at) FILTER (WHERE e.event_type = 'session') AS last_seen,
        COALESCE(SUM(e.quantity) FILTER (WHERE e.event_type = 'support_ticket' AND e.occurred_at >= b.day - INTERVAL '90 days'), 0)::int AS tickets
    FROM usage_events e, (SELECT CAST(:day AS timestamp) AT TIME ZONE 'UTC' AS day) b
    WHERE e.customer_id = c.id AND e.occurred_at < b.day
) u
CROSS JOIN LATERAL (
    SELECT
        COUNT(*) FILTER (WHERE y.status = 'failed' AND y.attempted_at >= b.day - INTERVAL '90 days')::int AS failures,
        COALESCE(SUM(y.amount) FILTER (WHERE y.status = 'succeeded'), 0) AS revenue
    FROM invoices i JOIN payments y ON y.invoice_id = i.id, (SELECT CAST(:day AS timestamp) AT TIME ZONE 'UTC' AS day) b
    WHERE i.customer_id = c.id AND y.attempted_at < b.day
) p
WHERE c.organization_id = :org AND c.signup_date < :day AND (c.cancelled_date IS NULL OR c.cancelled_date >= :day)
ON CONFLICT (customer_id, snapshot_date) DO UPDATE SET
    plan = EXCLUDED.plan, billing_cycle = EXCLUDED.billing_cycle, seats = EXCLUDED.seats, mrr = EXCLUDED.mrr,
    tenure_days = EXCLUDED.tenure_days, engagement_score = EXCLUDED.engagement_score, sessions_30d = EXCLUDED.sessions_30d,
    sessions_previous_30d = EXCLUDED.sessions_previous_30d, last_active_days = EXCLUDED.last_active_days,
    payment_failures_90d = EXCLUDED.payment_failures_90d, support_tickets_90d = EXCLUDED.support_tickets_90d,
    revenue_to_date = EXCLUDED.revenue_to_date, created_at = now()
""")


def build_customer_features(session: Session, organization_id: int, snapshot_date: date) -> int:
    """Creates or refreshes one row per customer who was subscribed on `snapshot_date`."""
    result = session.execute(_BUILD, {"org": organization_id, "day": snapshot_date, "full": FULL_ENGAGEMENT_SESSIONS})
    return result.rowcount
