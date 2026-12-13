import type { FeatureCollection } from "geojson";
import type { MonsoonFootprintCollection } from "../types/domain.ts";
import {
  computeFeatureCollectionBounds,
  sanitizeMonsoonFootprintCollection,
  type LngLatBoundsTuple,
} from "./geometry.ts";

export const EMPTY_MONSOON_FC: FeatureCollection = {
  type: "FeatureCollection",
  features: [],
};

export interface MonsoonGeoJsonSourceLike {
  setData: (data: FeatureCollection) => void;
}

export interface MonsoonMapLike {
  getSource: (id: string) => unknown;
  fitBounds: (
    bounds: LngLatBoundsTuple,
    options?: { padding?: number; maxZoom?: number; duration?: number }
  ) => void;
}

export function syncMonsoonFootprintOnMap(params: {
  map: MonsoonMapLike;
  selectedEventRef: string | null;
  monsoonFootprints: MonsoonFootprintCollection | null;
  lastFittedKey: string | null;
  sourceId?: string;
}): { nextFittedKey: string | null; didFitBounds: boolean; renderedCount: number } {
  const {
    map,
    selectedEventRef,
    monsoonFootprints,
    lastFittedKey,
    sourceId = "monsoon-footprint",
  } = params;

  const src = map.getSource(sourceId) as MonsoonGeoJsonSourceLike | undefined;
  if (!src || typeof src.setData !== "function") {
    return { nextFittedKey: lastFittedKey, didFitBounds: false, renderedCount: 0 };
  }

  if (!selectedEventRef || !monsoonFootprints) {
    src.setData(EMPTY_MONSOON_FC);
    return { nextFittedKey: null, didFitBounds: false, renderedCount: 0 };
  }

  const safeCollection = sanitizeMonsoonFootprintCollection(monsoonFootprints);
  src.setData(safeCollection);

  if (safeCollection.features.length === 0) {
    return { nextFittedKey: null, didFitBounds: false, renderedCount: 0 };
  }

  const bounds = computeFeatureCollectionBounds(safeCollection);
  if (!bounds) {
    return { nextFittedKey: null, didFitBounds: false, renderedCount: 0 };
  }

  const fitKey = `${selectedEventRef}:${safeCollection.features.length}`;
  if (lastFittedKey !== fitKey) {
    map.fitBounds(bounds, {
      padding: 56,
      maxZoom: 14.5,
      duration: 700,
    });
    return {
      nextFittedKey: fitKey,
      didFitBounds: true,
      renderedCount: safeCollection.features.length,
    };
  }

  return {
    nextFittedKey: lastFittedKey,
    didFitBounds: false,
    renderedCount: safeCollection.features.length,
  };
}
