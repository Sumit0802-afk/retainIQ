# RetainIQ

Customer Intelligence & Retention Engine for SaaS businesses.

## Architecture
- `frontend/`: Next.js + TypeScript application
- `backend/`: FastAPI REST API
- `ml/`: synthetic data generation, feature engineering, model training and inference
- `infra/`: local development infrastructure
- `docs/`: architecture and methodology notes

## Start it on Windows

After the setup below is done once, double-click `Start RetainIQ.bat`. It starts the database, the API and the website, then opens the browser.

## Initial setup

### 1. Start PostgreSQL
```bash
docker compose -f infra/docker-compose.yml up -d
```

The database uses port 15432 on your computer, so it doesn't clash with a PostgreSQL that is already installed.

### 2. Backend
```bash
cd backend
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
# Windows: copy .env.example .env
# macOS/Linux: cp .env.example .env
alembic upgrade head       # create the tables
python -m scripts.seed     # load 2,000 synthetic customers
python -m scripts.create_user demo@retainiq.example --name "Demo User"   # asks you to choose a password
uvicorn app.main:app --reload --reload-include .env --port 8000
```

API docs: http://localhost:8000/docs. The endpoints are described in `docs/api.md`.

### 3. Frontend
```bash
cd frontend
npm install
npm run dev
```

The frontend starts with sample data. To show the database instead, create `frontend/.env.local` with these two lines, then restart `npm run dev` while the API is running. You then sign in with the user you created, or create an account on the login page. Until email is set up, the codes appear in the API's window. `docs/api.md` lists the settings for email, Google, GitHub and text messages:

```
NEXT_PUBLIC_API_URL=http://localhost:8000/api/v1
NEXT_PUBLIC_DATA_SOURCE=api
```

### Add your own customers

Create an account on the login page, then open **Import data** and add your CSV files. Each file has a sample to download and try. `docs/api.md` explains the columns.

### Put it online

`docs/deploy-aws.md` has the steps for AWS, and `docs/deploy.md` for free hosting without it.

### 4. ML
```bash
cd ml
python -m venv .venv
# Activate the environment, then:
pip install -r requirements.txt
python scripts/generate_synthetic_data.py --customers 100000 --seed 42
```

Generated data is synthetic and must not be represented as real customer data.
