# API

FastAPI, in `backend/app`. Every path starts with `/api/v1`, and every response uses camelCase keys that match `frontend/src/types/index.ts`. Interactive docs are at http://localhost:8000/docs while the API runs. They are off when `APP_ENV=production`.

## Endpoints

| Method and path | Returns | Used by |
| --- | --- | --- |
| `GET /health` | `{"status": "healthy"}`, without touching the database | Checks |
| `GET /health/database` | `connected` or `unreachable` | Checks |
| `GET /meta` | Snapshot date, customer counts and where scores come from | Checks |
| `GET /auth/options` | Which login services are set up on this server | Login page |
| `GET /auth/username?username=` | Whether a username is free | Create account |
| `POST /auth/signup` | Creates an account with its own empty company, and sends a code | Create account |
| `POST /auth/signup/contact` | Corrects the email before it is confirmed | Create account |
| `POST /auth/verify-email`, `/auth/verify-email/resend` | Confirms the email with the code, or sends a new one | Create account, login page |
| `POST /auth/login` | Signs in with `{"identifier": "...", "password": "...", "remember": false}`. `step` is `done`, `email_code`, `two_factor` or `verify_email` | Login page |
| `POST /auth/login/code`, `/auth/login/code/check` | Signs in with an emailed code: the second step after a password, or without one | Login page |
| `POST /auth/login/two-factor` | The second step: a code from the app, or a recovery code | Login page |
| `GET /auth/oauth/{provider}` | Starts signing in with `google` or `github` | Login page |
| `POST /auth/password/forgot`, `/auth/password/check`, `/auth/password/reset` | Sends a code and link, checks one of them, and saves the new password | Forgot password |
| `POST /auth/logout` | Signs out | Account menu |
| `POST /auth/password` | Changes the password and signs out other devices | Settings, Security |
| `GET /auth/sessions`, `DELETE /auth/sessions/{id}`, `POST /auth/sessions/end-others` | Signed-in devices, and signing them out | Settings, Security |
| `GET /auth/activity` | The last 20 sign-ins and failed tries | Settings, Security |
| `GET /auth/audit` | The company's security log. Admins only | Admins |
| `POST /auth/two-factor/setup`, `/enable`, `/disable` | Turns two-step login on or off | Settings, Security |
| `POST /auth/phone/code`, `/auth/phone/verify` | Confirms the mobile number by text message | Settings, Security |
| `GET, PATCH /auth/me` | The signed-in user and their company, or a new name and phone | Every page, Settings |
| `PATCH /auth/organization` | Changes the company's details. Admins only | Settings |
| `GET /customers` | One page of customers. Query: `search`, `plan`, `status`, `risk`, `segment`, `page`, `page_size` (up to 200), `sort`, `direction` | Customers, search |
| `GET /customers/{id}` | One customer, by code such as `CUST0000001` | Customer page |
| `GET /analytics/dashboard?range=` | KPIs, growth, plans, top at-risk customers, revenue impact | Dashboard |
| `GET /dashboard/overview` | KPI cards, charts, segments, cohorts, revenue, forecast and health, for the chosen filters | Dashboard |
| `GET /dashboard/history` | Scores on earlier dates. Separate, because the first request after new data takes a second or two | Dashboard |
| `GET /dashboard/customers` | One page of a list. Query: `view`, `since`, `until`, `search`, `member_of`, `min_ltv`, `max_ltv`, `sort`, `direction`, `page`, `page_size` (up to 100) | Dashboard |
| `GET /dashboard/customers/export` | The whole list, up to 20,000 rows | Dashboard |
| `GET /dashboard/insights` | The saved AI insights and actions, or rule-based ones. Never calls Gemini | Dashboard |
| `POST /dashboard/insights` | Writes new insights with Gemini and saves them. Not for viewers | Dashboard |
| `GET`, `PATCH /dashboard/layout`, `DELETE /dashboard/layout/{view}` | This person's own widgets in the admin, manager or analyst view | Dashboard |
| `GET /analytics/churn?range=` | Churn rate, risk bands, factors, high-risk list | Churn Intelligence |
| `GET /analytics/ltv` | LTV averages, distribution, tiers, top 50 | LTV Analytics |
| `GET /segments` | The 9 segments with their figures | Segmentation, campaign form |
| `GET /simulator/pools` | Customers and revenue the simulator can target | Revenue Simulator |
| `GET, POST /campaigns` | Campaign list, or a new campaign with its audience | Campaigns |
| `GET, PATCH, DELETE /campaigns/{id}` | One campaign, a status change, or deletion | Campaign page |
| `POST /offers` | Records an offer for one customer | Make an offer |
| `GET /reports/{id}?range=` | `analytics`, `churn`, `ltv` or `revenue` report | Reports |
| `POST /reports/{id}/exported` | Records in the security log that a report was downloaded | Reports |
| `GET /models` | Deployed churn and LTV models. Empty until one is trained | Model Monitor |
| `GET /imports` | What the company has added, where its scores come from, and how the last training went | Import data |
| `POST /imports/{kind}/preview` | Checks a CSV file and saves nothing. `kind` is `customers`, `usage`, `payments` or `tickets` | Import data |
| `POST /imports/{kind}` | Saves the good rows of the file | Import data |
| `DELETE /imports` | Deletes the company's customers, history, scores and campaigns. Admins only | Import data |
| `POST /models/train` | Starts training on the company's own data, in the background | Import data |
| `GET /notifications` | Alerts for the bell | Header |
| `POST /assistant/messages` | An answer to `{"question": "...", "history": []}` | AI Assistant |

`range` is `7d`, `30d`, `90d` or `12m`. Wrong values get a 422 response, and missing items get a 404.

Every endpoint needs a login, except `/health`, `/health/database` and the `/auth` endpoints for signing up, signing in and forgotten passwords. Without one, the reply is a 401. Viewers can read everything but can't change campaigns, and get a 403.

## Login and companies

- **One company each:** a user belongs to one organization. The API takes the organization from the signed-in user, never from the request, so nobody can ask for another company's data. PostgreSQL checks it a second time (`docs/security.md`). Another company's customer or campaign gets a 404.
- **Passwords** are stored as Argon2id hashes with a random salt, never as text. Older scrypt hashes still work, and change to Argon2id at the next sign-in.
- **Sessions:** the browser gets a random token in an HttpOnly cookie, which JavaScript can't read. `user_sessions` stores only the token's hash. A session ends after `IDLE_MINUTES` (60) without use, or `SHORT_SESSION_HOURS` (12). With "Keep me signed in" it lasts `SESSION_DAYS` (7) instead. Signing out deletes it. The token changes every 30 minutes, and using an old copy of it ends the session.
- **Other websites** can't act for a signed-in user: the cookie is SameSite=Lax, and a change from an address outside `CORS_ORIGINS` is refused.
- **Codes** have six digits, work once, last 10 minutes, and stop after 5 wrong tries. Only their hashes are stored. A person can ask for one a minute and 6 an hour.
- **Second step:** a correct password is followed by an emailed code, or a code from the authenticator app if two-step login is on. Demo addresses such as `demo@retainiq.example` have no inbox, so they skip it. `LOGIN_EMAIL_CODE=false` in `.env` turns the emailed code off.
- **Forgotten passwords:** the reply is the same whether or not the email has an account. A recently used password is refused, and every device is signed out.
- **Alerts:** a sign-in from a new device, or after several wrong passwords, is marked in the history and sent by email.
- **Guessing:** after 5 wrong passwords for one login from one address, that pair is blocked for 15 minutes. The count is in memory, so restarting the API clears it.
- **Online:** `docs/deploy.md` explains the hosting. `APP_ENV=production` sends the cookie only over HTTPS, and the website passes API requests on, because browsers don't send this cookie between unrelated domains.

People who sign up get their own company and are its admin. To add someone to an existing company, use the script in `backend`:

```bash
python -m scripts.create_user demo@retainiq.example --name "Demo User"
python -m scripts.create_user owner@acme.example --name "Asha Rao" --company "Acme"
```

The script asks for the password. Run it again with the same email to set a new password, which also signs that user out everywhere.

### Services to set up

The login pages show only what is set up. Put the keys in `backend/.env`, never in the website or in git, and restart the API. `backend/.env.example` has the links.

| Service | Settings | Without it |
| --- | --- | --- |
| Email | `SMTP_HOST`, `SMTP_USER`, `SMTP_PASSWORD`, `MAIL_FROM`. Or `BREVO_API_KEY` and `MAIL_FROM`, where the host blocks email ports | Codes appear in the API's window. In production, signup and recovery are refused |
| Google | `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` | No Google button |
| GitHub | `GITHUB_CLIENT_ID`, `GITHUB_CLIENT_SECRET` | No GitHub button |
| Text messages (Twilio) | `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, `TWILIO_FROM` | Mobile numbers are saved but not confirmed |

To check the email settings, run `python -m scripts.test_email you@example.com` in `backend`. It sends a test and explains what went wrong, without showing the password.

### Keeping emails out of Spam

- **The sender decides most of it.** Inboxes check that the server may send for the address in `MAIL_FROM` (SPF, DKIM and DMARC). A `gmail.com` address passes only through `smtp.gmail.com`. Through Brevo or Amazon SES, use an address on a domain you own, and add the provider's DNS records.
- **Amazon SES:** `SMTP_HOST=email-smtp.<region>.amazonaws.com`, port 587, with SMTP credentials made on its SMTP settings page, not an AWS access key. New accounts are in a sandbox that only sends to verified addresses, until AWS approves production access.
- **Links** to `localhost` are left out of emails. They appear once `WEBSITE_URL` is a public address.
- `scripts.test_email` warns when `MAIL_FROM` and `SMTP_HOST` don't fit together.

## Where the figures come from

- **Date:** figures are as of the newest `customer_features` snapshot. For the demo workspace, that is the day the seed script ran. For imported data, it is the day after the newest record in the files, and never later than today.
- **Churn and LTV scores:** until a model is deployed, they come from a rule-based baseline in `app/services/scoring.py`: low engagement, falling usage, failed payments, support tickets and inactivity each add points. It is a rule of thumb, not a prediction. When `model_runs` has a deployed run with rows in `churn_predictions` or `ltv_predictions`, those replace the baseline for current customers. `GET /meta` says which one is in use.
- **Calculations:** `app/services/analytics.py` copies `frontend/src/mocks/metrics.ts`, so the pages work the same way with sample data and with the API.
- **Speed:** the API reads every customer once and keeps the result in memory for `CACHE_SECONDS` (5 minutes). After that it rebuilds in the background and keeps answering from the old copy. With 100,000 customers, a rebuild takes about 6 seconds and pages answer in under 1.5 seconds. After loading data with a script, restart the API to see it straight away. Imports and training on the website show at once.

### The dashboard

Every `/dashboard` request for figures takes the same filters: `range` (`7d`, `30d`, `90d`, `12m`, `all`, or `custom` with `from` and `to`), `interval`, `plan`, `segment`, `risk`, `industry`, `min_revenue` and `max_revenue`. The company always comes from the login.

- **Revenue at risk** is each customer's leaving risk times their monthly revenue.
- **Risk and segment filters** use each customer's latest score, for earlier dates too.
- **Earlier scores** are worked out from the data known on that day, with today's model. Dates with under 60 days of usage before them are left out.
- **A comparison is empty** when the data doesn't reach back far enough. It is never estimated.
- **Health** is a points score from usage, payments and support tickets, apart from leaving risk. `services/health.py` has the rules.
- **Customers saved** counts only campaigns with measured results and a holdout group.
- **AI insights** may only use figures the API gave Gemini. Each one is checked, and a rule-based text takes the place of one that fails.

## Importing a company's data

The Import data page sends a file twice: once to check it and once to save it, with the same column choices. Nothing is kept in between. `app/services/csv_files.py` reads and checks the file, and `app/services/imports.py` saves it.

| File | Required columns | Optional columns |
| --- | --- | --- |
| Customers | ID, name, monthly amount, joined date | Left date, plan, email, company, city, industry, billing cycle, seats |
| Usage | Customer ID or email, date | Sessions |
| Payments | Customer ID or email, date, amount | Status, paid or failed |
| Support tickets | Customer ID or email, date | |

- **Whose data:** files go to the signed-in user's own company. The demo workspace refuses imports.
- **Column names** are matched automatically and can be changed. So can plan names, because RetainIQ has only Premium, Business and Free.
- **Dates** such as 03/04/2026 are read day first, unless another date in the file shows that the month comes first. The page shows how one was read.
- **Bad rows** are left out and listed with the reason. Amounts must be in rupees.
- **The same file twice** changes nothing. Customers are matched by ID and updated, and nobody is deleted. The other files replace what is saved for the customers in the file, between the file's first and last date.
- **A changed plan or amount** replaces the old one, so earlier months are worked out with the new one too.
- **Limits:** 25 MB and 500,000 rows a file.
- **Training** needs about 8 months of customers for leaving risk, and about 18 months of payments for LTV, with enough customers who left. A model goes live only if it beats its baseline. Otherwise the simple formula stays. New files are scored with the live model straight away.
- **Sample files** are in `frontend/public/samples`, made by `python -m scripts.make_sample_files`. Customers whose email ends in `.example` count as invented, so Model Monitor says that a model trained on them says nothing about real customers.

## The AI Assistant

With `GEMINI_API_KEY` in `backend/.env`, `POST /assistant/messages` asks Gemini (`GEMINI_MODEL`, `gemini-3.5-flash-lite` by default, because it answers fastest).

1. Gemini gets the question, up to 10 earlier messages and the descriptions of 7 read-only tools in `app/services/assistant_tools.py`.
2. It names the tools it needs. The API runs them on the same figures as the dashboards and sends the results back.
3. Gemini words the answer. The table and links under it are built by the API, not by Gemini.
4. `app/services/fact_check.py` compares every figure and customer name in the answer with the tool results. If something has no support, Gemini gets one chance to correct it. If it is still wrong, the wording is dropped and only the table, or a keyword reply, is shown.

The check doesn't see numbers written as words or counts up to 10, and can't tell when a true figure is described wrongly. `python -m scripts.check_assistant` in `backend` gives the real Gemini 9 questions about the demo workspace and compares its answers with the database.

Names, companies and figures from the tool results are sent to Google. Emails are not. Google may use what is sent on its free tier to improve its products, so use a paid key before loading real customer data.

If the model is overloaded, the API asks it once more, then tries `GEMINI_FALLBACK_MODELS` in order (`gemini-3.6-flash`, then `gemini-3.8-flash`). If a model takes over 20 seconds or its usage limit is reached, the API goes straight to the next one.

Without a key, or when Gemini fails, the reply comes from keyword matching, and `note` says why. To ask from the terminal and see which tools were used, run `python -m scripts.ask "Which customers should I call this week?"` in `backend`.

## What is not real yet

- **Passkeys** (signing in with a fingerprint or face) are not built. The way in without a password is an emailed code.
- **Inviting people** from the website is not built. Use `scripts.create_user`.
- **Nothing is sent to customers.** Creating a campaign saves it and fixes its audience: a random `holdoutPercent` share is held back for comparison. `POST /offers` writes an `offer.recorded` row in `audit_logs` and nothing else.
- **Campaign results** appear only when `campaign_outcomes` has rows, and nothing writes those yet.

## Tests

`pytest` in `backend` runs the database and API tests against a separate `retainiq_test` database, which is created and deleted for each run. PostgreSQL must be running.
