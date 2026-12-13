import type { NavDestination } from "../types/domain";

export const NAV_DESTINATIONS: NavDestination[] = [
  {
    id: "command-centre",
    label: "Command Centre",
    shortLabel: "Command",
    status: "active",
    description:
      "Unified operational situational awareness across Pune (PMC) and Pimpri-Chinchwad (PCMC) with authentic boundaries, live OSM base layers, and CivicEye reports.",
    plannedCapabilities: [],
  },
  {
    id: "floodvision",
    label: "FloodVision",
    shortLabel: "FloodVision",
    status: "planned",
    description:
      "Satellite-derived inundation analysis using Sentinel-1 SAR processing (backend processing library extracted; automated job API, ISRO Bhoonidhi/Bhuvan ingestion, and live UI execution are planned).",
    plannedCapabilities: [
      "Trigger backend SAR Otsu + change detection over Pune UTM 43N (API planned)",
      "Ingest ISRO Bhoonidhi EOS-04 & NRSC Bhuvan WMS layers",
      "Separate Riverine vs. Pluvial confidence surfaces",
    ],
  },
  {
    id: "monsoon-memory",
    label: "Monsoon Memory",
    shortLabel: "Monsoon",
    status: "active",
    description:
      "Documented Pune historical flood event registry, documentary citations, and timeline explorer backed by the read-only Monsoon Memory API. Verified flood polygon footprints are not yet populated for the initial seeded events.",
    plannedCapabilities: [
      "Ingest verified official or FloodVision SAR flood footprints for historical events",
      "Link curated citizen flood reports explicitly with Monsoon Memory records",
    ],
  },
  {
    id: "citypulse",
    label: "CityPulse",
    shortLabel: "CityPulse",
    status: "planned",
    description:
      "Road-network disruption and critical infrastructure accessibility modeling across Mula-Mutha-Pavana river crossings and arterial underpasses.",
    plannedCapabilities: [
      "pgRouting travel-time isochrones to Pune hospitals & shelters",
      "Bridge & underpass inundation cut-off detection",
      "PMC vs. PCMC inter-jurisdictional corridor stress",
    ],
  },
  {
    id: "citizen-intelligence",
    label: "CivicEye",
    shortLabel: "CivicEye",
    status: "active",
    description:
      "Citizen-reported flooding and waterlogging with geotagged photo sanitisation, PMC/PCMC ward attribution, and local authority triage.",
    plannedCapabilities: [
      "Link curated citizen flood reports explicitly with Monsoon Memory events",
    ],
  },
  {
    id: "responseiq",
    label: "ResponseIQ",
    shortLabel: "ResponseIQ",
    status: "planned",
    description:
      "Emergency response coordination, municipal stormwater pump dispatch, shelter capacity tracking, and CWC alert workflows.",
    plannedCapabilities: [
      "PMC & PCMC Ward Disaster Cell dispatch queues",
      "Khadakwasla / Panshet dam release alert playbooks",
      "Drainage clearing & dewatering pump SLA tracking",
    ],
  },
  {
    id: "scenario-lab",
    label: "Scenario Lab",
    shortLabel: "Scenarios",
    status: "planned",
    description:
      "Hydrological and rainfall-runoff impact simulations for extreme monsoon bursts and upstream reservoir discharge scenarios.",
    plannedCapabilities: [
      "Khadakwasla / Mulshi / Pavana dam-release stage simulations",
      "IMD extreme precipitation return-period stress tests",
      "Pre-monsoon drainage blockage sensitivity runs",
    ],
  },
];
