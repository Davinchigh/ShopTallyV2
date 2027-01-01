# ShopTally architecture

This note describes how the code is split, what each layer owns, and why. The aim is that a change to one rule (for example how a MoMo prompt is confirmed) stays in one place and does not ripple through the screens or the HTTP handlers.

## The picture

```
Browser
  pages and presentational components
    hooks (screen state and API calls)
      API client
        |
        v
FastAPI routes
  services (sales, stock, payments, reconciliation, auth)
    repositories (database reads and writes)
      models (tables)
        |
        v
PostgreSQL / MySQL / SQLite
```

The web app never talks to the database. Routes never contain pricing, stock, matching or payment rules. Services never build HTTP responses. Repositories never decide whether a sale is allowed.

## Backend (`backend/app`)

### Config (`config.py`)

Reads environment variables: database URL, JWT secret, CORS, match window, Paystack keys, Sentry DSN. It also names the shared demo shop. Nothing else reads `os.environ` for app settings, except the few places that must know they are running on Vercel (connection pooling, client address).

Why: secrets and deployment differences stay in one file, so a missing key is obvious.

### Database (`db.py`)

Creates the SQLAlchemy engine and hands out sessions. Phone numbers and other values are hidden in database error messages.

Why: pooling and driver quirks (SQLite, MySQL, serverless Postgres) should not leak into business code.

### Models (`models.py`)

The tables: shops, products, sales, sale items, stock movements, MoMo payments, and counted login attempts. Money is stored as whole pesewas (integers) so totals never drift the way floats do.

Why: the shape of stored data is a separate concern from the rules that change it.

### Schemas (`schemas.py`)

Pydantic shapes for requests and responses. They validate input (email, quantities, back-filled sale dates) and describe what the API returns. They do not load rows or apply shop rules.

Why: a bad request is rejected before any service runs, and the JSON contract stays visible in one place.

### Repositories (`repositories/`)

Each module talks to one group of tables:

- `shops.py`: find or create a shop by email
- `products.py`: list, lock and update products; write stock movements
- `sales.py`: insert a sale, list sales for a shop or a day
- `payments.py`: insert a prompt, look it up, guarded status updates
- `attempts.py`: count login and sign-up tries

Repositories take a session and return model objects. They do not raise HTTP errors and they do not price a basket.

Why: SQL and locking (`SELECT ... FOR UPDATE`, the guarded `UPDATE ... WHERE status != 'paid'`) are easy to get wrong. Keeping them together means a service can read as a sequence of shop rules.

### Services (`services/`)

Business logic, one module per job:

- `auth.py`: register, login, demo restore on walk-in
- `products.py`: add, edit and restock; low-stock flag
- `sales.py`: lock stock, price from the catalogue, write the sale and the stock log, daily totals
- `payments.py`: send a MoMo prompt, poll, OTP, cancel, webhook, write the sale once
- `reconciliation.py`: read an uploaded statement and match it to wallet MoMo sales
- `momo.py`: Ghana phone numbers, Paystack, the simulator, webhook signatures
- `statement.py`: parse a CSV statement into credit rows
- `reconcile.py`: pure matcher (no database)
- `demo.py`: put the shared demo shop back to the sample day
- `throttle.py`: login and sign-up limits counted in the database

A prompted sale is written only after the payment is confirmed, and only once. The payment service asks the repository to flip `payments.status` to paid with a guarded update. The caller that wins writes the sale. The webhook and the till poll can arrive together; the loser sees that the row is already paid and stops.

Prompted sales settle to the bank, so reconciliation leaves them out of wallet matching.

Why: these are the rules a shop owner cares about. They can be tested without HTTP, and a route change cannot accidentally skip a stock check.

### Domain errors (`errors.py`)

Services raise small errors such as "not found" or "not enough stock". Routes turn those into HTTP status codes and messages. The messages stay the same as before.

Why: a service should not import FastAPI just to say a product is missing.

### Routes (`routers/`)

Thin handlers. Each one reads the request, calls a service, and returns the schema. Auth, file size limits that are purely HTTP, and webhook signature checks that need the raw body stay at this edge when they are about the request itself. The payment route still verifies the Paystack signature before handing the body to the service, because that check is about trusting the caller.

Why: a reader can see every URL in the routers and every rule in the services.

### Other backend files

- `security.py`: password hashing, JWT, the signed-in shop
- `monitoring.py`: Sentry, with phone numbers masked
- `web.py`: cache headers when one process serves the built web app
- `seed.py`: create the demo shop
- `main.py`: wire the app, CORS, routers, health check

## Frontend (`frontend/src`)

### API client (`api/`)

- `types.ts`: TypeScript shapes that match the API JSON
- `client.ts`: fetch, bearer token, error messages
- `index.ts`: one function per endpoint (`login`, `sell`, `prompt`, ...)

Why: screens should not know URLs, headers or how a 401 clears the token.

### Domain helpers (`lib/`)

- `money.ts`: pesewa formatting and parsing. The UI never uses floats for money.
- `sale.ts`: basket quantities, likely cash notes, receipts, Ghana MoMo numbers
- `catalogue.ts`: demo product pictures and categories

These are pure functions, so they are tested without a browser.

### Hooks (`hooks/`)

Screen state and side effects: load products, poll a MoMo prompt, keep a half-finished basket, pick a day on Today, upload a statement. A hook may call the API client. It does not render markup.

Why: Sell used to mix basket rules, prompt polling, cash change and layout in one file. The hook holds the till state; the components only show it.

### Presentational components (`components/`)

Markup and local UI behaviour (sheets, the sliding thumb, product tiles, the waiting panel). They receive data and callbacks. They do not call `fetch`.

Shared pieces live in `components/ui/`. Screen-specific pieces live next to the screen they belong to (`components/sell/`, `components/stock/`, and so on).

### Pages (`pages/`)

Each page wires a hook to components. `App.tsx` owns sign-in, the hash route and the tab bar.

### Other frontend files

- `instrument.ts`: Sentry in the browser, off unless a DSN is set
- `main.tsx`: mount the app

## What did not change

URLs, JSON fields, status codes, pesewa maths, payment idempotency, shop isolation, demo restore, and the CI checks are the same. This split is about where the code lives, not what the shop sees.
