# API

FastAPI, in `backend/app`. Every path starts with `/api/v1`, and every response uses camelCase keys that match `frontend/src/types/index.ts`. Interactive docs are at http://localhost:8000/docs while the API runs.

## Endpoints

| Method and path | Returns | Used by |
| --- | --- | --- |
| `GET /health` | `{"status": "healthy"}`, without touching the database | Checks |
| `GET /health/database` | `connected` or `unreachable` | Checks |
| `GET /meta` | Snapshot date, customer counts and where scores come from | Checks |
| `GET /customers` | One page of customers. Query: `search`, `plan`, `status`, `risk`, `segment`, `page`, `page_size` (up to 200), `sort`, `direction` | Customers, search |
| `GET /customers/{id}` | One customer, by code such as `CUST0000001` | Customer page |
| `GET /analytics/dashboard?range=` | KPIs, growth, plans, top at-risk customers, revenue impact | Dashboard |
| `GET /analytics/churn?range=` | Churn rate, risk bands, factors, high-risk list | Churn Intelligence |
| `GET /analytics/ltv` | LTV averages, distribution, tiers, top 50 | LTV Analytics |
| `GET /segments` | The 9 segments with their figures | Segmentation, campaign form |
| `GET /simulator/pools` | Customers and revenue the simulator can target | Revenue Simulator |
| `GET, POST /campaigns` | Campaign list, or a new campaign with its audience | Campaigns |
| `GET, PATCH, DELETE /campaigns/{id}` | One campaign, a status change, or deletion | Campaign page |
| `POST /offers` | Records an offer for one customer | Make an offer |
| `GET /reports/{id}?range=` | `analytics`, `churn`, `ltv` or `revenue` report | Reports |
| `GET /models` | Deployed churn and LTV models. Empty until one is trained | Model Monitor |
| `GET /notifications` | Alerts for the bell | Header |
| `POST /assistant/messages` | An answer to `{"question": "...", "history": []}` | AI Assistant |

`range` is `7d`, `30d`, `90d` or `12m`. Wrong values get a 422 response, and missing items get a 404.

## Where the figures come from

- **Date:** figures are as of the newest `customer_features` snapshot, which is the day the seed script ran. Nothing after that date exists in the data.
- **Churn and LTV scores:** until a model is deployed, they come from a rule-based baseline in `app/services/scoring.py`: low engagement, falling usage, failed payments, support tickets and inactivity each add points. It is a rule of thumb, not a prediction. When `model_runs` has a deployed run with rows in `churn_predictions` or `ltv_predictions`, those replace the baseline for current customers. `GET /meta` says which one is in use.
- **Calculations:** `app/services/analytics.py` copies `frontend/src/mocks/metrics.ts`, so the pages work the same way with sample data and with the API.
- **Speed:** the API reads every customer once and keeps the result in memory for `CACHE_SECONDS` (5 minutes). After that it rebuilds in the background and keeps answering from the old copy. With 100,000 customers, a rebuild takes about 6 seconds and pages answer in under 1.5 seconds. After loading new data, restart the API to see it straight away.

## The AI Assistant

With `GEMINI_API_KEY` in `backend/.env`, `POST /assistant/messages` asks Gemini (`GEMINI_MODEL`, `gemini-3.5-flash-lite` by default, because it answers fastest).

1. Gemini gets the question, up to 10 earlier messages and the descriptions of 7 read-only tools in `app/services/assistant_tools.py`.
2. It names the tools it needs. The API runs them on the same figures as the dashboards and sends the results back.
3. Gemini words the answer. The table and links under it are built by the API, not by Gemini.

Names, companies and figures from the tool results are sent to Google. Emails are not. Google may use what is sent on its free tier to improve its products, so use a paid key before loading real customer data.

If the model is overloaded, the API asks it once more, then tries `GEMINI_FALLBACK_MODELS` in order (`gemini-3.6-flash`, then `gemini-3.8-flash`). If a model takes over 20 seconds or its usage limit is reached, the API goes straight to the next one.

Without a key, or when Gemini fails, the reply comes from keyword matching, and `note` says why. To ask from the terminal and see which tools were used, run `python -m scripts.ask "Which customers should I call this week?"` in `backend`.

## What is not real yet

- **No login.** Every request uses the workspace named by `ORGANIZATION_SLUG` (`demo-workspace`), and actions are recorded under its first admin.
- **Nothing is sent to customers.** Creating a campaign saves it and fixes its audience: a random `holdoutPercent` share is held back for comparison. `POST /offers` writes an `offer.recorded` row in `audit_logs` and nothing else.
- **Campaign results** appear only when `campaign_outcomes` has rows, and nothing writes those yet.

## Tests

`pytest` in `backend` runs the database and API tests against a separate `retainiq_test` database, which is created and deleted for each run. PostgreSQL must be running.
