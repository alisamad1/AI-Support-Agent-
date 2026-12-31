# AI Support Agent

Full-stack e-commerce support console built with **FastAPI**, **LangChain / Gemini**, **SQLite**, and a **React + Vite** frontend. It handles order lookups, multi-turn thread memory, automated return-policy checks, human escalation tickets (`ESC-XXXX`), and step-by-step execution traces.

## Features
- **Order-aware chat (`POST /api/chat`):** Extracts order IDs (e.g., `ORD-1001`) from the current message or recent session history and grounds Gemini responses in database context.
- **Deterministic policy & escalation engine:**
  - **Return window:** 30 calendar days from delivery.
  - **Auto-refund cap:** Eligible returns up to **$150.00** qualify for instant auto-return.
  - **Human escalation:** Returns over **$150.00** automatically create an `OPEN` ticket in `store.db` and return `escalated: true` + `ticket_id`.
- **Observability & persistence:** Stores orders, escalations (`GET /api/escalations`), and per-session trace events (`GET /api/sessions/{session_id}/traces`) in SQLite.
- **Operator console (`UI/`):** Live chat, escalation queue, graph trace inspector, and backend health indicator.

## Project Structure
```text
.
├── backend/
│   ├── app/
│   │   ├── __init__.py
│   │   ├── config.py
│   │   ├── db.py
│   │   ├── main.py
│   │   ├── models.py
│   │   └── tools.py
│   └── store.db
├── UI/
│   ├── src/
│   │   ├── api.ts
│   │   ├── App.tsx
│   │   └── components/
│   ├── vite.config.ts
│   └── .env
├── tests/
│   ├── test_api.py
│   └── test_eval_suite.py
├── returns.md
├── shippings.md
├── refunds.md
├── docker-compose.yml
└── README.md