# VarshaGrid — Pune Pilot Backend (`CivicEye` & `Monsoon Memory` Read API)

> **India-first Civic Flood Intelligence & Urban Resilience Platform** — *See the water. Understand the impact.* (Creator: **Vincent**)

Isolated FastAPI + SQLite persistence service for the **Pune (PMC / PCMC)** pilot, exposing:

- **CivicEye (`/api/v1/civiceye/*`):** Citizen flooding/waterlogging reporting, ward resolution, hardened static JPEG/PNG/WebP image sanitisation, and authority triage queue management.
- **Monsoon Memory Read API (`/api/v1/monsoon/*`):** Read-only Pune historical flood event listing (`GET /events`), privacy-filtered event detail (`GET /events/{reference_code}`), validated WGS84 GeoJSON footprints (`GET /events/{reference_code}/footprints`), and lightweight timeline projections (`GET /timeline`).
- **Health (`/api/v1/health`):** Database status, loaded PMC/PCMC ward counts, and current local-only auth mode.

> **Local / Demo MVP Security Notice:** This backend is strictly a **local demonstration MVP** bound to `127.0.0.1:8000` with CORS restricted to `localhost:5173` (`auth_mode="none-local-mvp-only"`). CivicEye authority status and assignment endpoints (`PATCH /api/v1/civiceye/complaints/{identifier}/status`) have **no authentication, no RBAC, and no rate limiting** and **must not be exposed publicly** until full auth and reverse-proxy controls are added. Monsoon Memory exposes read-only endpoints only.

---

## Runtime Ward GeoJSON Prerequisite

`backend/app/ward_lookup.py` (`WardResolver`) loads two bundled Pune boundary files from `frontend/public/data/` (configurable via `PMC_WARDS_GEOJSON` and `PCMC_WARDS_GEOJSON` in `backend/app/config.py`):

- `frontend/public/data/pune-admin-wards.geojson` (15 PMC administrative wards)
- `frontend/public/data/pcmc-electoral-wards.geojson` (66 PCMC electoral wards)

Both files are canonical copies from DataMeet Trust, Pune chapter ([`datameet/Pune_wards`](https://github.com/datameet/Pune_wards), **CC BY-SA 2.5 India**), included via narrow `.gitignore` exceptions (`*.geojson` remains ignored globally). See [../PROJECT_PROVENANCE.md](../PROJECT_PROVENANCE.md) and [../frontend/public/data/ATTRIBUTION.md](../frontend/public/data/ATTRIBUTION.md).

---

## Setup & Dependencies (`backend/.venv`)

From the repository root in Windows PowerShell:

```powershell
python -m venv backend\.venv
backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
```

*(Dependencies include FastAPI, Uvicorn, SQLAlchemy, Alembic, Pydantic, Python-Multipart, Pillow, NumPy, Shapely, PyProj, pytest, and httpx; `rasterio`, `scipy`, and `scikit-image` have been omitted from `backend/requirements.txt` because FloodVision SAR modules are excluded from this v0.1 release.)*

---

## Run Local API Server

> **Schema Prerequisite:** FastAPI does **not** call `Base.metadata.create_all()` at startup. **Alembic is the single schema authority.** For a fresh database, run `alembic upgrade head` first. For an existing pre-Alembic database, follow [Existing Database Adoption Procedure](#existing-database-adoption-procedure) below before starting the server.

From the repository root:

```powershell
backend\.venv\Scripts\alembic.exe -c backend\alembic.ini upgrade head
backend\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000 --reload
```

Or from inside `backend/` (with `.venv` activated):

```powershell
.\.venv\Scripts\alembic.exe upgrade head
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

- Health check: `http://127.0.0.1:8000/api/v1/health`
- Interactive OpenAPI docs: `http://127.0.0.1:8000/docs`

---

## Monsoon Memory Curated Historical Seed (`0002+`)

Monsoon Memory ships an idempotent CLI importer (`backend/scripts/seed_monsoon_events.py`) and curated source-of-truth dataset (`backend/seed_data/pune_historical_events.json`):

- **Events (2):**
  - `MM-PMR-2019-0001` (`4–6 August 2019 (approx.)`, `APPROXIMATE_DATE`, regional scope `PMR`, `MULTI_CAUSE`, **`PARTIALLY_VERIFIED`**).
  - `MM-PMC-2024-0001` (`25 July 2024`, `EXACT_DATE`, authority `PMC`, `MULTI_CAUSE`, **`VERIFIED`**).
- **Sources & Links:** 7 bibliographic source records (`access_restriction="COPYRIGHT_CITATION_ONLY"`, stored as metadata/paraphrased claims only without scraping or copying articles; source rows remain **`CATALOGED_UNREVIEWED`**) and 7 curated event-source links (`link_verification_status="VERIFIED"`).
- **Footprints:** **0** footprints (`has_verified_footprint=False` on both events). Verification status and analytical spatial confidence are kept strictly separate.
- **Safety rules:** Dry-run is default; writing requires `--apply --confirm APPLY-PUNE-HISTORICAL-SEED` and verifies Alembic revision `>= 0002` before opening a single atomic transaction. Conflicting existing records abort cleanly without overwriting curator edits.

```powershell
# Safe dry-run preview (default — writes nothing)
backend\.venv\Scripts\python.exe backend\scripts\seed_monsoon_events.py

# Apply seed explicitly after reviewing dry-run output
backend\.venv\Scripts\python.exe backend\scripts\seed_monsoon_events.py --apply --confirm APPLY-PUNE-HISTORICAL-SEED
```

---

## Database Migrations (Alembic)

### Architecture

- **Shared metadata (`backend/app/base.py`):** Holds `Base` and `NAMING_CONVENTION` (`ix`, `uq`, `ck`, `fk`, `pk`) without creating database engines or local directories at import time.
- **Runtime DB module (`backend/app/db.py`):** Imports `Base` from `app.base`, configures the runtime SQLAlchemy `Engine` (including `PRAGMA foreign_keys=ON` for SQLite) and `SessionLocal`, and ensures `DATA_DIR` / `UPLOAD_DIR` exist.
- **Alembic configuration (`backend/alembic.ini`, `backend/alembic/env.py`, `backend/alembic/versions/`):**
  - Revisions: `0001_initial_civiceye_schema` (CivicEye `complaints`, `complaint_status_history`) and `0002_add_monsoon_memory_schema` (Monsoon Memory `flood_events`, `event_sources`, `event_source_links`, `flood_footprints`, `event_complaint_links`, `event_revision_history`, plus dormant `environmental_stations` / `environmental_observations`).
  - Uses `%(here)s`-anchored paths so `alembic -c backend/alembic.ini ...` works from any directory.
  - Resolves target DB URL dynamically from `DATABASE_URL` (falling back to `CIVICEYE_DATA_DIR/civiceye.db`), supporting SQLite and future PostgreSQL/PostGIS URLs without hardcoded credentials.
  - Imports `app.base.Base`, `app.models`, and `app.monsoon_models` without importing `app.db`.
  - Enables `compare_type=True` (`compare_server_default=False` for ORM-side defaults) and `render_as_batch=True` for SQLite with atomic `BEGIN`/`COMMIT`/`PRAGMA foreign_key_check` safeguards.

### Common Migration Commands

Run from `backend/` (or from repository root using `-c backend\alembic.ini`):

```powershell
# Fresh database setup
.\.venv\Scripts\alembic.exe upgrade head

# Check current applied revision
.\.venv\Scripts\alembic.exe current

# Verify zero schema drift between ORM models and database
.\.venv\Scripts\alembic.exe check

# Roll back one revision or all revisions
.\.venv\Scripts\alembic.exe downgrade -1
.\.venv\Scripts\alembic.exe downgrade base
```

### Existing Database Adoption Procedure

> **CRITICAL WARNING:** **Do NOT run `alembic stamp` on an existing database until you have verified full schema parity.** Stamping blindly records a revision in `alembic_version` without running DDL; if tables, columns, indexes, or foreign keys differ from the baseline migration, future upgrades and downgrades can corrupt data or fail mid-migration.

To adopt an existing pre-Alembic `backend/data/civiceye.db` safely without losing records:

1. **Stop the backend:** Ensure no `uvicorn` or worker process has the SQLite database open.
2. **Create a verified backup using SQLite's online backup API:**
   ```powershell
   backend\.venv\Scripts\python.exe -c "import sqlite3; src=sqlite3.connect('backend/data/civiceye.db'); dst=sqlite3.connect('backend/data/civiceye.db-pre_alembic.bak'); src.backup(dst); dst.close(); src.close()"
   ```
3. **Confirm `alembic_version` does not already exist:**
   ```powershell
   backend\.venv\Scripts\python.exe -c "import sqlite3; c=sqlite3.connect('file:backend/data/civiceye.db?mode=ro', uri=True); print(c.execute(\"SELECT name FROM sqlite_master WHERE type='table' ORDER BY name\").fetchall())"
   ```
   Only `complaints` and `complaint_status_history` should be present.
4. **Verify full schema parity** against `alembic/versions/0001_initial_civiceye_schema.py` (15 columns on `complaints`, 7 columns on `complaint_status_history`, all 7 indexes, `ON DELETE CASCADE` FK).
5. **Stamp `0001` only after parity is verified:**
   ```powershell
   backend\.venv\Scripts\alembic.exe -c backend\alembic.ini stamp 0001
   ```
6. **Upgrade to `head` (`0002`) and check parity:**
   ```powershell
   backend\.venv\Scripts\alembic.exe -c backend\alembic.ini upgrade head
   backend\.venv\Scripts\alembic.exe -c backend\alembic.ini current
   backend\.venv\Scripts\alembic.exe -c backend\alembic.ini check
   ```

### Backup & Recovery Precautions

- Always back up SQLite files with `sqlite3.Connection.backup()` before running `upgrade` or `downgrade`.
- Test new migrations on isolated `tmp_path` databases before applying them to persistent local data.
- If a migration fails mid-run, stop the backend and restore from the verified `.bak` file via `sqlite3.Connection.backup()`.

---

## Run Tests

```powershell
# Non-HTTP Monsoon Memory unit, model, migration, validation, service & seed tests
backend\.venv\Scripts\python.exe -m pytest backend\tests\test_monsoon_models.py backend\tests\test_monsoon_migrations.py backend\tests\test_monsoon_validation.py backend\tests\test_monsoon_service.py backend\tests\test_monsoon_seed.py -v

# FastAPI TestClient suites (requires environment allowing 127.0.0.1 loopback socketpair for Python ProactorEventLoop)
backend\.venv\Scripts\python.exe -m pytest backend\tests\test_monsoon_api.py backend\tests\test_civiceye_api.py backend\tests\test_image_upload_security.py -v
```

All tests use isolated temporary SQLite databases and upload directories (`tmp_path`), leaving `backend/data/civiceye.db` and `backend/uploads/` untouched.

---

## Image Upload Security & Sanitisation

CivicEye complaint attachments (`POST /api/v1/civiceye/complaints`) are handled by `backend/app/image_sanitiser.py`, configured from `SUPPORTED_IMAGE_FORMATS` in `backend/app/config.py`:

- **Supported formats:** Static **JPEG** (`.jpg`), **PNG** (`.png`), and **WebP** (`.webp`) only (animated APNG/WebP rejected with `400`).
- **Incoming size cap:** Maximum **5 MB** (`5 * 1024 * 1024` bytes), streamed in `64 KB` chunks (`413` early rejection).
- **Decoded bounds:** Maximum **25 megapixels** (`25,000,000` pixels) and **10,000 px** per dimension, checked before pixel decoding; catches `DecompressionBombError` cleanly without mutating process-global state.
- **Transparency & metadata stripping:** Preserves PNG `tRNS` colour-key/palette transparency and alpha channels before discarding `.info`, EXIF/GPS, XMP, IPTC, ICC profiles, and PNG text/metadata chunks; composites alpha onto white for JPEG output and applies EXIF orientation in place.
- **Atomic storage & route concurrency:** Writes UUID filenames (`<hex>.jpg|png|webp`) via `fsync` + `os.link` (with exclusive-create fallback), cleans up on DB rollback, serves files with `X-Content-Type-Options: nosniff`, and executes `create_complaint` as a synchronous `def` FastAPI handler in the threadpool.

> Note: These controls harden upload parsing and storage in the local MVP, but passing tests alone does not make the service production-ready or production-secure.

---

## PostgreSQL / PostGIS Migration Notes

- Override `DATABASE_URL` with a `postgresql+psycopg://...` connection string when ready to move beyond SQLite.
- `complaints` stores explicit WGS84 `latitude` and `longitude` floats alongside resolved `jurisdiction`/`ward_name`; migrating to PostGIS supports adding a spatial `Geometry('POINT', srid=4326)` column and `GIST` index.
