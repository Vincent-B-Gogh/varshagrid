import type { Feature, FeatureCollection, Geometry } from "geojson";
import type { JurisdictionId } from "../types/domain";

export interface WardDatasetResult {
  collection: FeatureCollection<Geometry>;
  count: number;
  jurisdiction: JurisdictionId;
  provider: string;
}

export async function loadWardGeoJson(
  url: string,
  jurisdiction: "PMC" | "PCMC",
  signal?: AbortSignal
): Promise<WardDatasetResult> {
  const response = await fetch(url, { signal });
  if (!response.ok) {
    throw new Error(`HTTP ${response.status} loading ${url}`);
  }
  const raw = (await response.json()) as FeatureCollection<Geometry>;
  if (!raw || raw.type !== "FeatureCollection" || !Array.isArray(raw.features)) {
    throw new Error(`Invalid GeoJSON FeatureCollection at ${url}`);
  }

  const normalizedFeatures: Feature<Geometry>[] = raw.features.map(
    (feature, idx) => {
      const props = (feature.properties ?? {}) as Record<string, unknown>;
      const rawName =
        typeof props.name === "string" && props.name.trim().length > 0
          ? props.name.trim()
          : `${jurisdiction} Ward ${idx + 1}`;
      return {
        ...feature,
        id: idx + 1,
        properties: {
          ...props,
          wardDisplayName: rawName,
          jurisdiction,
          provider: "DataMeet Pune_wards (CC BY-SA)",
        },
      };
    }
  );

  return {
    collection: {
      type: "FeatureCollection",
      features: normalizedFeatures,
    },
    count: normalizedFeatures.length,
    jurisdiction,
    provider: "DataMeet Pune_wards (CC BY-SA)",
  };
}
