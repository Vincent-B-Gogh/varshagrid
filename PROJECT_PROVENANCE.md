# Project Provenance & Licensing Audit Record

This document records the engineering lineage, third-party data/service attributions, clean public snapshot exclusions, and licensing status of VarshaGrid v0.1 (Creator: **Vincent**). **This document is an informational engineering record only; it does not grant any software licence, sublicense, or reuse permission.**

---

## 1. Development Repository Origin & Public Snapshot Policy

- **Development Branch:** `feature/urban-eye-development`
- **Inherited Upstream Remote (`origin`):** `https://github.com/chris-netizen/floodlens` (20 historical commits `873272e`–`cfc7cf8` authored by `chris-netizen`).
- **Urban Eye Development Commits (`Vincent-B-Gogh`):** Branch work starting at `e9682e2`, building the React + MapLibre Command Centre frontend, CivicEye FastAPI + SQLite + Pillow sanitisation backend, Alembic schema migrations, and Monsoon Memory backend + curated Pune historical dataset.
- **Public v0.1 Clean-History Snapshot Policy:** Because existing branch history contains unlicensed FloodLens commits and binary assets, **existing Git history must NOT be transferred** to a public VarshaGrid repository. Public release starts from a fresh clean-history commit containing only verified original VarshaGrid files and properly attributed third-party open data.

---

## 2. Source Provenance & Clean Public Snapshot Scope

### A. Original VarshaGrid Code & Data *(Included in Public v0.1 Snapshot)*

- **Backend (`backend/`):**
  - `backend/.gitignore`, `backend/README.md`, `backend/requirements.txt` *(public snapshot excludes FloodVision packages — see Section 4)*
  - `backend/alembic.ini`, `backend/alembic/env.py`, `backend/alembic/script.py.mako`, `backend/alembic/versions/{0001_initial_civiceye_schema.py, 0002_add_monsoon_memory_schema.py}`
  - `backend/app/{__init__.py, base.py, config.py, db.py, image_sanitiser.py, main.py, models.py, monsoon_models.py, monsoon_schemas.py, schemas.py, ward_lookup.py}`
  - `backend/app/routers/{__init__.py, civiceye.py, monsoon.py}`
  - `backend/app/services/{__init__.py, monsoon_queries.py, monsoon_service.py, monsoon_validation.py}` — **fully decoupled** from `floodvision_core` (`monsoon_validation.py` implements clean-room `estimate_wgs84_utm_crs_from_bounds` via `pyproj`; `monsoon_service.py` omits `adapt_floodvision_result_to_footprint` and `FloodDetectionResult`).
  - `backend/scripts/{__init__.py, seed_monsoon_events.py}`, `backend/seed_data/pune_historical_events.json`
  - `backend/data/.gitkeep`, `backend/uploads/.gitkeep`
  - `backend/tests/{test_alembic_migrations.py, test_civiceye_api.py, test_image_upload_security.py, test_monsoon_api.py, test_monsoon_migrations.py, test_monsoon_models.py, test_monsoon_seed.py, test_monsoon_service.py, test_monsoon_validation.py}`
- **Frontend (`frontend/`):** All files in `frontend/src/`, `frontend/tests/`, `frontend/docs/`, `frontend/public/data/ATTRIBUTION.md`, `frontend/.env.example`, `frontend/index.html`, `frontend/package.json`, `frontend/package-lock.json`, `frontend/vite.config.ts`, and `frontend/tsconfig*.json`.
- **Root Documentation & Config:** `.gitignore`, `README.md`, `DATA_STORY.md`, `PROJECT_PROVENANCE.md`.

### B. Inherited or Derived FloodLens Material *(Deliberately Excluded from Public v0.1)*

Inspection of the full upstream history confirms **no `LICENSE`, `COPYING`, `NOTICE`, or inline OSS licence grant** exists in `chris-netizen/floodlens`. Because public GitHub visibility does not grant redistribution permission, default copyright applies and VarshaGrid claims **no ownership** of this code.

Operational FloodVision is therefore **deferred**, and all inherited or derived FloodLens files are **excluded from the public VarshaGrid v0.1 snapshot**:

- `sar_flood_app.py`, `maiduguri_flood_exposure.py`, `streamlit_dashboard.py`
- `sample_maiduguri_vv.tif`, `flood_lens_image.png`
- `.devcontainer/devcontainer.json`, root `requirements.txt`
- `backend/app/floodvision_core/` (`__init__.py`, `raster_utils.py`, `sar_detector.py`)
- `backend/tests/test_floodvision_core.py`

*(Note: Legacy files remain untouched in the local development working tree solely until the clean-history public snapshot is exported; they must not be included in any public release unless explicit upstream permission is obtained or clean-room replacement is completed.)*

### C. Local Runtime Artifacts *(Always Excluded)*

- `backend/data/*.db`, `backend/data/*.bak`, `backend/uploads/*` (except `.gitkeep`), `frontend/.env`, `.venv/`, `node_modules/`, `dist/`, and `urban-eye2.code-workspace`.

---

## 3. Third-Party Datasets, Maps & Citation Provenance

1. **Pune Ward Reference GeoJSONs (`pune-admin-wards.geojson`, `pcmc-electoral-wards.geojson`):**
   - **Verified canonical sources (exact SHA-256 match confirmed):**
     - `pune-admin-wards.geojson` (`297,307` bytes, `15` `Polygon` features, property `name`) — SHA-256 `8988021aa25b9c2655cb406c2e31d18d5da55725542bc47c29e6cce1c40fcd26`.
     - `pcmc-electoral-wards.geojson` (`168,077` bytes, `66` `Polygon` features, properties `name`, `zone`, `wardnum`) — SHA-256 `69980d37cc2302d975ff58687be8ef556d9044d5f760e32ea20e2dd15d925c4c`.
   - **Attribution & licence:** DataMeet Trust, Pune chapter ([`datameet/Pune_wards`](https://github.com/datameet/Pune_wards)), **Creative Commons Attribution-ShareAlike 2.5 India (`CC BY-SA 2.5 IN`)** (distinct from `datameet/Municipal_Spatial_Data`, which uses `CC BY 4.0`). Included via narrow `.gitignore` exceptions (`*.geojson` remains ignored globally). See [frontend/public/data/ATTRIBUTION.md](frontend/public/data/ATTRIBUTION.md).
2. **OpenStreetMap:** Queried live at runtime via Overpass API (**Open Database License, ODbL 1.0**); attributed via `© OpenStreetMap contributors`. Service availability is external and not guaranteed.
3. **OpenFreeMap / OpenMapTiles Basemap:** Loaded dynamically via `VITE_MAP_STYLE_URL` (`https://tiles.openfreemap.org/styles/dark`). Required map attribution: **`OpenFreeMap © OpenMapTiles Data from OpenStreetMap`**. Service availability is external and not guaranteed.
4. **Monsoon Memory Historical Sources (`backend/seed_data/pune_historical_events.json`):** Stores bibliographic citations, URLs, and concise paraphrased claims only (`access_restriction="COPYRIGHT_CITATION_ONLY"`), crediting IMD (Government of India) and *The Indian Express*. All 7 citation links are verified; source catalog rows remain `CATALOGED_UNREVIEWED`.
5. **UI Libraries (npm):** `react`, `react-dom`, `maplibre-gl`, `lucide-react` (installed via `npm install`, not custom-vendored). No custom font binaries or image assets are bundled in `frontend/`.

---

## 4. Public v0.1 Dependencies (`backend/requirements.txt`)

- **Omitted (used only by excluded FloodVision modules):** `rasterio`, `scipy`, `scikit-image`, and the legacy root `requirements.txt`.
- **Included:** `fastapi`, `uvicorn`, `sqlalchemy`, `alembic`, `pydantic`, `python-multipart`, `pillow`, `numpy`, `shapely`, `pyproj`, `pytest`, `httpx`.

---

## 5. Copyright & Software Licence Status

Copyright © 2026 Vincent. All rights reserved.

This snapshot is published for portfolio review with no separate general software reuse licence granted (without claiming to override GitHub's platform terms for viewing and forking public repositories). Third-party datasets, basemaps, citations, and open-source dependencies remain under their own respective licences. No general OSS `LICENSE` file is included pending owner decision.
