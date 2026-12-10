# TripleZero Ops

A multi-hazard incident-reporting and AI-assisted response-coordination platform, modelled on how Australian emergency services triage bushfires, floods, and other incidents.

**Status:** work in progress. I'm building this in stages and keeping a build log below, including the decisions I made and the mistakes I caught along the way. All data is simulated.

## What it does so far
- PostgreSQL schema for incidents, response units and dispatches, with integrity enforced in the database (ENUM status, CHECK on severity, foreign keys).
- FastAPI service to list, fetch and create incidents, with separate Pydantic models for input, storage and output.
- Seed script and a bulk loader that generates 100,000 realistic incidents spread around Victorian towns, with consistent timestamps and statuses.
- pytest tests covering success, 404 and 422 cases.

## Tech stack
Python, FastAPI, Pydantic, PostgreSQL, psycopg2, Faker, pytest

## Project structure
```
app/
  main.py        FastAPI routes
  models.py      Pydantic models (input, storage, output)
  db.py          Connection and parameterised queries
  seed.py        Small seed of incidents and response units
  load_data.py   Bulk loader for 100k synthetic incidents
db/
  schema.sql     Tables, ENUM type and constraints
tests/
  test_api.py    API tests
```

## Running locally
1. Create a Postgres database and run `db/schema.sql` against it.
2. Create a `.env` file in the project root:
   ```
   DB_NAME=triplezero
   DB_USER=triplezero_app
   DB_PASSWORD=your_password
   DB_HOST=localhost
   DB_PORT=5432
   ```
3. Install dependencies and start the API:
   ```bash
   pip install -r requirements.txt
   uvicorn app.main:app --reload
   ```
4. Open `http://localhost:8000/docs` for the Swagger docs.

To load the 100k synthetic incidents, run `python -m app.load_data`. Tests run with `pytest`.

## API
| Method | Endpoint | Description |
|---|---|---|
| GET | `/` | Health check |
| GET | `/incidents` | List all incidents |
| GET | `/incidents/{incident_id}` | Get one incident, 404 if it doesn't exist |
| POST | `/incidents` | Create an incident, 422 on invalid input |

## Build Log

**24/09/2026**
- Designed and implemented a 3-table relational schema in PostgreSQL: `incidents`, `response_units`, and `dispatched_units` (a junction table modelling the many-to-many relationship between incidents and response units, since one incident can involve multiple units, and one unit can respond to multiple incidents over time).
- Added a custom `incident_status` ENUM type and a `CHECK` constraint on severity (1 to 4) to enforce data integrity at the database level.
- Built matching Pydantic models (`Incident`, `ResponseUnit`, `DispatchedUnit`) with validation, including bounded severity, enum-restricted status fields, and optional/nullable fields where appropriate. Verified both valid and invalid inputs behave correctly.
- Set up a dedicated `triplezero` database and a least-privilege application role (`triplezero_app`), scoped to only the permissions the app actually needs, rather than using the Postgres superuser.
- Moved all database credentials into a `.env` file (excluded from git) and built a `psycopg2`-based connection function that reads config from environment variables. Verified a live connection.

**04/10/2026**
- Built a Faker-based seed script (`app/seed.py`) generating realistic, domain-matched incidents (bushfire/flood/hazard/other) and response units.
- Implemented parameterized `insert_incident()` and `insert_response_unit()` functions in `app/db.py`, using psycopg2 to safely write to Postgres (no raw string SQL, protects against SQL injection).
- Fixed least-privilege role permissions: `triplezero_app` needed explicit GRANTs on sequences (not just tables) to use auto-incrementing IDs.
- Seeded the database with 30 incidents and 15 response units; verified end-to-end via row counts. Week 1 complete.

**12/10/2026**
- Built the FastAPI service with `GET /`, `GET /incidents`, `GET /incidents/{incident_id}` and `POST /incidents`. Pydantic validates every request and response, and Swagger docs are generated automatically at `/docs`.
- Decision: separate models for input (`IncidentCreate`), storage (`Incident`) and output (`IncidentOut`), so callers can't set server-controlled fields like `status` and `reported_at`, and responses include the Postgres-generated `id` (returned via `INSERT ... RETURNING id`).
- Decision: `db.py` returns `None` for a missing incident, and the endpoint turns that into a 404, which keeps the database layer independent of FastAPI. Non-integer ids get a 422 from FastAPI's validation before the function runs.
- Wrapped database work in `try/finally` so connections close even when a query fails, and installed `pytest` and `httpx` ready for API tests.


**14/10/2026**
- Added pytest tests for the API covering a success, a 404 for a missing incident, and a 422 for a non-integer id and for an out-of-range severity. Confirmed by row count that a rejected POST writes nothing to the database.
- Week 2 complete: REST API with validated input and output models, auto-generated docs, and automated tests.


## Known Limitations / TODO
- `response_units.callsign` has no UNIQUE constraint yet, so the seed script can generate duplicate callsigns (e.g. two separate rows both named "CFA Truck 7"). Should add a UNIQUE constraint once the schema is revisited.
- `response_units.status` is a plain VARCHAR rather than an ENUM, unlike `incidents.status`. This is inconsistent and should be unified to an ENUM later.
- Tests run against the real `triplezero` database and assume incident 1 exists and 999 does not. There is no test for a valid `POST /incidents` yet, because it would insert real rows. Should move to a separate test database.


## Latitude and Longitude
- Moving 1 degree along latitude (North or South) covers approximately 111 km.
- Moving 1 degree along longitude (East or West) covers approximately 87.7 km around Melbourne (latitude -37.8). Longitude distance varies depending on latitude because longitude lines converge towards the poles.

### Converting kilometres into degrees
- We're generating incidents approximately 1.5 km around the centre of a selected town. Since our database stores coordinates in degrees rather than kilometres, we need to convert the distance into degrees.
- **Latitude:** `1.5 / 111 = 0.01351°`. Changing latitude by approximately 0.01351° moves us 1.5 km North or South.
- **Longitude:** `1.5 / 87.7 = 0.01710°`. Changing longitude by approximately 0.01710° moves us 1.5 km East or West around Melbourne.
- Longitude distance varies by latitude, so we use `111 * cos(latitude in radians)` to calculate the distance represented by one degree of longitude at a given location.

## Loading 100k Incidents
- `app/load_data.py` generates 100,000 synthetic incidents and inserts them in 20 batches of 5,000 using `execute_values`.
- A 200-row dry run (2 batches of 100) passed every rule check: closed incidents always have a `closed_at`, active ones never do, and nothing is reported or closed after `REFERENCE_NOW`.

### My prediction before the full load
I split the cost into three parts: a **fixed** cost paid once (starting Python, imports, connecting to Postgres), a **per-batch** cost (one insert round trip and one commit), and a **per-row** cost (`make_row()` plus Postgres storing the row).

- I estimated about 35 µs per row and 0.5 s of fixed cost.
- **200 rows:** 35 µs × 200 = 0.007 s of row work. Almost all of the run was the fixed cost, which is why it felt instant.
- **100k rows:** 500 times as many rows, so 35 µs × 100,000 = 3.5 s, plus about 0.5 s fixed.
- **Predicted load time for 100k rows: ~4 seconds.**
- **Actual:** pending the full run, I'll update this once it's measured.

What I learnt: in a small run the fixed cost hides the per-row cost. Once the row count grows, the per-row cost takes over. I first wrote the per-row cost in ms instead of µs, and that would have made the 200-row run take 7 seconds. Checking my guess against what I actually saw is what caught the mistake.
