# Database schema

PostgreSQL 16. Models are in `backend/app/models`, and migrations are in `backend/migrations/versions`.

## Tables

| Table | One row is | Belongs to |
| --- | --- | --- |
| `organizations` | A workspace | |
| `users` | A person who signs in | `organizations` |
| `user_sessions` | A browser that is signed in | `users` |
| `auth_codes` | A code sent to a person, stored as a hash | `users` |
| `password_history` | An earlier password hash, so it can't be reused | `users` |
| `login_events` | A sign-in or a failed try | `users` |
| `oauth_accounts` | A linked Google or GitHub account | `users` |
| `audit_logs` | A recorded change | `organizations`, `users` |
| `customers` | A customer | `organizations` |
| `subscriptions` | A period on one plan | `customers` |
| `invoices` | A bill | `customers`, `subscriptions` |
| `payments` | An attempt to pay, including failed ones | `invoices` |
| `usage_events` | Product activity or a support ticket | `customers` |
| `customer_features` | What was known about a customer on one date | `customers` |
| `model_runs` | A training run of the churn or LTV model | `organizations` |
| `churn_predictions` | A churn probability for one customer, run and date | `customers`, `model_runs` |
| `ltv_predictions` | Expected 12-month revenue for one customer, run and date | `customers`, `model_runs` |
| `campaigns` | A retention campaign | `organizations`, `users` |
| `campaign_assignments` | A customer's place in a campaign: treatment or holdout | `campaigns`, `customers` |
| `campaign_outcomes` | What happened to that customer | `campaign_assignments` |
| `dashboard_layouts` | One person's dashboard widgets, for each view | `users`, `organizations` |
| `dashboard_insights` | A set of insights that Gemini wrote for one choice of filters | `organizations`, `users` |

## Rules the database enforces

- A customer has at most one open subscription. A plan change closes one row and opens another, so history is kept.
- A customer is `cancelled` exactly when `cancelled_date` is set.
- Each workspace has at most one deployed churn model and one deployed LTV model.
- `risk_band` is worked out from the probability: medium from 0.15, high from 0.35, critical from 0.60. The frontend uses the same limits.
- Holdout customers can't be marked as contacted.
- Money is stored as exact decimals in INR, never as floating point.

- Requests run as the role `retainiq_app`, which sees only the rows of the signed-in person's company. `docs/security.md` explains it.
- That role can add to `audit_logs`, but can't change or delete what is there.

## Choices to know about

- Deleting an organization deletes all its data. Deleting a user keeps their campaigns and audit entries.
- Imported customers have one subscription, from the day they joined. Their bills are made from their payments: a failed payment and its retries within 14 days share a bill.
- Support tickets are `usage_events` with the type `support_ticket`.
- Plan names are Free, Premium and Business, as in the frontend. `ml/scripts/generate_synthetic_data.py` still uses Basic, Pro and Business.
- `customers.is_synthetic` and `model_runs.trained_on_synthetic` keep invented data separate from real data.
- `customer_features` only reads data from before its `snapshot_date`, to avoid target leakage.

## Changing the schema

Edit the models, then run these in `backend`:

```bash
alembic revision --autogenerate -m "describe the change"
alembic upgrade head
pytest
```

Read the generated file before applying it. Alembic does not notice changes to CHECK constraints, including new values in `app/models/enums.py`, so write those by hand.
