# VarshaGrid — Data Story

### *See the water. Understand the impact.*

Flood maps show the presence and extent of water. Understanding its consequences requires connecting those observations with infrastructure, settlements, citizen reports and historical evidence.

---

## 1. Identifying Water Is Only the Beginning

A flood polygon tells responders *where* open water was mapped at a single pass. By itself, a polygon does not say whether that water submerged a low-lying residential ward, blocked an arterial underpass, cut off access to a hospital, or lingered behind a choked stormwater nallah.

In dense Indian cities such as **Pune**, urban flooding is rarely a single simple river-overflow polygon. Pluvial street waterlogging during intense monsoon cloudbursts, hillside runoff, nallah backflow, and upstream dam releases (along the Mutha, Mula, and Pavana corridors) interact across municipal jurisdictions (**PMC** and **PCMC**) at scales smaller than coarse regional weather grids.

---

## 2. Infrastructure Context Makes Observations Meaningful

Overlapping flood evidence with mapped roads, river channels, hospitals, schools, and ward boundaries shifts the question from *"where is water?"* to *"which neighbourhoods and public services face disruption?"*

Inspecting local observations alongside municipal ward reference polygons and **OpenStreetMap** facilities immediately surfaces real-world data gaps:

- **Municipal stormwater drain GIS networks** are not openly published as machine-readable vectors, leaving a structural gap in automated pluvial diagnosis.
- **OpenStreetMap completeness** varies across wards and peri-urban merged villages; facilities or informal settlements absent from the open map cannot appear in automated counts. Absence from an overlay never guarantees zero impact on the ground.
- **External map services are best-effort:** OpenStreetMap Overpass and OpenFreeMap (`OpenFreeMap © OpenMapTiles Data from OpenStreetMap`) are external community services without uptime guarantees.

---

## 3. Why Civic Observations and Historical Evidence Matter

Satellite snapshots miss flooding beneath trees, bridges, narrow lanes, and peak monsoon cloud cover. VarshaGrid v0.1 therefore centers on two verified local evidence streams inside the Pune Command Centre:

- **CivicEye (Citizen Intelligence):** Geotagged waterlogging, blocked-drain, and road-hazard reports provide street-level observations. Uploaded images are treated as untrusted inputs: sanitised, EXIF/GPS-stripped, bounded (`5 MB`, `25 MP`), and resolved against PMC/PCMC wards. CivicEye in v0.1 is a **local demonstration MVP** without authentication or RBAC.
- **Monsoon Memory (Historical & Documentary Registry):** Past flood episodes rarely arrive as clean GPS polygons with exact timestamps. Archival reports, hydrological bulletins, and newspaper archives carry varying calendar precision (`EXACT_DATE`, `APPROXIMATE_DATE`, `DATE_RANGE`, `MONTH_YEAR`, `YEAR_ONLY`, `UNKNOWN`) and unequal institutional reliability. VarshaGrid stores that uncertainty explicitly rather than inventing false dates or polygons.

---

## 4. Honesty About Uncertainty and Verification

A civic platform fails responders if it presents rough sketches, unverified tips, or unconfirmed citations as settled fact:

- **Verification status is separate from analytical confidence:** Event/footprint `verification_status` (`VERIFIED`, `PARTIALLY_VERIFIED`, `PENDING_VERIFICATION`, `APPROXIMATE_REFERENCE`, `DISPUTED`) is distinct from analytical `confidence_tier` (`HIGH`, `MODERATE`, `LOW`, `UNKNOWN`) and source `reliability_tier` (`PRIMARY_OFFICIAL`, `SECONDARY_NEWS_ARCHIVE`, etc.).
- **Source links vs. source catalog review:** In Pune's initial seeded historical dataset, all 7 event-source citation links have been verified (`link_verification_status="VERIFIED"`), while the underlying cataloged source rows remain `CATALOGED_UNREVIEWED`.
- **Two curated Pune events, zero verified footprints:**
  - `MM-PMR-2019-0001` (`4–6 August 2019 (approx.)`, `PMR`) remains **`PARTIALLY_VERIFIED`** because its 3 initial sources are secondary news reports (`The Indian Express`).
  - `MM-PMC-2024-0001` (`25 July 2024`, `PMC`) is **`VERIFIED`** based on curator review across IMD's retrospective report (`Monsoon 2024: A Report`, Chapter 6 Section 6.7), IMD's 25 July 2024 press release, and 2 corroborating *Indian Express* reports.
  - Both events currently store **zero geographic flood footprints** because no authoritative machine-readable inundation boundary is presently bundled; VarshaGrid refuses to fabricate circles or approximations to make the map look populated.
- **Synthetic simulation isolation:** Any simulated records (`is_simulated=True`) are excluded at the read-API boundary so test data cannot leak into Pune's public historical record.

---

## 5. Flood Events That Inform the Problem

Three documented South Asian and Indian flood disasters shape VarshaGrid's engineering priorities *(domain reference context only — VarshaGrid has not analysed these events and holds no datasets or footprints for them)*:

- **Uttarakhand, June 2013:** Extreme rainfall, flash flooding, river erosion, and landslides across steep Himalayan valleys ([NIDM *India Disaster Report 2013*](https://nidm.gov.in/PDF/pubs/India%20Disaster%20Report%202013.pdf); [Ministry of Home Affairs](https://mha.gov.in/files/documents/OB_E_2014_15_1.pdf)).
- **Chennai, November–December 2015:** Severe urban flooding shaped by stormwater drainage bottlenecks, encroached water bodies, and municipal coordination lessons ([CAG Report No. 4 of 2017](https://www.cag.gov.in/ag2/tamil-nadu/en/audit-report/details/45722)).
- **Nepal, 27–29 September 2024 *(regional South Asian reference, not an Indian flood event)*:** Intense late-monsoon precipitation and cascading flood/landslide impacts ([Nepal DHM Situation Report](https://dhm.gov.np/uploads/dhm/downloads/Situational_Report_on_Extreme_Precipitation_and_Flooding_Event_of_27-29_September_2024.pdf); [BIPAD Loss and Damage Assessment](https://bipad.gov.np/uploads/publication_pdf/Loss_and_Damage_Assessment_of_Flood_and_Landslide_2024_Updated_compressed.pdf)).

---

## 6. The Pune Pilot Grounding

VarshaGrid v0.1 begins with **Pune (PMC & PCMC)** as a grounded engineering pilot: canonical DataMeet `Pune_wards` boundary GeoJSONs (`CC BY-SA 2.5 IN`), live OSM base layers with transparent failure reporting, local-only CivicEye persistence, and a connected Monsoon Memory read API and timeline seeded with two documented historical records and zero synthetic polygons. Operational satellite flood detection (**FloodVision**) is deferred and excluded from the public v0.1 snapshot pending clean-room implementation.

---

*VarshaGrid — India-first Civic Flood Intelligence & Urban Resilience Platform · Created by Vincent · Provenance and clean-snapshot scope documented in [PROJECT_PROVENANCE.md](PROJECT_PROVENANCE.md).*
