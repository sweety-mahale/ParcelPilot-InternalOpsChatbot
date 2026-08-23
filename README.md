# ParcelPilot Internal Ops AI Agent

AI-powered internal operations assistant for ParcelPilot support staff.

## Stack
- **Backend**: FastAPI + LangGraph + Gemini 2.0 Flash + pgvector (PostgreSQL)
- **Frontend**: React 18 + Vite + TypeScript + Tailwind CSS
- **DB**: PostgreSQL with pgvector extension (Supabase/Neon)
- **Migrations**: Alembic

## Prerequisites
- Python 3.12+
- Node 18+
- PostgreSQL with pgvector (or Docker)
- Google Gemini API key (free at https://aistudio.google.com)

---

## Option A: Run with Docker (Recommended)

```bash
cd backend
cp .env.example .env
# Edit .env: set GOOGLE_API_KEY

docker compose up --build
```

Frontend:
```bash
cd frontend
cp .env.example .env   # set VITE_API_URL=http://localhost:8000
npm install && npm run dev
```

Visit: http://localhost:5173

---

## Option B: Run without Docker

### 1. Database setup
Use Supabase or Neon (free tier) — enable the pgvector extension in the dashboard.
Copy the connection string.

### 2. Backend
```bash
cd backend
pip install -r requirements.txt
cp .env.example .env
# Edit .env: set DATABASE_URL, GOOGLE_API_KEY, SECRET_KEY, DATA_DIR=../data

alembic upgrade head
python -m ingestion.run_ingestion
myenv\Scripts\activate.bat
uvicorn main:app --reload --port 8000
```

### 3. Frontend
```bash
cd frontend
npm install
# Edit .env: VITE_API_URL=http://localhost:8000
npm run dev
```

---

## Demo Credentials

| Email | Password | Role |
|-------|----------|------|
| ops@parcelpilot.com | ops123 | ops_staff |
| admin@parcelpilot.com | admin123 | admin |
| rohit@parcelpilot.com | rohit123 | ops_staff |
| maya@parcelpilot.com | maya123 | ops_staff |

---

## API Docs
Once backend is running: http://localhost:8000/docs

## Key Features
- 🤖 LangGraph agent with tool calling (search docs, query data, execute actions)
- 🔍 pgvector RAG with source reliability ranking
- ⚠️ Explicit deprecated/historical source flagging
- ✅ Confirmation gate before any state-changing action
- 📊 Proactive issue detection (SLA breaches, security incidents, patterns)
- 🔒 JWT auth enforced at route + tool layer
- 📡 Server-Sent Events streaming with live tool trace
