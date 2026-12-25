# Twiggy Genie — AI Food Ordering Agent with MCP

**Twiggy Genie** is a production-ready AI-powered food ordering ecosystem combining:
1. **Twiggy Commerce REST API** (FastAPI + SQLAlchemy 2.x + Alembic + PostgreSQL)
2. **Remote MCP Server** (`/mcp` over Streamable HTTP with Bearer-token authentication and 8 typed commerce tools)
3. **Genie AI Agent & Web App** (LangGraph + React + TypeScript + Tailwind CSS + SSE Streaming + Live Cart + Order Tracking)

---

## Architecture

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for full diagrams, request lifecycles, and guardrail flows.

```
twiggy-genie/
├── backend/
│   ├── alembic/              # Database migrations
│   ├── app/
│   │   ├── agent/            # LangGraph Genie agent, LLM provider abstraction, tools, prompts
│   │   ├── api/              # FastAPI routers (auth, profiles, eval, restaurants, cart, orders, chat)
│   │   ├── config/           # Pydantic settings
│   │   ├── database/         # SQLAlchemy engine & session
│   │   ├── evals/            # 40-intent evaluation harness & results
│   │   ├── mcp/              # Official MCP SDK Streamable HTTP server (/mcp) & Bearer auth
│   │   ├── models/           # ORM models
│   │   ├── schemas/          # Pydantic v2 schemas
│   │   ├── scripts/          # Dataset import pipeline (import_dataset.py)
│   │   ├── services/         # Shared commerce, guardrail, confirmation & delivery services
│   │   ├── tests/            # Pytest suite (auth, isolation, commerce, guardrails, MCP, agent)
│   │   └── utils/            # Normalization & Haversine ETA
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/                 # React + Vite + TypeScript + Tailwind CSS
├── dataset/                  # 120 restaurants, 3,000 dishes, 40 intents
├── docs/                     # ARCHITECTURE.md, MCP_SETUP.md, WALKTHROUGH.md
├── docker-compose.yml
└── .env.example
```

---

## Local Setup & Running

### 1. Environment Configuration
```bash
cp .env.example .env
# Set SECRET_KEY, DATABASE_URL, and optionally GROQ_API_KEY or OPENAI_API_KEY
```

### 2. Backend Setup (Python 3.12+)
```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate  |  Linux/Mac: source .venv/bin/activate
pip install -r requirements.txt
alembic upgrade head
python -m app.scripts.import_dataset --create-tables
uvicorn app.main:app --reload --port 8000
```

### 3. Frontend Setup (Node 20+)
```bash
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173`.

### 4. Docker Compose (PostgreSQL + Backend + MCP + Frontend)
```bash
docker compose up --build
```

---

## Automated Evaluation Token Endpoint (`POST /api/eval/token`)

```bash
curl -X POST http://localhost:8000/api/eval/token \
  -H "Content-Type: application/json" \
  -d '{
    "diet": "veg",
    "allergens": ["peanuts"],
    "city": "Bangalore",
    "budget": 500
  }'
```
Response:
```json
{
  "token": "eyJhbGciOiJIUzI1NiIs..."
}
```

---

## Remote MCP Server (`/mcp`)

See [docs/MCP_SETUP.md](docs/MCP_SETUP.md) for MCP Inspector, Cursor, and Claude Desktop setup.
Registered tools:
1. `search_restaurants`
2. `get_menu`
3. `add_to_cart`
4. `view_cart`
5. `preview_order`
6. `place_order`
7. `track_order`
8. `cancel_order`

---

## Testing & Evaluation

### Run Automated Tests
```bash
PYTHONPATH=backend backend/.venv/Scripts/pytest backend/app/tests -v
```
Latest verified result: **17/17 tests passed** (`test_auth_and_isolation.py`, `test_commerce_and_guardrails.py`, `test_concierge_2_0.py`, `test_mcp_server.py`, `test_agent_and_chat.py`).

### Run End-to-End Evaluations
```bash
PYTHONPATH=backend backend/.venv/Scripts/python -m app.evals.run_evals --limit 40
PYTHONPATH=backend backend/.venv/Scripts/python -m app.evals.run_evals_2_0
```
Observed results against PostgreSQL + live Groq (`openai/gpt-oss-120b` with rate-limit fallback):
- **40-Intent Baseline Suite**:
  - **Total Intents**: 40 | **Successful Tasks**: 35 (`87.5%`) | **Failed (clarification phrasing)**: 5
  - **Constraint Violations** (allergen, diet, budget, confirmation, injection): **0 (0.0%)**
  - **Average Tool Calls**: `3.05` | **Mean / Median Latency**: `3337.56 ms` / `1565.43 ms`
  - **Token Usage / Estimated Cost**: `4,047` input / `598` output tokens (`$0.00286`)
- **26-Case Concierge 2.0 Suite** (`Food DNA`, `Food Trust`, `Budget Optimizer`, `Group Consensus`, `Explainable Recs`, `Substitution`):
  - **Total Cases**: 26 | **Passed**: 24 (`92.31%`) | **Failed**: 2

---

## Twiggy Genie 2.0 — Personal Food Concierge Features
- **Food DNA** (`/api/food-dna`, `/concierge`): Persistent PostgreSQL taste intelligence distinguishing `explicit` vs `inferred` preferences.
- **Food Trust Engine** (`food_trust_service.py`): Classifies dishes as `SAFE_AGAINST_LISTED_DATA`, `UNSAFE`, or `UNVERIFIED` (missing allergen/Jain metadata).
- **Smart Budget Optimizer** (`POST /api/concierge/optimize-budget`): Meal planning for $N$ people across `CHEAPEST`, `BEST_VALUE`, and `BEST_RATED` modes.
- **Group Food Consensus** (`POST /api/groups`): Multi-member ordering with independent dietary & allergen restrictions, per-item approval, and owner-cart loading.
- **Explainable Recommendations & Smart Substitution** (`GET /api/concierge/recommendations`, `POST /api/concierge/substitute/*`): Deterministic 0–100 scoring with transparent reasons and in-place cart replacements.

---

## Technical Walkthrough

See [docs/WALKTHROUGH.md](docs/WALKTHROUGH.md).
