# Security

What protects the data, and where it is in the code. `backend/tests/test_security.py` tests these rules.

| Area | What happens | Where |
| --- | --- | --- |
| Passwords | Argon2id | `app/core/security.py` |
| Sessions | A random token in an HttpOnly cookie, and only its hash in the database. It changes every 30 minutes. An old copy ends the session. Signing out, a new password or "sign out" on the device list works at once. There are no JWTs, because those can't be taken back early | `app/services/auth.py`, `app/api/deps.py` |
| Companies | Every request runs as the PostgreSQL role `retainiq_app`, with row-level security on every table | `app/db/tenancy.py`, migration `0007` |
| Roles | Viewers read, admins manage the company. The API checks this, not the website | `app/api/deps.py` |
| Requests | Limits on size and number, checked input, security headers, and changes only from the website's own address | `app/core/guard.py`, `app/main.py` |
| AI Assistant | Reads only through a fixed list of functions, never SQL. Emails, phone numbers and keys are masked before Gemini sees them, and answers are checked before they are shown | `app/services/ai_safety.py`, `assistant_tools.py` |
| CSV files | Checked for size, type and content. Text that a spreadsheet would run as a formula is made harmless on export | `app/services/csv_files.py`, `frontend/src/lib/download.ts` |
| Security log | Sign-ins, codes, password and session changes, imports, exports and company settings, without passwords, codes or tokens | `app/services/audit.py`, `audit_logs` |
| Stored secrets | Authenticator app secrets are encrypted with `DATA_ENCRYPTION_KEY` | `app/db/encrypted.py` |

## When you change the code

- **A new table** needs a row-level security policy and grants in its migration, as in `0007`. Without grants, requests can't read it.
- **A new endpoint** that needs a login takes the user from `app/api/deps.py`. That also limits its database access to the company.
- **A new Python package** goes in `requirements.txt`, and its exact version in `constraints.txt`.
- **`.github/workflows/checks.yml`** runs the tests and looks for known vulnerabilities on every push and every Monday.

## Report a problem

Use Report a vulnerability on the repository's Security tab, or contact the owner. Please don't open a public issue.
