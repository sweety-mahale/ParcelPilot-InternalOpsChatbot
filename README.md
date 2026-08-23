# ParcelPilot Internal Ops AI Agent

AI-powered internal operations assistant for ParcelPilot support staff.

## System Architecture

```mermaid
graph TD
    subgraph Frontend [React SPA - Vercel]
        UI[User Interface Dashboard]
        Auth[Auth Provider & LocalStorage]
        Chat[Chat Window SSE Stream]
    end

    subgraph Backend [FastAPI / LangGraph - Render]
        Route[API Router & JWT Middleware]
        Agent[LangGraph Agent Orchestrator]
        Model[Gemini Flash]
        
        subgraph ToolLayer [Granular RBAC Tool Layer]
            DataTool[Data Lookup Tool]
            DocTool[Document Search Tool]
            ActionTool[Perform Action Tool]
        end
        
        Gate[Action Interruption Gate]
    end

    subgraph Database [PostgreSQL - Supabase]
        Tables[(Structured Tables: accounts, orders, tickets, logs)]
        Vectors[(Vector Index: doc_chunks - pgvector)]
    end

    %% Flow lines
    UI -->|1. User Prompt + JWT| Route
    Route -->|2. Authorize & Extract Role| Agent
    Agent -->|3. Get Next Step| Model
    Model -->|4. Tool Call Request| Agent
    
    Agent -->|5a. Invoke with Role| DataTool
    Agent -->|5b. Invoke with Role| DocTool
    Agent -->|5c. Preview/Execute| ActionTool
    
    DataTool -->|Verify RBAC & Query| Tables
    DocTool -->|Verify RBAC & Cosine Match| Vectors
    ActionTool -->|Verify RBAC & Record Action| Tables
    
    ActionTool -->|If State Change & Unconfirmed| Gate
    Gate -->|6. Action Preview Event| UI
    UI -->|7. POST /confirm + confirmed=True| Route
    
    Model -->|8. Final Answer Stream| Chat
```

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
Use Supabase or Neon (free tier) — enable the `pgvector` extension in the dashboard.
Copy the connection string.

### 2. Backend
```bash
cd backend
python -m venv myenv
myenv\Scripts\activate.bat  # For Windows (or: source myenv/bin/activate for macOS/Linux)
pip install -r requirements.txt
cp .env.example .env
# Edit .env: set DATABASE_URL, GOOGLE_API_KEY, SECRET_KEY, DATA_DIR=../data

alembic upgrade head
python -m ingestion.run_ingestion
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

| User | Email | Password | Role / Permissions |
| :--- | :--- | :--- | :--- |
| **Rohit** | `rohit@parcelpilot.com` | `rohit123` | `support_agent` (Can read all data & execute escalations only) |
| **Maya** | `maya@parcelpilot.com` | `maya123` | `operations` (Full read/write action capabilities) |
| **Admin** | `admin@parcelpilot.com` | `admin123` | `admin` (Full read/write administrator access) |

---

## Submission & Notes
For the detailed architectural writeups, product decisions, and implementation trade-offs, refer to the submission notes:
* **[SUBMISSION.md](file:///d:/ParcelPilot-CalQuity_Assessment/parcelpilot/SUBMISSION.md)**

## API Docs
Once backend is running: http://localhost:8000/docs

## Key Features
- 🤖 LangGraph agent with tool calling (search docs, query data, execute actions)
- 🔍 pgvector RAG with source reliability ranking
- ⚠️ Explicit deprecated/historical source flagging
- 🔒 Granular Tool-Layer RBAC checks matching user roles
- ✅ Confirmation gate before any state-changing action
- 📊 Proactive issue detection (SLA breaches, security incidents, patterns)
- 📡 Server-Sent Events streaming with transitioning tool trace
- 🔑 Session persistence & unauthorized (401) logout event catch

