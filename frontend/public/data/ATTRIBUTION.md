# Static Boundary Fixtures Attribution

These two reference municipal ward boundary files are bundled in `frontend/public/data/` via narrow exceptions in `.gitignore`:

1. **`pune-admin-wards.geojson`**
   - **Coverage:** Pune Municipal Corporation (PMC) — 15 administrative ward office boundaries (`Polygon`, property `name`).
   - **Canonical Source:** DataMeet Trust, Pune chapter — [`datameet/Pune_wards`](https://github.com/datameet/Pune_wards) (`GeoData/pune-admin-wards.geojson`).
   - **Verified SHA-256:** `8988021aa25b9c2655cb406c2e31d18d5da55725542bc47c29e6cce1c40fcd26` (`297,307` bytes, exact match against canonical upstream).
   - **Licence:** Creative Commons Attribution-ShareAlike 2.5 India (**CC BY-SA 2.5 IN**).

2. **`pcmc-electoral-wards.geojson`**
   - **Coverage:** Pimpri-Chinchwad Municipal Corporation (PCMC) — 66 electoral ward boundaries across Zones A–H (`Polygon`, properties `name`, `zone`, `wardnum`).
   - **Canonical Source:** DataMeet Trust, Pune chapter — [`datameet/Pune_wards`](https://github.com/datameet/Pune_wards) (`GeoData/pcmc-electoral-wards.geojson`).
   - **Verified SHA-256:** `69980d37cc2302d975ff58687be8ef556d9044d5f760e32ea20e2dd15d925c4c` (`168,077` bytes, exact match against canonical upstream).
   - **Licence:** Creative Commons Attribution-ShareAlike 2.5 India (**CC BY-SA 2.5 IN**).

> **Licence Distinction Note:** These files originate from `datameet/Pune_wards` (**CC BY-SA 2.5 India**), distinct from DataMeet's separate `Municipal_Spatial_Data` repository (**CC BY 4.0**). VarshaGrid claims no ownership of these datasets. Reference boundaries are community compilations and do not substitute for official statutory ward or Prabhag GIS layers from PMC, PCMC, or the Maharashtra State Election Commission.
