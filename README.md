<<<<<<< HEAD
# RetainIQ

Customer Intelligence & Retention Engine for SaaS businesses.

## Architecture
- `frontend/`: Next.js + TypeScript application
- `backend/`: FastAPI REST API
- `ml/`: synthetic data generation, feature engineering, model training and inference
- `infra/`: local development infrastructure
- `docs/`: architecture and methodology notes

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
uvicorn app.main:app --reload --port 8000
```

### 3. Frontend
```bash
cd frontend
npm install
npm run dev
```

The frontend starts with sample data. See `frontend/README.md` to connect it to the API.

### 4. ML
```bash
cd ml
python -m venv .venv
# Activate the environment, then:
pip install -r requirements.txt
python scripts/generate_synthetic_data.py --customers 100000 --seed 42
```

Generated data is synthetic and must not be represented as real customer data.
=======
# retainIQ
>>>>>>> 034492aa08a3dbb074cf0a60ce6034faaa76de11
