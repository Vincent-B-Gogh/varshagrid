import type { Feature, FeatureCollection, Geometry } from "geojson";
import type { DetectionConfidence, HazardType } from "../types/domain";

export interface ParsedFloodGeoJson {
  collection: FeatureCollection<Geometry>;
  featureCount: number;
  hazardType: HazardType;
  fileName: string;
}

const VALID_CONFIDENCE = new Set<DetectionConfidence>([
  "verified",
  "inferred",
  "uncertain",
]);

export async function parseFloodGeoJsonFile(
  file: File,
  defaultHazard: HazardType,
  defaultConfidence: DetectionConfidence
): Promise<ParsedFloodGeoJson> {
  const text = await file.text();
  const parsed = JSON.parse(text) as FeatureCollection<Geometry>;

  if (
    !parsed ||
    parsed.type !== "FeatureCollection" ||
    !Array.isArray(parsed.features)
  ) {
    throw new Error("File must be a valid GeoJSON FeatureCollection.");
  }

  const polygonFeatures: Feature<Geometry>[] = parsed.features
    .filter(
      (f) =>
        f &&
        f.geometry &&
        (f.geometry.type === "Polygon" || f.geometry.type === "MultiPolygon")
    )
    .map((feature, idx) => {
      const props = (feature.properties ?? {}) as Record<string, unknown>;
      const rawConfidence =
        typeof props.confidence === "string" ? props.confidence.toLowerCase() : "";
      const confidence: DetectionConfidence = VALID_CONFIDENCE.has(
        rawConfidence as DetectionConfidence
      )
        ? (rawConfidence as DetectionConfidence)
        : defaultConfidence;

      const rawHazard =
        typeof props.hazardType === "string" ? props.hazardType.toLowerCase() : "";
      const hazardType: HazardType =
        rawHazard === "riverine" || rawHazard === "pluvial"
          ? rawHazard
          : defaultHazard;

      return {
        ...feature,
        id: idx + 1,
        properties: {
          ...props,
          hazardType,
          confidence,
          sourceLabel: `User-loaded GeoJSON (${file.name})`,
        },
      };
    });

  if (polygonFeatures.length === 0) {
    throw new Error(
      "No Polygon or MultiPolygon flood features found in uploaded GeoJSON."
    );
  }

  return {
    collection: {
      type: "FeatureCollection",
      features: polygonFeatures,
    },
    featureCount: polygonFeatures.length,
    hazardType: defaultHazard,
    fileName: file.name,
  };
}
