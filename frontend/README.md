# VarshaGrid — Command Centre Frontend (Pune Pilot)

A React 19 + TypeScript + Vite + MapLibre GL JS interface for **VarshaGrid — India-first Civic Flood Intelligence & Urban Resilience Platform** (*See the water. Understand the impact.* · Creator: **Vincent**), built for **Pune Municipal Corporation (PMC)** and **Pimpri-Chinchwad Municipal Corporation (PCMC)**.

---

## Implemented vs. Planned Modules

- **Active in v0.1:**
  - **Command Centre:** Pune PMC/PCMC map, DataMeet reference ward inspection, live OpenStreetMap Overpass infrastructure layers, local GeoJSON overlay loading (`Layer Manager -> Load Local GeoJSON`), CivicEye complaint pins/triage, and Monsoon Memory timeline + Event Inspector + `Current Baseline` toggle.
  - **Monsoon Memory (`MonsoonMemoryView`):** Dedicated view reusing `useMonsoonMemory`, `TimelineBar`, and `MonsoonEventPanel` against `/api/v1/monsoon/*`, presenting curated 2019 (`PARTIALLY_VERIFIED`) & 2024 (`VERIFIED`) Pune records, documentary citations (`COPYRIGHT_CITATION_ONLY`), and honest empty-footprint notices.
  - **CivicEye (`citizen-intelligence`):** Hazard report drawer (`ReportIssueDrawer`) and authority queue/triage panel (`CivicEyePanel`).
- **Planned / Not Yet Implemented (`PlannedModuleView`):** **FloodVision** (deferred and excluded from the public v0.1 snapshot), **CityPulse**, **ResponseIQ**, and **Scenario Lab**.

---

## Architecture Overview

```text
frontend/
├── .env.example                           # Keyless OpenFreeMap, Overpass & Vite /api proxy defaults
├── public/data/
│   ├── ATTRIBUTION.md                     # Attribution record for DataMeet reference boundaries
│   ├── pune-admin-wards.geojson           # Canonical DataMeet PMC 15 admin wards (CC BY-SA 2.5 IN)
│   └── pcmc-electoral-wards.geojson       # Canonical DataMeet PCMC 66 electoral wards (CC BY-SA 2.5 IN)
├── docs/
│   ├── INDIA_DATA_STRATEGY.md             # Pune geospatial & telemetry readiness matrix
│   └── ARCHITECTURE_REPORT.md             # Frontend v0.1 architecture & backend integration summary
└── src/
    ├── config/                            # Env vars, Pune map config, nav & data source catalog
    ├── hooks/                             # Layer visibility, Command Centre & Monsoon Memory hooks
    ├── services/                          # Ward GeoJSON, Overpass OSM, CivicEye & Monsoon API clients
    ├── types/                             # TypeScript domain & MapLibre feature inspection contracts
    ├── utils/                             # Geodesic geometry, bounds validation & Monsoon formatting
    ├── components/
    │   ├── civiceye/                      # CivicEyePanel, ReportIssueDrawer
    │   ├── layout/                        # NavRail, TopBar, PlannedModuleView
    │   ├── map/                           # PuneMap (MapLibre GL), LayerManager, MapLegend
    │   └── panels/                        # KpiStrip, FeatureInspector, MonsoonEventPanel, MonsoonMemoryView, ProvenancePanel, TimelineBar
    └── pages/                             # CommandCentrePage
```

---

## Setup & Run Instructions (Windows PowerShell)

### Prerequisites

- **Node.js** `>= 20` (verified on `v22.19.0`) and **npm** `>= 10`
- Running local FastAPI backend on `http://127.0.0.1:8000` (see `../backend/README.md`) for CivicEye & Monsoon Memory API calls
- Verified canonical ward GeoJSON files are already bundled in `frontend/public/data/` (`pune-admin-wards.geojson` and `pcmc-electoral-wards.geojson`)

### 1. Configure Environment & Install Dependencies

```powershell
Copy-Item frontend\.env.example frontend\.env
npm --prefix frontend install
```

Environment variables in `frontend/.env.example`:

- `VITE_MAP_STYLE_URL` — MapLibre style JSON URL (default: `https://tiles.openfreemap.org/styles/dark`, no API key required).
- `VITE_MAP_ATTRIBUTION` — Attribution text rendered in MapLibre (`OpenFreeMap © OpenMapTiles Data from OpenStreetMap`).
- `VITE_OVERPASS_URL` — OpenStreetMap Overpass API endpoint (default: `https://overpass-api.de/api/interpreter`).
- `VITE_API_BASE_URL` — Leave empty in development to use Vite's `/api` proxy (`frontend/vite.config.ts`) to `http://127.0.0.1:8000`.

### 2. Start Development Server

```powershell
npm --prefix frontend run dev
```

Open `http://localhost:5173`.

### 3. Tests, Type-Check & Production Build

```powershell
node --experimental-strip-types --test frontend\tests\monsoonIntegration.test.ts
node --test frontend\tests\monsoonComponents.test.mjs
npm --prefix frontend run lint
npm --prefix frontend run build
```

---

## Data Honesty, Attribution & External Service Caveats

- **PMC & PCMC Reference Ward Boundaries:** Canonical `pune-admin-wards.geojson` (15 features) and `pcmc-electoral-wards.geojson` (66 features) from **DataMeet Trust, Pune chapter** ([`datameet/Pune_wards`](https://github.com/datameet/Pune_wards)), licensed under **Creative Commons Attribution-ShareAlike 2.5 India (`CC BY-SA 2.5 IN`)**, distinct from DataMeet `Municipal_Spatial_Data` (`CC BY 4.0`). Included via narrow `.gitignore` exceptions.
- **Rivers, Roads & Facilities:** Queried live from **OpenStreetMap** via Overpass (`© OpenStreetMap contributors`, **ODbL 1.0**). External Overpass availability is best-effort and not guaranteed; failures mark layers `UNAVAILABLE` with a **Sync OSM** retry button.
- **Dark Basemap:** Default tiles load from **OpenFreeMap** (`OpenFreeMap © OpenMapTiles Data from OpenStreetMap`), an external best-effort service; `PuneMap` switches automatically to an offline dark fallback style if unreachable.
- **Monsoon Memory Historical Sources:** Documentary citations (`COPYRIGHT_CITATION_ONLY`) credit IMD and *The Indian Express* without scraping or bundling copyrighted text. Both initial curated events currently report `0` verified polygon footprints honestly.
- **Local Flood GeoJSON Inspection:** Users may optionally inspect any local WGS84 GeoJSON polygon via **Layer Manager → Load Local GeoJSON**, tagged explicitly as local data with separated hazard type and confidence.
