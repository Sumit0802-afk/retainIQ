# Put RetainIQ online for free

To use AWS instead, see `docs/deploy-aws.md`.

| Part | Runs on | Free plan limits that matter |
| --- | --- | --- |
| Website (`frontend`) | [Vercel](https://vercel.com) | For personal, non-commercial projects |
| API and models (`backend`) | [Render](https://render.com/docs/free) | 512 MB memory. Sleeps after 15 minutes without visitors and needs about a minute to wake |
| PostgreSQL | [Neon](https://neon.com/docs/introduction/plans) | 1 GB. Doesn't expire |
| Email codes | [Brevo](https://www.brevo.com) | 300 emails a day |

Visitors only open the website. It passes every `/api/v1` request on to the API (`frontend/next.config.ts`), because browsers block the login cookie between two unrelated addresses.

## Steps

1. **Neon:** create a project in the Singapore region and copy its connection string, which starts with `postgresql://`.
2. **Brevo:** verify the sender address under Settings > Senders, Domains, IPs. Then create an API key at https://app.brevo.com/settings/keys/api. It starts with `xkeysib-`.
3. **Render:** choose New > Blueprint and connect this repository. Render reads `render.yaml` and asks for the values below. When it is done, copy the API's address, such as `https://retainiq-api.onrender.com`, and check that `/api/v1/health/database` under it says `connected`.
4. **Vercel:** import this repository, set Root Directory to `frontend`, and add the variable `API_ORIGIN` with the API's address. Deploy, then copy the website's address.
5. **Render again:** set `WEBSITE_URL` to the website's address and save. Until this is right, signing in is refused with "This website may not use the API."

| Value on Render | What to enter |
| --- | --- |
| `DATABASE_URL` | Neon's connection string, exactly as copied |
| `WEBSITE_URL` | `http://localhost:3000` at first. Step 5 changes it |
| `BREVO_API_KEY` | Brevo's API key, not its SMTP key |
| `MAIL_FROM` | The verified sender address |
| `GEMINI_API_KEY` | The key from your own `backend/.env` |

Render makes `DATA_ENCRYPTION_KEY` itself. If it is missing under Environment, add it with Render's Generate button. Keep a copy somewhere safe and never change it: with another key, people who use an authenticator app can't finish signing in.

Keep these values out of git, chats and screenshots.

The online database starts empty, so create an account on the website, then add files under Import data and train the models there. Accounts and customers on your own computer stay where they are.

## Good to know

- **Updates:** every push to `main` deploys the website and the API again. New database migrations run when the API starts.
- **Models** are saved in the database, because Render erases files on every restart.
- **Email:** Render's free plan blocks ports 25, 465 and 587, so SMTP doesn't work there. Brevo's port 2525 timed out too. With `BREVO_API_KEY` set, emails go over HTTPS instead. For a `gmail.com` sender without its own domain, Brevo sends from a replacement address, and such emails can land in spam.
- **No code arrives?** Open `/api/v1/health/email` on the website. It tries the key with Brevo without sending anything, and says what to fix. `accepted` means that the key works. Brevo checks the sender only on a real email. Then look at Transactional > Logs in Brevo, then Logs in Render. Brevo can also block unknown servers under Settings > Security > Authorized IPs. Render's address can change, so deactivate the blocking for API keys there.
- **Locked out because email stopped?** Set `LOGIN_EMAIL_CODE` to `false` on Render.
- **Google and GitHub login** use the website's address online: `https://<website>/api/v1/auth/oauth/google/callback`.
- **Before showing it to someone,** open the website a few minutes early so that the server is awake.
- **Backups:** Neon's free plan keeps only a short history. Save your own copy regularly with `pg_dump --format=custom "<Neon's connection string>" > retainiq.dump`, and store it somewhere private.
- **Security:** `docs/security.md` says what protects the data.
- **Limits by visitor** use the address in `X-Forwarded-For`. Someone who calls the Render address directly can fake it. The limits per account and per code still apply.
