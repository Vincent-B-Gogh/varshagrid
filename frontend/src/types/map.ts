import type { FeatureCollection, Geometry } from "geojson";
import type {
  DetectionConfidence,
  HazardType,
  JurisdictionId,
  SourceAvailability,
} from "./domain";
import type { WardFacilityBreakdown } from "../utils/geometry";

export type LayerId =
  | "wards-pmc"
  | "wards-pcmc"
  | "rivers"
  | "roads"
  | "stormwater-drains"
  | "facilities"
  | "civiceye-complaints"
  | "flood-riverine"
  | "flood-pluvial";

export type LayerCategory =
  | "administrative"
  | "hydrology"
  | "transport"
  | "infrastructure"
  | "civic"
  | "hazard";

export interface MapLayerConfig {
  id: LayerId;
  label: string;
  category: LayerCategory;
  visible: boolean;
  opacity: number;
  availability: SourceAvailability;
  statusReason: string;
  provider: string;
  hazardType?: HazardType;
}

export interface LayerDataState {
  pmcWards: FeatureCollection | null;
  pcmcWards: FeatureCollection | null;
  rivers: FeatureCollection | null;
  roads: FeatureCollection | null;
  facilities: FeatureCollection | null;
  complaints: FeatureCollection | null;
  floodRiverine: FeatureCollection | null;
  floodPluvial: FeatureCollection | null;
}

export interface InspectedFeature {
  id: string;
  layerId: LayerId;
  layerLabel: string;
  title: string;
  subtitle: string;
  jurisdiction: JurisdictionId | "PMR";
  geometryType: string;
  areaKm2?: number | null;
  provider: string;
  hazardType?: HazardType;
  confidence?: DetectionConfidence;
  coordinates?: [number, number];
  wardFacilities?: WardFacilityBreakdown | null;
  complaintReference?: string;
  properties: Record<string, string | number | boolean | null>;
}

export interface GenericFeatureCollection extends FeatureCollection<Geometry> {}
