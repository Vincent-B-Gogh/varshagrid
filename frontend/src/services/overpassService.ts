import type { Feature, FeatureCollection, LineString, Point } from "geojson";
import { PUNE_OVERPASS_BBOX } from "../config/mapConfig";

interface OverpassNodeRef {
  lat: number;
  lon: number;
}

interface OverpassElement {
  type: "node" | "way" | "relation";
  id: number;
  lat?: number;
  lon?: number;
  center?: { lat: number; lon: number };
  geometry?: OverpassNodeRef[];
  tags?: Record<string, string>;
}

interface OverpassResponse {
  elements?: OverpassElement[];
}

export interface PuneOsmBundle {
  rivers: FeatureCollection<LineString>;
  roads: FeatureCollection<LineString>;
  facilities: FeatureCollection<Point>;
  fetchedAt: string;
}

const OVERPASS_QUERY = `
[out:json][timeout:25];
(
  way["waterway"~"^(river|canal)$"](${PUNE_OVERPASS_BBOX});
  way["highway"~"^(trunk|primary)$"](${PUNE_OVERPASS_BBOX});
);
out geom;
(
  nwr["amenity"~"^(hospital|clinic|fire_station|school)$"](${PUNE_OVERPASS_BBOX});
);
out center;
`.trim();

function approxJurisdictionFromCoord(lon: number, lat: number): "PMC" | "PCMC" {
  // Coarse display hint only when polygon containment isn't pre-computed;
  // Pavana/northern corridor roughly north of 18.585N & west of 73.85E is PCMC.
  if (lat >= 18.585 && lon <= 73.86) {
    return "PCMC";
  }
  return "PMC";
}

export async function fetchPuneOsmBaseLayers(
  overpassUrl: string,
  signal?: AbortSignal
): Promise<PuneOsmBundle> {
  const response = await fetch(overpassUrl, {
    method: "POST",
    headers: {
      "Content-Type": "application/x-www-form-urlencoded;charset=UTF-8",
    },
    body: `data=${encodeURIComponent(OVERPASS_QUERY)}`,
    signal,
  });

  if (!response.ok) {
    throw new Error(
      `Overpass API returned HTTP ${response.status} (${response.statusText || "error"})`
    );
  }

  const data = (await response.json()) as OverpassResponse;
  const elements = Array.isArray(data.elements) ? data.elements : [];

  const riverFeatures: Feature<LineString>[] = [];
  const roadFeatures: Feature<LineString>[] = [];
  const facilityFeatures: Feature<Point>[] = [];

  for (const el of elements) {
    const tags = el.tags ?? {};

    if (el.type === "way" && Array.isArray(el.geometry) && el.geometry.length >= 2) {
      const coords = el.geometry.map((pt) => [pt.lon, pt.lat]);
      const mid = el.geometry[Math.floor(el.geometry.length / 2)];
      const jurisdictionHint = approxJurisdictionFromCoord(mid.lon, mid.lat);

      if (tags.waterway === "river" || tags.waterway === "canal") {
        riverFeatures.push({
          type: "Feature",
          id: el.id,
          geometry: { type: "LineString", coordinates: coords },
          properties: {
            osmId: `${el.type}/${el.id}`,
            name: tags.name || tags["name:en"] || "Unnamed Waterway",
            waterway: tags.waterway,
            jurisdictionHint,
            provider: "OpenStreetMap (ODbL)",
          },
        });
      } else if (tags.highway === "trunk" || tags.highway === "primary") {
        roadFeatures.push({
          type: "Feature",
          id: el.id,
          geometry: { type: "LineString", coordinates: coords },
          properties: {
            osmId: `${el.type}/${el.id}`,
            name: tags.name || tags.ref || "Unnamed Arterial Road",
            highway: tags.highway,
            bridge: tags.bridge || "no",
            lanes: tags.lanes || null,
            jurisdictionHint,
            provider: "OpenStreetMap (ODbL)",
          },
        });
      }
      continue;
    }

    if (tags.amenity) {
      const lat = el.lat ?? el.center?.lat;
      const lon = el.lon ?? el.center?.lon;
      if (typeof lat === "number" && typeof lon === "number") {
        facilityFeatures.push({
          type: "Feature",
          id: el.id,
          geometry: { type: "Point", coordinates: [lon, lat] },
          properties: {
            osmId: `${el.type}/${el.id}`,
            name: tags.name || `Unnamed ${tags.amenity}`,
            amenity: tags.amenity,
            operator: tags.operator || null,
            addrSuburb: tags["addr:suburb"] || tags["addr:city"] || null,
            jurisdictionHint: approxJurisdictionFromCoord(lon, lat),
            provider: "OpenStreetMap (ODbL)",
          },
        });
      }
    }
  }

  return {
    rivers: { type: "FeatureCollection", features: riverFeatures },
    roads: { type: "FeatureCollection", features: roadFeatures },
    facilities: { type: "FeatureCollection", features: facilityFeatures },
    fetchedAt: new Date().toISOString(),
  };
}
