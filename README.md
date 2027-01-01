# ShopTally (version 2)

Stock, sales and mobile money for small shops: a till that sends MoMo payment prompts, and reconciliation for money sent the old way.

Version 2 adds the redesigned till, MoMo prompts through Paystack (test mode), and error monitoring. Version 1 stays as it was at [Davinchigh/shoptally](https://github.com/Davinchigh/shoptally).

**Live demo:** [shop-tally-v2.vercel.app](https://shop-tally-v2.vercel.app) (sign in with the demo button; MoMo prompts there are simulated).

A provisions shop in Accra can take dozens of MoMo payments a day. At closing time the owner has two lists that should agree: the sales they recorded and the money that actually landed on their MoMo wallet. Checking them by hand is slow, so short payments, forgotten sales and "I've sent it" payments that never arrived slip through. ShopTally keeps the stock and sales side, reads the MoMo statement, matches every payment to a sale, and lists only what doesn't add up.

![CI](https://github.com/Davinchigh/shoptallyV2/actions/workflows/ci.yml/badge.svg)

## What it does

* **Sell:** pick items, then send the customer a MoMo prompt, record cash, or record a MoMo payment they already sent. Prices come from the server and stock is checked and reduced in the same database transaction, so a sale can never oversell.
* **Stock:** products with SKUs, opening stock, restocks and a "warn me at" level. Every change is written to a stock movement log.
* **Today:** totals by payment method and what is running low, for any day.
* **Reconcile:** upload the CSV statement. ShopTally reports what you recorded, what you received, what matched, the difference, and a plain-language list of problems.

## MoMo prompts at the till

The cashier types the customer's number and ShopTally asks [Paystack](https://paystack.com/docs/payments/payment-channels/#mobile-money) to send a payment prompt to their phone. The sale is written only when the money is confirmed, so a declined or ignored prompt sells nothing.

* The network (MTN, Telecel, AirtelTigo) is read from the number. If Paystack asks for a code (`send_otp`), the cashier types it in.
* The till asks the server every few seconds, and Paystack also calls a signed webhook. Whichever hears first writes the sale. A guarded `UPDATE ... WHERE status != 'paid'` decides the winner, so a payment can never become two sales.
* If the shelf runs out while the customer is approving, the paid sale is still recorded and the owner is told to check the count.
* Prompted sales are confirmed by Paystack and settle to the bank, so they are left out of wallet statement reconciliation.
* A failed or timed-out call to Paystack is not treated as a decline: the prompt may still have reached the phone, so the till keeps checking.
* Without a `PAYSTACK_SECRET_KEY`, and always for the public demo shop, a built-in simulator stands in: it approves after about six seconds, declines numbers ending in 000 and asks for a code on numbers ending in 111. The demo keeps no full phone numbers: a simulated prompt stores only a masked one, such as 024 xxx 0234. It is shared, so when someone walks in after it has been left alone for 30 minutes, any changes are cleared back to the sample day.
* Prompts are limited per shop (30 in 10 minutes) and, for Paystack, across all shops (100 in 10 minutes).

**Test mode only for now.** One Paystack key means every shop's takings land in one Paystack account. Before real shops use it, each shop needs its own payout (Paystack subaccounts or each shop's own keys). Also, a customer can still approve for up to 180 seconds after the till stops waiting; the webhook then records the sale, and the till should tell the cashier when that happens.

## How matching works

The matcher is a pure function in [`backend/app/services/reconcile.py`](backend/app/services/reconcile.py), so it is tested without a database.

1. **By transaction ID.** If a sale recorded the MoMo transaction ID, it is matched to that line. If the amounts differ it becomes an `amount_mismatch`, never a match.
2. **By amount and time.** Remaining sales are paired with remaining payments of exactly the same amount inside a time window (30 minutes by default). Pairs are chosen closest in time first, and each payment and each sale is used once, so two GHS 10 sales can't both claim the same GHS 10 payment.
3. **Leftovers become flags:** `missing_payment` (sold as MoMo, no money), `unrecorded_payment` (money, no sale), `duplicate_transaction` (same ID twice in the file, counted once).

Money is stored and compared as whole pesewas (integers), so totals never drift the way floats do.

The statement reader finds columns by name (for example `Transaction ID`, `TXN ID` or `Financial Transaction ID`), accepts several date formats and amounts like `GHS 1,250.50`, keeps only incoming payments and reports any line it cannot read instead of failing the whole file. Statement exports differ between networks and change over time, so treat the column list in [`statement.py`](backend/app/services/statement.py) as a starting point: it is tested against the sample in [`sample-data/`](sample-data/), not against every real export.

## How the code is split

A change to one rule should stay in one place. The full write-up is in [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

**API** (`backend/app`):

* `routers/`: HTTP only. Each handler reads the request and calls a service.
* `services/`: shop rules for auth, stock, sales, MoMo prompts, reconciliation, the demo shop and rate limits. The statement reader and the matcher stay pure functions here.
* `repositories/`: database reads and writes, including row locks and the guarded payment update.
* `models.py` and `schemas.py`: tables and request/response shapes.
* `config.py`: settings from the environment.

**Web** (`frontend/src`):

* `api/`: types, fetch helper and one function per endpoint.
* `lib/`: pesewa maths, basket helpers, demo product pictures.
* `hooks/`: screen state and API calls.
* `components/`: markup. Shared pieces in `components/ui/`, till pieces in `components/sell/`.
* `pages/`: each screen wires a hook to components.

The web app talks only to the API. Routes hand pricing, stock and payment confirmation to services.

## Stack

| Part | Choice |
| --- | --- |
| Web app | React 19, TypeScript, Vite, plain CSS with design tokens |
| API | Python 3.12, FastAPI, Pydantic, SQLAlchemy 2 |
| Database | Postgres (Neon) on the live demo; MySQL 8 in Docker Compose and CI; SQLite for quick local runs and unit tests |
| Hosting | Vercel: one project serves the API and the built web app |
| Auth | Email and password (bcrypt), JWT bearer tokens, every query scoped to the signed-in shop |
| Infra | Docker images for API and web, Docker Compose for the full stack, nginx serving the app and proxying `/api` |
| Monitoring | Sentry error reports for the API and the web app, off unless a DSN is set. No IP addresses, request bodies, local variables or database values are sent, and phone numbers are masked in anything that is |
| CI | GitHub Actions: ruff lint and format check, pytest against a real MySQL service, TypeScript check, Vitest, production build, Docker builds and a full stack smoke test |

```
Live:    browser ──> Vercel (built web app + FastAPI under /api) ──> Postgres (Neon)
Docker:  browser ──> nginx (web container) ──/api──> FastAPI (api container) ──> MySQL (db container)
```

## Run it

Whole stack with Docker:

```bash
docker compose up --build
# web  http://localhost:8080
# api  http://localhost:8000/docs  (interactive API docs)
docker compose exec api python -m app.seed   # optional demo shop
```

Without Docker:

```bash
cd backend
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt pytest httpx ruff
python -m app.seed            # demo shop on SQLite
uvicorn app.main:app --reload # http://localhost:8000/docs

cd ../frontend
npm install
npm run dev                   # http://localhost:5173, proxies /api to port 8000
```

Demo login: `demo@shoptally.app` / `demo-pass-123`. Its sales line up with the sample statement, so **Reconcile → Use the sample statement** shows every kind of flag.

Settings come from environment variables: `DATABASE_URL`, `JWT_SECRET`, `CORS_ORIGINS`, `MATCH_WINDOW_MINUTES`, `ENVIRONMENT`, `PAYSTACK_SECRET_KEY`, `PAYSTACK_WEBHOOK_SECRET` and `SENTRY_DSN` (see `backend/.env.example`). The web app reads `VITE_SENTRY_DSN` at build time. With `ENVIRONMENT=production` the API refuses to start until `JWT_SECRET` is a real random value.

## Tests

```bash
cd backend && pytest -q      # 105 tests: statement parsing, matching rules, API flows, MoMo prompts, shop isolation, abuse limits, moved service helpers
cd frontend && npm test      # money formatting and parsing, MoMo numbers
```

## API

| Method | Path | What it does |
| --- | --- | --- |
| POST | `/api/auth/register` | Create a shop, returns a token |
| POST | `/api/auth/login` | Form login, returns a token |
| GET | `/api/auth/me` | The signed-in shop |
| GET, POST | `/api/products` | List or add products |
| PATCH | `/api/products/{id}` | Change name, price or warning level |
| POST | `/api/products/{id}/restock` | Add stock |
| GET, POST | `/api/sales` | List or record sales |
| GET | `/api/reports/daily?day=YYYY-MM-DD` | Totals and low stock for a day |
| POST | `/api/reconciliation` | Upload a CSV statement, get matches and flags |
| POST | `/api/payments/momo` | Send a MoMo prompt for a basket |
| GET | `/api/payments/{reference}` | Prompt status; writes the sale once paid |
| POST | `/api/payments/{reference}/otp` | Send the code Telecel asked for |
| POST | `/api/payments/{reference}/cancel` | Stop waiting at the till |
| POST | `/api/payments/paystack/webhook` | Paystack's signed `charge.success` events |
| GET | `/api/health` | Liveness and database check |

## What I'd add next

* Alembic migrations instead of creating tables on start.
* Reading statements straight from a MoMo provider's API instead of CSV uploads.
* Per-shop payouts for MoMo prompts (Paystack subaccounts), so prompts can go live.
* Letting the owner resolve a flag (for example "personal transfer, not a sale") and keeping that history.
* Multiple staff accounts per shop with roles.

Built by [Benedict Frimpong Boateng](https://benedict-frimpong-boateng.vercel.app) with Claude Code.
