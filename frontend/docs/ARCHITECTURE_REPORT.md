# VarshaGrid Frontend — Architecture Report & v0.1 Integration Summary

## 1. Implemented Architecture (v0.1 Pune Local MVP)

The `frontend/` application implements the **Command Centre**, **Monsoon Memory**, and **CivicEye** modules for **Pune (PMC / PCMC)** using React 19, strict TypeScript, Vite 6, MapLibre GL JS 5, and Lucide icons:

- **Navigation (`NavRail`, `App.tsx`, `navigation.ts`):**
  - **Active Modules:** `Command Centre`, `Monsoon Memory` (`MonsoonMemoryView`, reusing `useMonsoonMemory`, `TimelineBar`, and `MonsoonEventPanel`), and `CivicEye` (opens Command Centre on the `CivicEye` inspector tab).
  - **Planned Modules (`PlannedModuleView`):** `FloodVision`, `CityPulse`, `ResponseIQ`, and `Scenario Lab` display explicit `PLANNED MODULE · NOT IMPLEMENTED` views rather than stub workflows. Operational FloodVision SAR processing is deferred and excluded from the public v0.1 snapshot.
- **Jurisdiction-Aware Command Centre (`TopBar`, `CommandCentrePage`, `PuneMap`):**
  - Supports switching across `PMC`, `PCMC`, and `PMC + PCMC` views with hazard filtering (`All Hazards`, `Riverine`, `Pluvial`).
  - Renders `PuneMap` centered on Pune (`[73.8567, 18.5204]`), defaulting to `https://tiles.openfreemap.org/styles/dark` (`OpenFreeMap © OpenMapTiles Data from OpenStreetMap`) with automatic offline dark-canvas fallback when external tiles are unreachable.
  - Displays local GeoJSON layers (`15 PMC admin wards`, `66 PCMC electoral wards` from `frontend/public/data/*.geojson`), live Overpass OSM layers (`© OpenStreetMap contributors`, ODbL 1.0) with explicit failure reporting, and optional local GeoJSON polygon inspection (`floodUploadService`).
- **CivicEye Integration (`civiceyeService.ts`, `ReportIssueDrawer`, `CivicEyePanel`):**
  - Connects to `/api/v1/health` and `/api/v1/civiceye/complaints` (`GET`, `POST`, `PATCH`) for hazard submission, image upload preview, ward resolution preview, filtering, and local triage status updates.
  - Authority/triage write endpoints remain unauthenticated local-only MVP endpoints (`auth_mode="none-local-mvp-only"`).
- **Monsoon Memory Integration (`monsoonClient.ts`, `monsoonService.ts`, `useMonsoonMemory.ts`, `TimelineBar`, `MonsoonEventPanel`, `monsoonMapSync.ts`):**
  - Fetches `GET /api/v1/monsoon/timeline`, `GET /api/v1/monsoon/events/{reference_code}`, and `GET /api/v1/monsoon/events/{reference_code}/footprints` with `AbortController` cancellation, URL encoding, and stale-response suppression.
  - Keeps **Current Baseline** separate from historical records, surfaces `date_precision` bounds explicitly (including `UNKNOWN` dates), renders verified documentary citations (`COPYRIGHT_CITATION_ONLY` with safe `http`/`https` link validation), keeps verification status distinct from spatial confidence, and leaves the map viewport unchanged when an event has `0` footprints.

---

## 2. Current v0.1 Limitations

1. **Historical Footprints Empty (`0` Polygons):** Both curated Pune events (`MM-PMR-2019-0001` `PARTIALLY_VERIFIED` and `MM-PMC-2024-0001` `VERIFIED`) currently have `0` stored polygon footprints; no synthetic polygons are invented.
2. **FloodVision Deferred:** Automated SAR job orchestration, ISRO Bhoonidhi/Bhuvan ingestion, and clean-room satellite processing are planned future modules and excluded from the public v0.1 source snapshot.
3. **External Service Dependencies:** Overpass OSM queries and OpenFreeMap basemap tiles are external best-effort services subject to latency, rate limits, or offline failure.
4. **Reference Ward GeoJSONs:** Canonical `pune-admin-wards.geojson` and `pcmc-electoral-wards.geojson` from DataMeet `Pune_wards` (**CC BY-SA 2.5 IN**) are bundled under `frontend/public/data/` via narrow `.gitignore` exceptions.
5. **Local-Only Security Scope:** CivicEye lacks authentication/RBAC and must only run in local/demo environments until production identity controls are implemented.

---

## 3. Connected Backend API Contracts (FastAPI)

### Health & CivicEye
- `GET /api/v1/health` — SQLite status, loaded ward counts (`pmc`, `pcmc`), and `auth_mode`.
- `GET /api/v1/civiceye/complaints` & `GET /api/v1/civiceye/complaints/{identifier}` — Filtered complaint queue, status counts, and revision history.
- `POST /api/v1/civiceye/complaints` & `PATCH /api/v1/civiceye/complaints/{identifier}/status` — Multipart complaint submission (with Pillow image sanitisation) and local status/assignee updates.

### Monsoon Memory (Read-Only Pune API)
- `GET /api/v1/monsoon/timeline` — Chronological timeline projections for non-simulated, non-rejected Pune events.
- `GET /api/v1/monsoon/events` — Paginated event list (`authority_code`, `hazard_type`, `verification_status`, `year`, `from_date`, `to_date`), omitting heavy GeoJSON geometry.
- `GET /api/v1/monsoon/events/{reference_code}` — Event detail with temporal precision, `COPYRIGHT_CITATION_ONLY` / `PUBLIC` sources, and footprint metadata (omitting curator IDs, revisions, and PII).
- `GET /api/v1/monsoon/events/{reference_code}/footprints` — Validated WGS84 RFC 7946 `FeatureCollection` (empty `features: []` when no verified footprint exists).
