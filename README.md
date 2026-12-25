<!-- Header -->
<p align="center">
  <img src="https://capsule-render.vercel.app/api?type=waving&height=220&color=0:14161F,50:6C5CE7,100:7FDBDA&text=RetainIQ&fontColor=ffffff&fontSize=80&fontAlignY=38&desc=Know%20who%20is%20leaving.%20Keep%20them.&descAlignY=60&descSize=18&animation=fadeIn" alt="RetainIQ: Know who is leaving. Keep them." width="100%" />
</p>

<!-- Views -->
<p align="right">
  <a href="https://github.com/Sumit0802-afk/retainIQ">
    <img src="https://komarev.com/ghpvc/?username=Sumit0802-afk-retainIQ&label=Repo%20Views&color=6C5CE7&style=flat" alt="Repo views" />
  </a>
</p>

<!-- Typing SVG -->
<p align="center">
  <a href="https://retainiq1.vercel.app">
    <img src="https://readme-typing-svg.demolab.com?font=JetBrains+Mono&weight=500&size=22&duration=3500&pause=900&color=6C5CE7&center=true&vCenter=true&multiline=false&repeat=true&random=false&width=720&height=50&lines=Customer+intelligence+for+subscription+businesses;Leaving+risk+%C2%B7+Lifetime+value+%C2%B7+Campaigns+%C2%B7+AI+Assistant;From+customer+data+to+the+next+step" alt="Customer intelligence for subscription businesses" />
  </a>
</p>

<!-- Links -->
<p align="center">
  <a href="https://retainiq1.vercel.app" target="_blank">
    <img src="https://img.shields.io/badge/Website-14161F?style=for-the-badge&logo=vercel&logoColor=white" alt="Website" />
  </a>&nbsp;
  <a href="https://github.com/Sumit0802-afk/retainIQ" target="_blank">
    <img src="https://img.shields.io/badge/Repository-14161F?style=for-the-badge&logo=github&logoColor=white" alt="Repository" />
  </a>&nbsp;
  <a href="#-quick_start">
    <img src="https://img.shields.io/badge/Quick_Start-14161F?style=for-the-badge&logo=gnubash&logoColor=white" alt="Quick Start" />
  </a>&nbsp;
  <a href="#-deploy">
    <img src="https://img.shields.io/badge/Deploy-14161F?style=for-the-badge&logo=render&logoColor=white" alt="Deploy" />
  </a>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Next.js_16-14161F?style=flat-square&logo=nextdotjs&logoColor=white" alt="Next.js 16" />
  <img src="https://img.shields.io/badge/React_19-14161F?style=flat-square&logo=react&logoColor=61DAFB" alt="React 19" />
  <img src="https://img.shields.io/badge/TypeScript-14161F?style=flat-square&logo=typescript&logoColor=3178C6" alt="TypeScript" />
  <img src="https://img.shields.io/badge/Tailwind_CSS-14161F?style=flat-square&logo=tailwindcss&logoColor=38BDF8" alt="Tailwind CSS" />
  <img src="https://img.shields.io/badge/FastAPI-14161F?style=flat-square&logo=fastapi&logoColor=009688" alt="FastAPI" />
  <img src="https://img.shields.io/badge/Python_3.13-14161F?style=flat-square&logo=python&logoColor=3776AB" alt="Python 3.13" />
  <img src="https://img.shields.io/badge/PostgreSQL_16-14161F?style=flat-square&logo=postgresql&logoColor=4169E1" alt="PostgreSQL 16" />
  <img src="https://img.shields.io/badge/scikit--learn-14161F?style=flat-square&logo=scikitlearn&logoColor=F7931E" alt="scikit-learn" />
</p>

<br>

<!-- At a glance -->
<table align="center">
  <tr>
    <td align="center" width="25%" valign="top">
      <h3>📉</h3>
      <b>Leaving risk</b><br>
      <sub>Each customer's chance of cancelling in the next 30 days, with the reasons</sub>
    </td>
    <td align="center" width="25%" valign="top">
      <h3>💎</h3>
      <b>Lifetime value</b><br>
      <sub>What each customer is likely to pay over the next 12 months</sub>
    </td>
    <td align="center" width="25%" valign="top">
      <h3>🧪</h3>
      <b>Revenue simulator</b><br>
      <sub>Try a retention offer on paper before spending on it</sub>
    </td>
    <td align="center" width="25%" valign="top">
      <h3>💬</h3>
      <b>AI Assistant</b><br>
      <sub>Ask in plain words, and get answers checked against your data</sub>
    </td>
  </tr>
</table>

<br>

<p align="center">
  <img src="docs/screenshots/dashboard.jpg" alt="The RetainIQ dashboard: customer counts, risk levels, churn rate, lifetime value and revenue, with the AI Assistant beside them" width="100%" />
</p>

<p align="center"><sub>The demo workspace. Every customer in it is invented.</sub></p>

<blockquote align="center">
  <b>Keeping a customer starts with knowing who is about to leave.</b>
</blockquote>

<!-- From data to action -->
```mermaid
flowchart LR
    A([📥 Your CSV files]) --> B[🧹 Checked and saved]
    B --> C[🧠 Models trained<br/>on your history]
    C --> D[📉 Risk and value<br/>for every customer]
    D --> E[📣 Campaign or offer]
    E --> F([💜 Customers who stay])
```

<br>

<!-- About -->
## `> about.ts`

```typescript
const retainIQ = {
    tagline: "Know who is leaving. Keep them.",
    what: "A customer intelligence and retention app for subscription businesses",
    website: "https://retainiq1.vercel.app",
    answers: ["Who may leave?", "Why?", "What are they worth?", "What should we do next?"],
    stack: {
        frontend: ["Next.js 16", "React 19", "TypeScript", "Tailwind CSS", "Recharts"],
        backend: ["Python 3.13", "FastAPI", "SQLAlchemy", "Alembic"],
        machineLearning: ["XGBoost", "scikit-learn"],
        assistant: "Gemini",
        database: "PostgreSQL 16",
        hosting: ["Vercel", "Render", "Neon"]
    },
    demoData: "synthetic: no real customers in it",
    belief: "A score is only useful when you can see the reason behind it."
};
```

<p align="center">
  <img src="https://capsule-render.vercel.app/api?type=rect&height=2&color=0:14161F,50:6C5CE7,100:7FDBDA" alt="" width="100%" />
</p>

<!-- Tech Stack -->
## `> tech_stack`

<p align="center">
  <a href="https://skillicons.dev">
    <img src="https://skillicons.dev/icons?i=nextjs,react,ts,tailwind,python,fastapi,sklearn,postgres,docker,vercel,git,github&theme=dark&perline=12" alt="Next.js, React, TypeScript, Tailwind CSS, Python, FastAPI, scikit-learn, PostgreSQL, Docker, Vercel, Git, GitHub" />
  </a>
</p>

<p align="center">
  <img src="https://capsule-render.vercel.app/api?type=rect&height=2&color=0:14161F,50:6C5CE7,100:7FDBDA" alt="" width="100%" />
</p>

<!-- Features -->
## `> features`

<table align="center">
  <tr>
    <td width="33%" valign="top">
      📊 &nbsp;<b>Dashboard</b><br>
      <sub>KPIs, trends, cohorts, forecast and health, with your own layout</sub>
    </td>
    <td width="33%" valign="top">
      👥 &nbsp;<b>Customers</b><br>
      <sub>Search, filter and open anyone, with their risk and value</sub>
    </td>
    <td width="33%" valign="top">
      📉 &nbsp;<b>Leaving Risk</b><br>
      <sub>Who may leave next, and which signals point to it</sub>
    </td>
  </tr>
  <tr>
    <td width="33%" valign="top">
      💎 &nbsp;<b>LTV Analytics</b><br>
      <sub>Lifetime value by tier, with the top 50 customers</sub>
    </td>
    <td width="33%" valign="top">
      🧩 &nbsp;<b>Segmentation</b><br>
      <sub>9 ready-made groups by plan, value, risk and engagement</sub>
    </td>
    <td width="33%" valign="top">
      📣 &nbsp;<b>Campaigns</b><br>
      <sub>A fixed audience, with a random group held back to compare</sub>
    </td>
  </tr>
  <tr>
    <td width="33%" valign="top">
      🎚️ &nbsp;<b>Revenue Simulator</b><br>
      <sub>What an offer could save, before you make it</sub>
    </td>
    <td width="33%" valign="top">
      💬 &nbsp;<b>AI Assistant</b><br>
      <sub>Gemini, answering only from your own figures</sub>
    </td>
    <td width="33%" valign="top">
      📥 &nbsp;<b>Import data</b><br>
      <sub>Your customers from CSV files, checked row by row</sub>
    </td>
  </tr>
  <tr>
    <td width="33%" valign="top">
      🧾 &nbsp;<b>Reports</b><br>
      <sub>Analytics, churn, LTV and revenue, as CSV or JSON</sub>
    </td>
    <td width="33%" valign="top">
      🩺 &nbsp;<b>Model Monitor</b><br>
      <sub>How good each model is, and where it falls short</sub>
    </td>
    <td width="33%" valign="top">
      🔐 &nbsp;<b>Accounts</b><br>
      <sub>Emailed codes, two-step login, devices and history</sub>
    </td>
  </tr>
</table>

<details>
<summary><b>Every feature, in detail</b></summary>
<br>

```typescript
const dashboard = {
    shows: ["KPIs", "trends", "risk", "segments", "cohorts", "revenue forecast", "customer health"],
    filters: ["dates", "plan", "segment", "risk", "industry", "revenue"],
    layout: "admin, manager and analyst views, with widgets you can move or hide",
    insights: "written by Gemini or by fixed rules, and checked against the figures"
};

const leavingRisk = {
    question: "will this customer cancel in the next 30 days?",
    signals: ["engagement", "change in usage", "failed payments", "support tickets", "inactivity"],
    why: "each score comes with the reasons behind it"
};

const campaigns = {
    audience: "a segment, fixed when the campaign is created",
    holdout: "a random share is held back, so the effect can be measured",
    simulator: "estimates the revenue an offer could save"
};

const assistant = {
    reads: "the same figures as the dashboard, through 7 read-only tools",
    check: "figures and customer names are compared with the data before you see the answer",
    withoutKey: "simple keyword replies"
};

const importData = {
    files: ["customers", "usage", "payments", "support tickets"],
    check: "columns matched by name, bad rows listed with the reason",
    then: "train the models on your own history"
};

const accounts = {
    signIn: "password and an emailed code, or an emailed code alone",
    also: ["authenticator app", "recovery codes", "password reset", "signed-in devices", "login history"],
    optional: ["Google", "GitHub", "text messages"],
    privacy: "each company sees only its own customers"
};
```

</details>

<br>

<p align="center">
  <img src="docs/screenshots/login.jpg" alt="The sign-in page" width="80%" />
</p>
<p align="center">
  <img src="docs/screenshots/phones.jpg" alt="Sign in, create account, dashboard, customers and leaving risk on a phone" width="100%" />
</p>

<p align="center">
  <img src="https://capsule-render.vercel.app/api?type=rect&height=2&color=0:14161F,50:6C5CE7,100:7FDBDA" alt="" width="100%" />
</p>

<!-- Models -->
## `> models`

Two XGBoost models, each graded on newer data than it learned from. A model goes live only if it beats a simple baseline.

| Model | Predicts | Measure | Baseline | XGBoost |
| :--- | :--- | :--- | :---: | :---: |
| 📉 &nbsp;**Leaving risk** | Cancels within 30 days | PR-AUC | 0.35 | **0.41** |
| 💎 &nbsp;**Lifetime value** | Revenue over the next 12 months | R² | 0.72 | **0.83** |

> [!NOTE]
> These results come from **2,000 synthetic customers**. They show that the pipeline works, and say nothing about real customers.
> The churn model finds more of the customers who leave (recall 0.61), but about two in three of its warnings are false alarms (precision 0.36, against the baseline's 0.40).

Until a model is trained, scores come from a simple points formula, and the website says so. The method is in [docs/ml-methodology.md](docs/ml-methodology.md).

<p align="center">
  <img src="https://capsule-render.vercel.app/api?type=rect&height=2&color=0:14161F,50:6C5CE7,100:7FDBDA" alt="" width="100%" />
</p>

<!-- Quick Start -->
## `> quick_start`

**You need:** Node.js 22, Python 3.13 and Docker Desktop.

```bash
# 1. clone, and start PostgreSQL on port 15432
git clone https://github.com/Sumit0802-afk/retainIQ.git
cd retainIQ
docker compose -f infra/docker-compose.yml up -d

# 2. backend  ->  http://localhost:8000/docs
cd backend
python -m venv .venv
source .venv/bin/activate        # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
cp .env.example .env             # see > config.env
alembic upgrade head             # creates the tables
python -m scripts.seed           # 2,000 synthetic customers
python -m scripts.train          # trains both models
python -m scripts.create_user demo@retainiq.example --name "Demo User"   # asks for a password
uvicorn app.main:app --reload --reload-include .env --port 8000

# 3. frontend  ->  http://localhost:3000   (in a second terminal, from the retainIQ folder)
cd frontend
npm install
npm run dev
```

The website starts with built-in sample data. To use the database, create `frontend/.env.local` with these two lines and restart `npm run dev`:

```bash
NEXT_PUBLIC_API_URL=http://localhost:8000/api/v1
NEXT_PUBLIC_DATA_SOURCE=api
```

Then sign in as the demo user, or create an account and add your own files under **Import data**. Until email is set up, codes appear in the API's window.

**On Windows,** once this setup is done, double-click `Start RetainIQ.bat`. It starts the database, the API and the website, then opens the browser.

<p align="center">
  <img src="https://capsule-render.vercel.app/api?type=rect&height=2&color=0:14161F,50:6C5CE7,100:7FDBDA" alt="" width="100%" />
</p>

<!-- Config -->
## `> config.env`

```bash
# backend/.env: the defaults work on your own computer
DATABASE_URL=postgresql+psycopg://USER:PASSWORD@127.0.0.1:15432/retainiq
WEBSITE_URL=http://localhost:3000
APP_ENV=development            # production when hosted

# AI Assistant: optional, keyword replies without it
GEMINI_API_KEY=

# email for sign-in codes: required when hosted
SMTP_HOST=  SMTP_PORT=587  SMTP_USER=  SMTP_PASSWORD=  MAIL_FROM=
BREVO_API_KEY=                 # instead of SMTP, for hosts that block email ports

# optional
GOOGLE_CLIENT_ID=  GOOGLE_CLIENT_SECRET=                    # Continue with Google
GITHUB_CLIENT_ID=  GITHUB_CLIENT_SECRET=                    # Continue with GitHub
TWILIO_ACCOUNT_SID=  TWILIO_AUTH_TOKEN=  TWILIO_FROM=       # codes by text message
```

`backend/.env.example` lists every setting, with links to create the keys. To check email, run `python -m scripts.test_email you@example.com`.
`.env` files stay on your machine and are ignored by Git.

With a Gemini key, customer names, companies and figures in the assistant's results are sent to Google. Emails are not.

<p align="center">
  <img src="https://capsule-render.vercel.app/api?type=rect&height=2&color=0:14161F,50:6C5CE7,100:7FDBDA" alt="" width="100%" />
</p>

<!-- Architecture -->
## `> architecture`

```mermaid
flowchart LR
    U([Browser]) --> F[Frontend<br/>Next.js on Vercel]
    F -- REST /api/v1 --> B[Backend<br/>FastAPI on Render]
    B --> D[(PostgreSQL<br/>Neon)]
    B --> X[Models<br/>XGBoost]
    B --> G[AI Assistant<br/>Gemini]
    B --> M[Email<br/>SMTP]
```

```
retainIQ/
├── frontend/src/
│   ├── app/                   pages: dashboard, customers, churn, ltv, campaigns, import
│   ├── components/            charts, tables, dashboard widgets, assistant, sign-in
│   └── mocks/                 the built-in sample data
├── backend/
│   ├── app/api/v1/routes/     auth, customers, analytics, dashboard, campaigns, imports
│   ├── app/services/          the logic behind each route
│   ├── app/ml/                training, grading and scoring
│   ├── migrations/            database changes
│   └── scripts/               seed, train, create_user, test_email
├── infra/                     PostgreSQL in Docker, the Windows starter, AWS setup
├── ml/                        a standalone synthetic data script
└── docs/                      API, database, models and hosting
```

<p align="center">
  <img src="https://capsule-render.vercel.app/api?type=rect&height=2&color=0:14161F,50:6C5CE7,100:7FDBDA" alt="" width="100%" />
</p>

<!-- Deploy -->
## `> deploy`

```yaml
frontend:
  host: Vercel
  rootDirectory: frontend
  env: { API_ORIGIN: "https://<api>.onrender.com" }

backend:
  host: Render                 # reads render.yaml
  rootDirectory: backend
  env: [DATABASE_URL, WEBSITE_URL, BREVO_API_KEY, MAIL_FROM, GEMINI_API_KEY]

database:
  host: Neon                   # tables are created when the API starts

limitsOnFreeTiers:
  - the API sleeps after 15 minutes without visitors, and needs about a minute to wake
  - 512 MB of memory for the API and the models
  - Render blocks the usual email ports, so codes go through Brevo's web API
```

Free hosting, step by step: [docs/deploy.md](docs/deploy.md). One AWS server with a single command: [docs/deploy-aws.md](docs/deploy-aws.md).

> [!IMPORTANT]
> [The hosted website](https://retainiq1.vercel.app) can't send sign-up codes yet, so new accounts can't be confirmed there. To try everything, run RetainIQ on your own computer.

<p align="center">
  <img src="https://capsule-render.vercel.app/api?type=rect&height=2&color=0:14161F,50:6C5CE7,100:7FDBDA" alt="" width="100%" />
</p>

<!-- API -->
## `> api`

```http
POST   /api/v1/auth/signup           POST   /api/v1/auth/login            POST   /api/v1/auth/verify-email
POST   /api/v1/auth/password/forgot  POST   /api/v1/auth/password/reset   GET    /api/v1/auth/me

GET    /api/v1/dashboard/overview    GET    /api/v1/dashboard/insights    GET    /api/v1/customers
GET    /api/v1/analytics/churn       GET    /api/v1/analytics/ltv         GET    /api/v1/segments

GET    /api/v1/campaigns             POST   /api/v1/campaigns             GET    /api/v1/simulator/pools
POST   /api/v1/imports/{kind}        POST   /api/v1/models/train          GET    /api/v1/models
POST   /api/v1/assistant/messages    GET    /api/v1/reports/{id}          GET    /api/v1/health
```

[docs/security.md](docs/security.md) explains what protects the data. Every endpoint is described in [docs/api.md](docs/api.md). While the API runs, http://localhost:8000/docs lets you try them.

```bash
cd backend
pytest          # uses its own test database, so PostgreSQL must be running
```

<p align="center">
  <img src="https://capsule-render.vercel.app/api?type=rect&height=2&color=0:14161F,50:6C5CE7,100:7FDBDA" alt="" width="100%" />
</p>

<!-- Roadmap -->
## `> roadmap`

**Shipped**

| Area | What is in it |
| :--- | :--- |
| ✅ &nbsp;**Dashboard** | KPIs, trends, cohorts, forecast, customer health and saved layouts |
| ✅ &nbsp;**Models** | Leaving risk and lifetime value, trained, graded and explained |
| ✅ &nbsp;**AI Assistant** | Gemini with read-only tools, and a check on figures and names |
| ✅ &nbsp;**Your own data** | CSV import, row checks and training on your history |
| ✅ &nbsp;**Campaigns** | Audiences, holdout groups and the revenue simulator |
| ✅ &nbsp;**Accounts** | Emailed codes, two-step login, password reset and a private workspace for each company |
| ✅ &nbsp;**Look** | Slate, Midnight and Light themes, and a phone layout |

**Next**

| Area | What is planned | Waiting on |
| :--- | :--- | :--- |
| 🔜 &nbsp;**Hosted sign-up** | Email codes on the hosted website | Email setup |
| 🔜 &nbsp;**Sending** | Campaigns and offers that reach customers; today they are only recorded | An email service for customers |
| 🔜 &nbsp;**Campaign results** | Customers and revenue saved, measured against the holdout group | Outcome data |
| 🔜 &nbsp;**Teams** | Inviting people from the website | Design work |
| 🔜 &nbsp;**Passkeys** | Signing in with a fingerprint or face | Design work |

<p align="center">
  <img src="https://capsule-render.vercel.app/api?type=rect&height=2&color=0:14161F,50:6C5CE7,100:7FDBDA" alt="" width="100%" />
</p>

<!-- Repository -->
## `> repository`

<p align="center">
  <a href="https://github.com/Sumit0802-afk/retainIQ">
    <img src="https://github-readme-stats.vercel.app/api/pin/?username=Sumit0802-afk&repo=retainIQ&bg_color=14161F&title_color=FFFFFF&text_color=9AA0B4&icon_color=6C5CE7&border_color=333333&hide_border=false" alt="retainIQ repository" />
  </a>
</p>

<p align="center">
  <img src="https://capsule-render.vercel.app/api?type=rect&height=2&color=0:14161F,50:6C5CE7,100:7FDBDA" alt="" width="100%" />
</p>

<!-- Author -->
## `> author`

<p align="center">
  <a href="https://github.com/Sumit0802-afk">
    <img src="https://github.com/Sumit0802-afk.png?size=240" width="120" alt="Sumit Bhamu" />
  </a>
</p>

<h3 align="center">Sumit Bhamu</h3>

<p align="center">
  Designed and built RetainIQ: the frontend, the backend, the database and the models.
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Code-21K%2B_lines-6C5CE7?style=for-the-badge&labelColor=14161F" alt="Code: 21K+ lines" />&nbsp;
  <img src="https://img.shields.io/badge/Components-78-6C5CE7?style=for-the-badge&labelColor=14161F" alt="Components: 78" />&nbsp;
  <img src="https://img.shields.io/badge/Pages-21-6C5CE7?style=for-the-badge&labelColor=14161F" alt="Pages: 21" />
</p>

<p align="center">
  <img src="https://img.shields.io/badge/API_endpoints-63-6C5CE7?style=for-the-badge&labelColor=14161F" alt="API endpoints: 63" />&nbsp;
  <img src="https://img.shields.io/badge/Database_tables-22-6C5CE7?style=for-the-badge&labelColor=14161F" alt="Database tables: 22" />&nbsp;
  <img src="https://img.shields.io/badge/Tests-120%2B-6C5CE7?style=for-the-badge&labelColor=14161F" alt="Tests: 120+" />
</p>

<br>

<table align="center">
  <tr>
    <td width="33%" valign="top">
      <b>Dashboard</b><br>
      <sub>KPIs, charts, cohorts, forecast and saved layouts</sub>
    </td>
    <td width="33%" valign="top">
      <b>Machine learning</b><br>
      <sub>Churn and LTV models, graded against baselines</sub>
    </td>
    <td width="33%" valign="top">
      <b>AI Assistant</b><br>
      <sub>Read-only tools and a check on every answer</sub>
    </td>
  </tr>
  <tr>
    <td width="33%" valign="top">
      <b>Data import</b><br>
      <sub>CSV checks, column matching and training on your own data</sub>
    </td>
    <td width="33%" valign="top">
      <b>Accounts</b><br>
      <sub>Emailed codes, two-step login, recovery and sessions</sub>
    </td>
    <td width="33%" valign="top">
      <b>Campaigns</b><br>
      <sub>Audiences, holdout groups and the revenue simulator</sub>
    </td>
  </tr>
  <tr>
    <td width="33%" valign="top">
      <b>Database</b><br>
      <sub>22 tables, with migrations and data rules</sub>
    </td>
    <td width="33%" valign="top">
      <b>Interface</b><br>
      <sub>Three themes, a phone layout and a welcome animation</sub>
    </td>
    <td width="33%" valign="top">
      <b>Hosting</b><br>
      <sub>Vercel, Render and Neon, or one AWS server</sub>
    </td>
  </tr>
</table>

<br>

<table align="center">
  <tr>
    <td align="center" width="210">
      <sub><b>COMMITS</b></sub><br><br>
      <img src="https://img.shields.io/github/commit-activity/t/Sumit0802-afk/retainIQ?style=for-the-badge&label=&labelColor=14161F&color=6C5CE7" alt="Commits" />
    </td>
    <td align="center" width="210">
      <sub><b>LAST&nbsp;COMMIT</b></sub><br><br>
      <img src="https://img.shields.io/github/last-commit/Sumit0802-afk/retainIQ?style=for-the-badge&label=&labelColor=14161F&color=6C5CE7" alt="Last commit" />
    </td>
    <td align="center" width="210">
      <sub><b>TOP&nbsp;LANGUAGE</b></sub><br><br>
      <img src="https://img.shields.io/github/languages/top/Sumit0802-afk/retainIQ?style=for-the-badge&label=&labelColor=14161F&color=6C5CE7" alt="Top language" />
    </td>
    <td align="center" width="210">
      <sub><b>CODE&nbsp;SIZE</b></sub><br><br>
      <img src="https://img.shields.io/github/languages/code-size/Sumit0802-afk/retainIQ?style=for-the-badge&label=&labelColor=14161F&color=6C5CE7" alt="Code size" />
    </td>
  </tr>
</table>

<p align="center">
  <img src="https://capsule-render.vercel.app/api?type=rect&height=2&color=0:14161F,50:6C5CE7,100:7FDBDA" alt="" width="100%" />
</p>

<p align="center">
  <img src="https://readme-typing-svg.demolab.com?font=JetBrains+Mono&weight=600&size=22&duration=3000&pause=1200&color=6C5CE7&center=true&vCenter=true&width=700&height=45&lines=Designed+and+built+by+Sumit+Bhamu;Thanks+for+stopping+by;If+RetainIQ+is+useful+to+you%2C+leave+a+star" alt="Designed and built by Sumit Bhamu. Thanks for stopping by. If RetainIQ is useful to you, leave a star" />
</p>

<p align="center">
  <a href="https://retainiq1.vercel.app"><img src="https://img.shields.io/badge/Open_RetainIQ-6C5CE7?style=for-the-badge&logo=vercel&logoColor=white" alt="Open RetainIQ" /></a>
  <a href="https://github.com/Sumit0802-afk"><img src="https://img.shields.io/badge/Sumit_Bhamu-14161F?style=for-the-badge&logo=github&logoColor=white" alt="Sumit Bhamu on GitHub" /></a>
  <a href="https://github.com/Sumit0802-afk/retainIQ/stargazers"><img src="https://img.shields.io/github/stars/Sumit0802-afk/retainIQ?style=for-the-badge&logo=github&label=Star&labelColor=14161F&color=6C5CE7" alt="Star this repository" /></a>
</p>

<!-- Footer -->
<p align="center">
  <img src="https://capsule-render.vercel.app/api?type=waving&height=120&color=0:7FDBDA,50:6C5CE7,100:14161F&section=footer" alt="" width="100%" />
</p>
