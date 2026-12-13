import type { JurisdictionId } from "../types/domain";
import type { MapLayerConfig } from "../types/map";

export const PUNE_CENTER: [number, number] = [73.8567, 18.5204];

export const JURISDICTION_VIEWS: Record<
  JurisdictionId,
  {
    label: string;
    fullName: string;
    center: [number, number];
    zoom: number;
  }
> = {
  PMC: {
    label: "PMC",
    fullName: "Pune Municipal Corporation",
    center: [73.8567, 18.5204],
    zoom: 11.4,
  },
  PCMC: {
    label: "PCMC",
    fullName: "Pimpri-Chinchwad Municipal Corporation",
    center: [73.7997, 18.6298],
    zoom: 11.5,
  },
  ALL: {
    label: "PMC + PCMC",
    fullName: "Pune & Pimpri-Chinchwad Twin Jurisdictions",
    center: [73.83, 18.565],
    zoom: 10.6,
  },
};

export const PUNE_OVERPASS_BBOX = "18.41,73.72,18.69,73.98";

export const HAZARD_COLORS = {
  riverine: {
    verifiedFill: "#0284c7",
    verifiedStroke: "#38bdf8",
    inferredFill: "#38bdf8",
    inferredStroke: "#7dd3fc",
    uncertainFill: "#94a3b8",
    uncertainStroke: "#cbd5e1",
  },
  pluvial: {
    verifiedFill: "#7c3aed",
    verifiedStroke: "#c4b5fd",
    inferredFill: "#8b5cf6",
    inferredStroke: "#ddd6fe",
    uncertainFill: "#d97706",
    uncertainStroke: "#fbbf24",
  },
} as const;

export const INITIAL_LAYER_CONFIG: MapLayerConfig[] = [
  {
    id: "wards-pmc",
    label: "PMC Administrative Wards",
    category: "administrative",
    visible: true,
    opacity: 0.85,
    availability: "connected",
    statusReason: "15 PMC admin wards (solid sky border).",
    provider: "DataMeet Pune_wards (CC BY-SA)",
  },
  {
    id: "wards-pcmc",
    label: "PCMC Electoral Wards",
    category: "administrative",
    visible: true,
    opacity: 0.8,
    availability: "connected",
    statusReason: "66 PCMC wards (dashed teal border).",
    provider: "DataMeet Pune_wards (CC BY-SA)",
  },
  {
    id: "rivers",
    label: "Rivers & Canals (Mula-Mutha-Pavana)",
    category: "hydrology",
    visible: true,
    opacity: 0.9,
    availability: "unavailable",
    statusReason: "Querying live OSM Overpass API…",
    provider: "OpenStreetMap (Overpass API, ODbL)",
  },
  {
    id: "stormwater-drains",
    label: "PMC Stormwater Drains & Nallahs",
    category: "hydrology",
    visible: false,
    opacity: 0.8,
    availability: "unavailable",
    statusReason: "Unavailable: PMC Drainage GIS not connected.",
    provider: "Pune Municipal Corporation (Not Connected)",
  },
  {
    id: "roads",
    label: "Arterial Roads & River Crossings",
    category: "transport",
    visible: true,
    opacity: 0.72,
    availability: "unavailable",
    statusReason: "Querying live OSM Overpass API…",
    provider: "OpenStreetMap (Overpass API, ODbL)",
  },
  {
    id: "facilities",
    label: "Critical Facilities (Medical, Schools, Fire)",
    category: "infrastructure",
    visible: true,
    opacity: 0.92,
    availability: "unavailable",
    statusReason: "Querying live OSM Overpass API…",
    provider: "OpenStreetMap (Overpass API, ODbL)",
  },
  {
    id: "civiceye-complaints",
    label: "CivicEye Citizen Reports",
    category: "civic",
    visible: true,
    opacity: 0.95,
    availability: "unavailable",
    statusReason: "Connecting to CivicEye local backend…",
    provider: "VarshaGrid CivicEye (SQLite Local MVP)",
  },
  {
    id: "flood-riverine",
    label: "Riverine Flood Extent (Fluvial / Dam)",
    category: "hazard",
    visible: true,
    opacity: 0.68,
    availability: "unavailable",
    statusReason: "Unavailable: FloodVision / NRSC Bhuvan disconnected.",
    provider: "FloodVision / ISRO NRSC Bhuvan (Not Connected)",
    hazardType: "riverine",
  },
  {
    id: "flood-pluvial",
    label: "Urban Pluvial Waterlogging",
    category: "hazard",
    visible: true,
    opacity: 0.68,
    availability: "unavailable",
    statusReason: "Unavailable: Drainage / Satellite feeds disconnected.",
    provider: "FloodVision (Not Connected)",
    hazardType: "pluvial",
  },
];
