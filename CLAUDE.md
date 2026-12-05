# ShopTally V2: notes for AI coding assistants

## Stack (decided)
- API: Python 3.12, FastAPI, SQLAlchemy 2, Pydantic settings (backend/app). Tables are created with `create_all`; there are no migrations yet, so add new tables rather than new columns on existing ones.
- Web: React 19, TypeScript, Vite, plain CSS with tokens (frontend/src). No UI library.
- Database: MySQL in Docker and CI, Postgres (Neon) on Vercel, SQLite for quick local runs and tests.
- Payments: Paystack Charge API for MoMo prompts (backend/app/services/momo.py). The demo shop and any install without `PAYSTACK_SECRET_KEY` use the built-in simulator.
- Monitoring: Sentry, off unless `SENTRY_DSN` / `VITE_SENTRY_DSN` are set (backend/app/monitoring.py, frontend/src/instrument.ts).
- Deploy: Vercel, one project: api/index.py serves the API and the built web app.

## Rules
- Money is in pesewas (integers). Prices always come from the server.
- A MoMo-prompted sale is written only after the payment is confirmed, exactly once (guarded update on `payments.status`). Prompted sales are left out of wallet reconciliation.
- Test mode only: one Paystack key would send every shop's money to one account. No live keys until per-shop payouts exist.
- Never send customers' phone numbers anywhere except Paystack: no logs, no Sentry (bodies, locals and DB values are off; numbers are masked).
- Secrets live in `backend/.env` (git-ignored). `backend/.env.example` is the public template: keep values empty.
- Check current official docs (Paystack, Sentry) before changing an integration.
- Run the checks below and a code review before every push.

## Run and test
- API: `cd backend && pip install -r requirements.txt pytest httpx ruff && uvicorn app.main:app --reload`
- Web: `cd frontend && npm install && npm run dev`
- Checks: `cd backend && pytest -q && ruff check . && ruff format --check .`, then `cd frontend && npm run typecheck && npm test && npm run build`
