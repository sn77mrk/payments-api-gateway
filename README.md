# payments-api-gateway

[![ci](https://github.com/sn77mrk/payments-api-gateway/actions/workflows/ci.yml/badge.svg)](https://github.com/sn77mrk/payments-api-gateway/actions/workflows/ci.yml)

A small payments service that exposes one set of business rules through two interfaces: a **REST API** (FastAPI) and a **SOAP 1.1** endpoint, backed by **SQL** (SQLAlchemy; SQLite by default, PostgreSQL through `DATABASE_URL`). It runs under **Gunicorn with Uvicorn workers** on Linux and ships with **bash** scripts, a **Jenkinsfile**, a **Dockerfile** and **Kubernetes** manifests.

It is a learning and portfolio project with synthetic data. It is not connected to any bank.

## What it does

| Interface | Endpoints |
|-----------|-----------|
| REST | `POST /api/v1/payments` (header `Idempotency-Key`), `GET /api/v1/payments/{id}`, `GET /api/v1/payments?status=`, `PATCH /api/v1/payments/{id}/status`, `GET /health`, OpenAPI at `/docs` |
| SOAP | `POST /soap/payments` with `CreatePaymentRequest` and `GetPaymentStatusRequest`, WSDL at `/soap/payments?wsdl`, SOAP faults with an error code |

Business rules (`app/rules.py`), shared by both interfaces: IBAN mod-97 check, debtor different from creditor, currency list, amount in (0, 50 000], idempotency key (same key and same payload returns the stored payment; same key and another payload is a conflict), status flow `PENDING -> BOOKED | REJECTED` only.

Other details: the SOAP XML parser has external entities and network access switched off (tested with an XXE payload); every request gets an `x-request-id` and a JSON log line; the app never trusts input in the SOAP body (errors become faults, not crashes).

## Layout

```
app/main.py      FastAPI app, REST routes, SOAP route, request logging
app/service.py   use cases (create with idempotency, change status)
app/rules.py     validation and status transitions
app/soap.py      WSDL, lxml parsing, envelopes and faults
app/db.py        SQLAlchemy model and engine factory
gunicorn.conf.py Gunicorn + UvicornWorker settings
scripts/         run_local.sh, smoke_test.sh, deploy.sh (bash)
Jenkinsfile      setup -> test -> build image -> smoke test -> deploy
k8s/             Deployment (probes, non-root, limits) and Service
tests/           27 pytest tests (rules, REST, SOAP)
```

## Run it

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt            # or: conda env create -f environment.yml
python -m pytest -q                         # 27 tests
bash scripts/run_local.sh &                 # Gunicorn + 2 Uvicorn workers on 127.0.0.1:8000
bash scripts/smoke_test.sh                  # REST create + replay, booking, SOAP status
```

With PostgreSQL: `docker compose up --build` (the API waits for the database health check).

## Results (checked on Linux)

- `pytest`: 27 passed.
- Gunicorn started 2 Uvicorn workers; `scripts/smoke_test.sh` passed: `POST` returned 201, the replay with the same key returned 200 with the same id, the status change to `BOOKED` worked, and the SOAP `GetPaymentStatus` call returned `BOOKED`.
- The GitHub Actions workflow runs the same tests and smoke test on every push.

## Limitations (honest list)

- The Dockerfile, `docker-compose.yml`, `Jenkinsfile` and Kubernetes manifests are written to the usual patterns and the YAML parses, but they were **not run** in the environment where this was built (no Docker daemon or Jenkins server there). Run `docker compose up --build` and the Jenkins pipeline once before relying on them.
- No authentication, no real payment network, no schema migrations (tables are created at start; Alembic would be the next step).
- SOAP is hand-written with lxml to keep the dependency list short; a library such as `zeep` or `spyne` would be used in a larger system.
