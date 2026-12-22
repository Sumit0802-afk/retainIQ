# API

FastAPI, in `backend/app`. Every path starts with `/api/v1`, and every response uses camelCase keys that match `frontend/src/types/index.ts`. Interactive docs are at http://localhost:8000/docs while the API runs.

## Endpoints

| Method and path | Returns | Used by |
| --- | --- | --- |
| `GET /health` | `{"status": "healthy"}`, without touching the database | Checks |
| `GET /health/database` | `connected` or `unreachable` | Checks |
| `GET /meta` | Snapshot date, customer counts and where scores come from | Checks |
| `POST /auth/login` | Signs in with `{"email": "...", "password": "..."}`, and sets the login cookie | Login page |
| `POST /auth/logout` | Signs out | Account menu |
| `GET, PATCH /auth/me` | The signed-in user and their company, or a new name and phone | Every page, Settings |
| `PATCH /auth/organization` | Changes the company's details. Admins only | Settings |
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

Every endpoint needs a login, except `/health`, `/health/database`, `/auth/login` and `/auth/logout`. Without one, the reply is a 401.

## Login and companies

- **One company each:** a user belongs to one organization. The API takes the organization from the signed-in user, never from the request, so nobody can ask for another company's data. Another company's customer or campaign gets a 404.
- **Passwords** are stored as scrypt hashes with a random salt, never as text.
- **Sessions:** the browser gets a random token in an HttpOnly cookie, which JavaScript can't read. `user_sessions` stores only the token's hash. A session lasts `SESSION_DAYS` (7 days), and signing out deletes it.
- **Guessing:** after 5 wrong passwords for one email from one address, that pair is blocked for 15 minutes. The count is in memory, so restarting the API clears it.
- **When you deploy:** set `APP_ENV=production`, so the cookie is only sent over HTTPS. Put the website and the API on the same domain, such as `app.example.com` and `api.example.com`, because browsers don't send this cookie between unrelated domains.

There is no signup page. Create users in `backend`:

```bash
python -m scripts.create_user demo@retainiq.example --name "Demo User"
python -m scripts.create_user owner@acme.example --name "Asha Rao" --company "Acme"
```

The script asks for the password. Run it again with the same email to set a new password, which also signs that user out everywhere.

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

- **A new company starts empty.** Importing its customers is not built yet, so only the demo workspace has data.
- **No signup, Google login or "forgot password".** Use `scripts.create_user`.
- **Nothing is sent to customers.** Creating a campaign saves it and fixes its audience: a random `holdoutPercent` share is held back for comparison. `POST /offers` writes an `offer.recorded` row in `audit_logs` and nothing else.
- **Campaign results** appear only when `campaign_outcomes` has rows, and nothing writes those yet.

## Tests

`pytest` in `backend` runs the database and API tests against a separate `retainiq_test` database, which is created and deleted for each run. PostgreSQL must be running.
