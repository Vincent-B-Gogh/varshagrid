# VarshaGrid

> **India-first Civic Flood Intelligence & Urban Resilience Platform**
>
> **See the water. Understand the impact.** · Creator attribution: **Vincent**

VarshaGrid is a civic flood-intelligence and urban resilience workspace focused on **Pune, Maharashtra** across the **Pune Municipal Corporation (PMC)** and **Pimpri-Chinchwad Municipal Corporation (PCMC)**. It brings together municipal ward reference boundaries, live OpenStreetMap infrastructure context, hardened citizen waterlogging reporting (**CivicEye**), and a provenance-strict historical flood registry (**Monsoon Memory**) inside one MapLibre GL Command Centre.

> **Local / Demo MVP Notice:** VarshaGrid v0.1 is a local development and demonstration MVP (`127.0.0.1:8000` + `localhost:5173`), **not** a production deployment. Authority triage endpoints currently lack authentication and RBAC, and external map/infrastructure feeds depend on best-effort public services.

---

## Screenshots

### Command Centre
Pune geospatial workspace with PMC/PCMC boundaries, infrastructure context and historical event timeline.

![VarshaGrid Command Centre](docs/screenshots/command-centre.png)

### Monsoon Memory
Historical Pune flood registry with documentary evidence, temporal records and verification status.

![VarshaGrid Monsoon Memory](docs/screenshots/monsoon-memory.png)

### CivicEye
Citizen reporting and complaint-management interface.

![VarshaGrid CivicEye](docs/screenshots/civiceye.png)

---

## Implemented vs. Planned Capabilities (v0.1)

| Module | Status in v0.1 | What Actually Works / Scope |
| :--- | :--- | :--- |
| **Command Centre** (`frontend/`) | **Implemented (Local MVP)** | MapLibre GL map centered on Pune (`PMC` 15 admin wards, `PCMC` 66 electoral wards), live OSM Overpass infrastructure (when reachable), local GeoJSON polygon inspection (`Layer Manager -> Load Local GeoJSON`), CivicEye layer & inspector, and Monsoon Memory timeline + `Event` inspector + `Current Baseline` reset. |
| **CivicEye** (`backend/app/routers/civiceye.py`, `image_sanitiser.py`) | **Implemented (Local MVP)** | Citizen hazard reporting (`POST /api/v1/civiceye/complaints`), spatial ward lookup (`WardResolver`), hardened static JPEG/PNG/WebP image sanitisation (EXIF/GPS stripping, `tRNS` transparency preservation, 5 MB / 25 MP / 10,000 px bounds, atomic UUID file writes), and queue triage (`GET`/`PATCH`). **No authentication or RBAC yet.** |
| **Monsoon Memory** (`backend/app/routers/monsoon.py`, `services/`, `MonsoonMemoryView.tsx`) | **Implemented (Read-Only Pune MVP)** | Read-only Pune historical API (`/api/v1/monsoon/events`, `/events/{reference_code}`, `/events/{reference_code}/footprints`, `/timeline`), standalone Monsoon Memory explorer + Command Centre timeline integration, two curated Pune historical flood records (2019 & 2024), and an idempotent dry-run-first seed importer (`backend/scripts/seed_monsoon_events.py`). |
| **FloodVision** | **Planned / Deferred** | Satellite SAR detection UI and automated job execution are **not** implemented in v0.1. Inherited FloodLens SAR code present during earlier development is **excluded from the public v0.1 snapshot** pending unresolved upstream licensing (see [FloodVision Provenance & Public Snapshot Scope](#floodvision-provenance--public-snapshot-scope)). |
| **CityPulse** | **Planned** | Road-network accessibility & critical-facility cut-off modeling is not yet implemented (`PlannedModuleView`). |
| **ResponseIQ** | **Planned** | Municipal dispatch playbooks and pump/shelter coordination workflows are not yet implemented (`PlannedModuleView`). |
| **Scenario Lab** | **Planned** | Reservoir-release and extreme rainfall stress-test simulations are not yet implemented (`PlannedModuleView`). |

---

## Monsoon Memory Curated Evidence Model

VarshaGrid v0.1 enforces strict provenance hygiene in the Monsoon Memory registry:

- **Read-only public API:** Exposes `GET /api/v1/monsoon/timeline`, `/events`, `/events/{reference_code}`, and `/events/{reference_code}/footprints` scoped strictly to non-simulated, non-rejected Pune records (`city_name='Pune'`). Restricted/internal curator details, revision snapshots, and citizen PII are omitted.
- **Curated initial dataset (`backend/seed_data/pune_historical_events.json`):**
  1. **`MM-PMR-2019-0001`** (`4–6 August 2019 (approx.)`, `APPROXIMATE_DATE`, regional scope `PMR`, hazard `MULTI_CAUSE`): **`PARTIALLY_VERIFIED`** — supported by 3 contemporary secondary reporting citations (`The Indian Express`).
  2. **`MM-PMC-2024-0001`** (`25 July 2024`, `EXACT_DATE`, authority scope `PMC`, hazard `MULTI_CAUSE`): **`VERIFIED`** — reviewed across official IMD reporting (`Monsoon 2024: A Report` Chapter 6 Section 6.7 and 25 July 2024 press release) plus 2 corroborating news reports.
- **7 source records & 7 verified links:** Every source is recorded with `access_restriction="COPYRIGHT_CITATION_ONLY"` (bibliographic metadata and paraphrased claims only; no copied article text and no automated URL fetching). All 7 event-source citation links are `VERIFIED`, while the underlying source catalog rows remain **`CATALOGED_UNREVIEWED`**.
- **Zero verified historical footprints:** Neither initial Pune event currently has a verified flood polygon (`0` footprints in DB). The map and Event Inspector state this honestly instead of fabricating circles, buffers, or ward fills.
- **Verification status vs. analytical confidence:** Event/footprint `verification_status` (`VERIFIED`, `PARTIALLY_VERIFIED`, `PENDING_VERIFICATION`, `APPROXIMATE_REFERENCE`, `DISPUTED`) is stored and displayed separately from spatial `confidence_tier` (`HIGH`, `MODERATE`, `LOW`, `UNKNOWN`) and source `reliability_tier`.

---

## CivicEye Reporting & Security Disclosure

- **Workflow:** Citizens submit a category, description, severity, map coordinates, and optional static image (`JPEG`, `PNG`, `WebP`) via `ReportIssueDrawer` -> `POST /api/v1/civiceye/complaints`. Coordinates resolve to PMC/PCMC wards using `WardResolver` (`backend/app/ward_lookup.py`).
- **Image sanitisation (`backend/app/image_sanitiser.py`):** Rejects animated images and oversized streams (`> 5 MB`), checks pixel/dimension caps (`<= 25 MP`, `<= 10,000 px`), normalizes EXIF orientation and PNG `tRNS` transparency, strips EXIF/GPS/XMP/IPTC/ICC metadata before re-encoding, and writes UUID attachments atomically.
- **Important security limitation:** Authority triage endpoints (`PATCH /api/v1/civiceye/complaints/{identifier}/status`) currently have **no authentication, no RBAC, and no rate limiting** (`auth_mode="none-local-mvp-only"`). Keep the backend bound to `127.0.0.1` for local demonstration only; do **not** expose it publicly without reverse-proxy limits and proper authentication.

---

## FloodVision Provenance & Public Snapshot Scope

- **Inherited FloodLens exclusion:** Earlier commits on the development branch originated from `https://github.com/chris-netizen/floodlens`, which contains **no `LICENSE`, `COPYING`, or `NOTICE` file**. Inherited FloodLens source files, sample GeoTIFF/PNG assets, and `backend/app/floodvision_core/` (derived from `sar_flood_app.py`) carry unresolved redistribution rights and are **excluded from the clean public VarshaGrid v0.1 source snapshot**.
- **Clean backend decoupling:** Publishable Monsoon Memory services (`backend/app/services/monsoon_validation.py`, `monsoon_service.py`) do **not** import `floodvision_core`; UTM projection lookup uses an independent clean-room `pyproj` helper (`estimate_wgs84_utm_crs_from_bounds`).
- **Clean public dependencies:** `backend/requirements.txt` omits inherited FloodVision packages (`rasterio`, `scipy`, `scikit-image`) and retains `numpy`, `shapely`, and `pyproj` (used by `monsoon_validation.py`), alongside FastAPI, SQLAlchemy, Alembic, Pydantic, Pillow, pytest, and httpx.
- **Copyright & public visibility:** See [Copyright & Licensing](#copyright--licensing) below. See also [PROJECT_PROVENANCE.md](PROJECT_PROVENANCE.md).

---

## Architecture & Repository Layout

```text
varshagrid/
├── backend/
│   ├── alembic/                    # Alembic config & migrations (0001 CivicEye, 0002 Monsoon Memory)
│   ├── app/
│   │   ├── routers/                # civiceye.py, monsoon.py
│   │   ├── services/               # monsoon_validation.py, monsoon_service.py, monsoon_queries.py
│   │   ├── base.py, config.py, db.py, main.py
│   │   ├── models.py, monsoon_models.py, schemas.py, monsoon_schemas.py
│   │   └── image_sanitiser.py, ward_lookup.py
│   ├── scripts/seed_monsoon_events.py
│   ├── seed_data/pune_historical_events.json
│   └── tests/                      # Isolated tmp_path SQLite unit, security, migration & API tests
├── docs/
│   └── screenshots/
│       ├── command-centre.png      # Pune Command Centre map, ward boundaries & timeline capture
│       ├── monsoon-memory.png      # Monsoon Memory 2019 historical record & evidence inspector
│       └── civiceye.png            # CivicEye reporting & triage workspace capture
├── frontend/
│   ├── .env.example                # Keyless default OpenFreeMap + Overpass + Vite proxy settings
│   ├── public/data/ATTRIBUTION.md  # Required DataMeet ward boundary directory (GeoJSONs gitignored)
│   ├── docs/                       # ARCHITECTURE_REPORT.md, INDIA_DATA_STRATEGY.md
│   ├── src/                        # React 19 + TypeScript + MapLibre GL Command Centre
│   └── tests/                      # Node native unit & Vite SSR component verification tests
├── DATA_STORY.md
├── PROJECT_PROVENANCE.md
└── README.md
```

---

## Windows Setup, Migration, Seed & Launch Guide

### Prerequisites

- **Python** `3.13` (verified on `3.13.2`)
- **Node.js** `>= 20` (verified on `v22.19.0`) & **npm** `>= 10`
- **Bundled Pune Ward GeoJSONs:** `frontend/public/data/pune-admin-wards.geojson` (15 PMC administrative wards) and `frontend/public/data/pcmc-electoral-wards.geojson` (66 PCMC electoral wards) are included directly in this release snapshot via narrow `.gitignore` exceptions, matched by SHA-256 against canonical DataMeet `Pune_wards` (**CC BY-SA 2.5 India**). Both `backend/app/ward_lookup.py` and `frontend/src/hooks/useCommandCentreData.ts` load them at runtime.

### 1. Backend Setup, Database Migration & Historical Seed (PowerShell, Repo Root)

```powershell
python -m venv backend\.venv
backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt

# 1. Apply Alembic schema migrations (0001 CivicEye -> 0002 Monsoon Memory)
backend\.venv\Scripts\alembic.exe -c backend\alembic.ini upgrade head

# 2. Preview curated Pune historical seed (safe dry-run by default)
backend\.venv\Scripts\python.exe backend\scripts\seed_monsoon_events.py

# 3. Apply curated Pune seed explicitly (only after reviewing dry-run output)
backend\.venv\Scripts\python.exe backend\scripts\seed_monsoon_events.py --apply --confirm APPLY-PUNE-HISTORICAL-SEED

# 4. Launch local FastAPI backend (bound to localhost only)
backend\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000 --reload
```

- Health check: `http://127.0.0.1:8000/api/v1/health`
- OpenAPI docs: `http://127.0.0.1:8000/docs`
- Existing pre-Alembic database adoption instructions live in [backend/README.md](backend/README.md#existing-database-adoption-procedure).

### 2. Frontend Setup & Launch (PowerShell)

```powershell
Copy-Item frontend\.env.example frontend\.env
npm --prefix frontend install
npm --prefix frontend run dev
```

Open `http://localhost:5173` (Vite proxies `/api` requests to `http://127.0.0.1:8000`).

### 3. Verification Commands

```powershell
# Monsoon Memory backend tests (isolated temporary SQLite DBs)
backend\.venv\Scripts\python.exe -m pytest backend\tests\test_monsoon_models.py backend\tests\test_monsoon_migrations.py backend\tests\test_monsoon_validation.py backend\tests\test_monsoon_service.py backend\tests\test_monsoon_seed.py backend\tests\test_monsoon_api.py -v

# Frontend unit tests, React SSR component tests, TypeScript check & production build
node --experimental-strip-types --test frontend\tests\monsoonIntegration.test.ts
node --test frontend\tests\monsoonComponents.test.mjs
npm --prefix frontend run lint
npm --prefix frontend run build
```

---

## Data Sources and Attribution

- **Pune Municipal Reference Boundaries:** `frontend/public/data/pune-admin-wards.geojson` (15 features) and `pcmc-electoral-wards.geojson` (66 features) are canonical files from **DataMeet Trust, Pune chapter** ([`datameet/Pune_wards`](https://github.com/datameet/Pune_wards)), licensed under **Creative Commons Attribution-ShareAlike 2.5 India (`CC BY-SA 2.5 IN`)** (distinct from DataMeet's `Municipal_Spatial_Data` repository, which uses `CC BY 4.0`). Both files are included via narrow `.gitignore` exceptions (`*.geojson` remains ignored globally). See [frontend/public/data/ATTRIBUTION.md](frontend/public/data/ATTRIBUTION.md).
- **Live Base Infrastructure:** Queried dynamically from **OpenStreetMap** via Overpass API (**ODbL 1.0**, `© OpenStreetMap contributors`).
- **Dark Vector Basemap:** Configured via `VITE_MAP_STYLE_URL` (`https://tiles.openfreemap.org/styles/dark` by default). Required attribution: **`OpenFreeMap © OpenMapTiles Data from OpenStreetMap`**. External Overpass and OpenFreeMap endpoints are **best-effort** third-party services with no uptime guarantee; `PuneMap` switches to an offline dark fallback style if basemap tiles fail to load.
- **Historical Event Sources:** Stored as bibliographic metadata and paraphrased evidence summaries only (`COPYRIGHT_CITATION_ONLY`), crediting the India Meteorological Department (Ministry of Earth Sciences, Government of India) and *The Indian Express*.
- **Disconnected Institutional Feeds:** ISRO NRSC Bhuvan/Bhoonidhi, IMD AWS, NWIC/India-WRIS, Maharashtra WRD SCADA, and CWC feeds are cataloged as unavailable / not connected.

---

## Copyright & Licensing

Copyright © 2026 Vincent. All rights reserved.

VarshaGrid v0.1.0 source code authored by Vincent is made publicly visible for **portfolio review and technical inspection**. No separate general open-source software reuse licence (such as MIT, Apache-2.0, or GPL) is granted by this repository at this time. Nothing here claims to override GitHub's platform Terms of Service regarding viewing or forking public repositories.

All third-party datasets, basemaps, historical source citations, and open-source software dependencies remain governed by their respective separate licences and owners (`DataMeet Trust Pune chapter` CC BY-SA 2.5 India, `OpenStreetMap contributors` ODbL 1.0, `OpenFreeMap / OpenMapTiles`, and Python/npm package licences); VarshaGrid claims no ownership of those assets.

---

## Flood Events That Inform the Problem

Three documented South Asian flood disasters inform VarshaGrid's requirements *(domain context only — VarshaGrid has not analysed these events and holds no datasets or footprints for them)*:

- **Uttarakhand, June 2013:** Extreme rainfall, flash flooding, river surges, and landslides across steep Himalayan terrain ([NIDM *India Disaster Report 2013*](https://nidm.gov.in/PDF/pubs/India%20Disaster%20Report%202013.pdf); [Ministry of Home Affairs](https://mha.gov.in/files/documents/OB_E_2014_15_1.pdf)).
- **Chennai, November–December 2015:** Severe urban drainage bottlenecks, water-body encroachments, and response coordination lessons ([CAG Report No. 4 of 2017](https://www.cag.gov.in/ag2/tamil-nadu/en/audit-report/details/45722)).
- **Nepal, 27–29 September 2024 *(Regional South Asian reference, not an Indian flood event)*:** Record-breaking monsoon precipitation causing basin-wide flooding and landslides ([Nepal DHM Situation Report](https://dhm.gov.np/uploads/dhm/downloads/Situational_Report_on_Extreme_Precipitation_and_Flooding_Event_of_27-29_September_2024.pdf); [BIPAD Loss and Damage Assessment](https://bipad.gov.np/uploads/publication_pdf/Loss_and_Damage_Assessment_of_Flood_and_Landslide_2024_Updated_compressed.pdf)).

---

## Known Limitations & Troubleshooting

- **Missing `frontend/public/data/*.geojson`:** If ward files are absent, `/api/v1/health` reports `wards_loaded: { pmc: 0, pcmc: 0 }` and the frontend marks PMC/PCMC ward layers unavailable. Place verified `pune-admin-wards.geojson` and `pcmc-electoral-wards.geojson` into `frontend/public/data/`.
- **FastAPI `TestClient` hangs inside restricted Windows sandboxes:** Python 3.13 `asyncio.ProactorEventLoop` uses a local TCP loopback `socketpair` when Starlette `TestClient` starts AnyIO's blocking portal. Run API tests (`test_monsoon_api.py`, `test_civiceye_api.py`, `test_image_upload_security.py`, `test_alembic_migrations.py`) in an environment that permits `127.0.0.1` loopback sockets.
- **Public Overpass / Basemap timeouts:** Live OSM queries depend on `overpass-api.de`; failures degrade gracefully to `UNAVAILABLE` with a **Sync OSM** retry button without breaking wards, CivicEye, or Monsoon Memory.
- **Not production-ready:** Local SQLite persistence, zero authentication/RBAC, single-city Pune scope, and zero historical flood polygon geometries mean v0.1 is for local research and demonstration only. It does **not** replace official IMD, CWC, or PMC/PCMC emergency advisories.
