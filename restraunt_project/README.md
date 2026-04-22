## Restaurant Management Platform (FastAPI)

Production-style FastAPI backend with:

- JWT auth + role-based access (`admin`, `cashier`, `kitchen`)
- SQLAlchemy models (SQLite now, PostgreSQL-ready)
- Clean separation: routes → services → db/models
- Settings via `.env`, CORS enabled, basic error handling
- Static UIs: POS (`/pos`), Kitchen (`/kitchen`), Admin BI (`/admin`)

### Setup

Create and activate a virtual environment, then install dependencies:

```bash
pip install -r requirements.txt
```

Create `.env` from the example:

```bash
copy .env.example .env
```

### Run

```bash
uvicorn app.main:app --reload
```

### UIs

- POS: `http://127.0.0.1:8000/pos`
- Kitchen: `http://127.0.0.1:8000/kitchen`
- Admin (admin-only): `http://127.0.0.1:8000/admin`

### Finance config

- `TAX_RATE_PERCENT`: applied at order creation time (default `0`)

API docs:

- Swagger: `http://127.0.0.1:8000/docs`
- OpenAPI JSON: `http://127.0.0.1:8000/openapi.json`

### Bootstrap admin

On startup, if `FIRST_ADMIN_EMAIL` and `FIRST_ADMIN_PASSWORD` are set, the app will ensure an admin user exists (idempotent).
