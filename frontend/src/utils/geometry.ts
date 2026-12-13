import type { Feature, FeatureCollection, Geometry, Position } from "geojson";

const EARTH_RADIUS_M = 6371008.8;
const DEG_TO_RAD = Math.PI / 180;

/**
 * Computes approximate geodesic area of a ring in m² using the spherical excess
 * formula (Chamberlain & Duquette, 2007). Accurate to <0.5% at Pune latitudes.
 */
function ringAreaM2(coords: Position[]): number {
  if (coords.length < 3) return 0;
  let total = 0;
  const len = coords.length;
  for (let i = 0; i < len; i++) {
    const p1 = coords[i];
    const p2 = coords[(i + 1) % len];
    const lon1 = p1[0] * DEG_TO_RAD;
    const lat1 = p1[1] * DEG_TO_RAD;
    const lon2 = p2[0] * DEG_TO_RAD;
    const lat2 = p2[1] * DEG_TO_RAD;
    total += (lon2 - lon1) * (2 + Math.sin(lat1) + Math.sin(lat2));
  }
  return Math.abs((total * EARTH_RADIUS_M * EARTH_RADIUS_M) / 2);
}

function polygonAreaM2(rings: Position[][]): number {
  if (rings.length === 0) return 0;
  let area = ringAreaM2(rings[0]);
  for (let i = 1; i < rings.length; i++) {
    area -= ringAreaM2(rings[i]);
  }
  return Math.max(0, area);
}

export function computeGeometryAreaKm2(geometry: Geometry | null | undefined): number | null {
  if (!geometry) return null;
  if (geometry.type === "Polygon") {
    return Number((polygonAreaM2(geometry.coordinates) / 1e6).toFixed(2));
  }
  if (geometry.type === "MultiPolygon") {
    let sum = 0;
    for (const poly of geometry.coordinates) {
      sum += polygonAreaM2(poly);
    }
    return Number((sum / 1e6).toFixed(2));
  }
  return null;
}

export function computeGeometryCentroid(
  geometry: Geometry | null | undefined
): [number, number] | undefined {
  if (!geometry) return undefined;
  if (geometry.type === "Point") {
    return [
      Number(geometry.coordinates[0].toFixed(5)),
      Number(geometry.coordinates[1].toFixed(5)),
    ];
  }

  let minLon = Infinity;
  let maxLon = -Infinity;
  let minLat = Infinity;
  let maxLat = -Infinity;

  const visit = (pt: Position) => {
    if (pt[0] < minLon) minLon = pt[0];
    if (pt[0] > maxLon) maxLon = pt[0];
    if (pt[1] < minLat) minLat = pt[1];
    if (pt[1] > maxLat) maxLat = pt[1];
  };

  if (geometry.type === "LineString") {
    geometry.coordinates.forEach(visit);
  } else if (geometry.type === "MultiLineString") {
    geometry.coordinates.forEach((line) => line.forEach(visit));
  } else if (geometry.type === "Polygon") {
    geometry.coordinates[0]?.forEach(visit);
  } else if (geometry.type === "MultiPolygon") {
    geometry.coordinates.forEach((poly) => poly[0]?.forEach(visit));
  }

  if (!Number.isFinite(minLon)) return undefined;
  return [
    Number(((minLon + maxLon) / 2).toFixed(5)),
    Number(((minLat + maxLat) / 2).toFixed(5)),
  ];
}

function pointInRing(lon: number, lat: number, ring: Position[]): boolean {
  let inside = false;
  for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
    const xi = ring[i][0];
    const yi = ring[i][1];
    const xj = ring[j][0];
    const yj = ring[j][1];
    const intersects =
      yi > lat !== yj > lat &&
      lon < ((xj - xi) * (lat - yi)) / (yj - yi + 1e-15) + xi;
    if (intersects) inside = !inside;
  }
  return inside;
}

function pointInPolygonCoords(
  lon: number,
  lat: number,
  rings: Position[][]
): boolean {
  if (rings.length === 0 || !pointInRing(lon, lat, rings[0])) return false;
  for (let i = 1; i < rings.length; i++) {
    if (pointInRing(lon, lat, rings[i])) return false;
  }
  return true;
}

export function pointInGeometry(
  lon: number,
  lat: number,
  geometry: Geometry
): boolean {
  if (geometry.type === "Polygon") {
    return pointInPolygonCoords(lon, lat, geometry.coordinates);
  }
  if (geometry.type === "MultiPolygon") {
    return geometry.coordinates.some((poly) =>
      pointInPolygonCoords(lon, lat, poly)
    );
  }
  return false;
}

export interface WardFacilityBreakdown {
  total: number;
  hospitalsAndClinics: number;
  schools: number;
  fireStations: number;
}

export function countFacilitiesInFeature(
  wardFeature: Feature<Geometry> | undefined,
  facilities: FeatureCollection | null
): WardFacilityBreakdown | null {
  if (!wardFeature || !wardFeature.geometry || !facilities) return null;
  let hospitalsAndClinics = 0;
  let schools = 0;
  let fireStations = 0;

  for (const f of facilities.features) {
    if (f.geometry?.type !== "Point") continue;
    const [lon, lat] = f.geometry.coordinates;
    if (!pointInGeometry(lon, lat, wardFeature.geometry)) continue;
    const amenity = f.properties?.amenity;
    if (amenity === "hospital" || amenity === "clinic") hospitalsAndClinics += 1;
    else if (amenity === "school") schools += 1;
    else if (amenity === "fire_station") fireStations += 1;
  }

  return {
    total: hospitalsAndClinics + schools + fireStations,
    hospitalsAndClinics,
    schools,
    fireStations,
  };
}

export type LngLatBoundsTuple = [[number, number], [number, number]];

export function isValidWgs84Position(pos: unknown): pos is Position {
  if (!Array.isArray(pos) || pos.length < 2) return false;
  const lon = pos[0];
  const lat = pos[1];
  return (
    typeof lon === "number" &&
    typeof lat === "number" &&
    Number.isFinite(lon) &&
    Number.isFinite(lat) &&
    lon >= -180 &&
    lon <= 180 &&
    lat >= -90 &&
    lat <= 90
  );
}

function isValidPolygonRings(rings: unknown): rings is Position[][] {
  if (!Array.isArray(rings) || rings.length === 0) return false;
  return rings.every(
    (ring) =>
      Array.isArray(ring) &&
      ring.length >= 4 &&
      ring.every((pos) => isValidWgs84Position(pos))
  );
}

export function isValidPolygonGeometry(geometry: Geometry | null | undefined): boolean {
  if (!geometry) return false;
  if (geometry.type === "Polygon") {
    return isValidPolygonRings(geometry.coordinates);
  }
  if (geometry.type === "MultiPolygon") {
    return (
      Array.isArray(geometry.coordinates) &&
      geometry.coordinates.length > 0 &&
      geometry.coordinates.every((poly) => isValidPolygonRings(poly))
    );
  }
  return false;
}

export function sanitizeMonsoonFootprintCollection(
  collection: FeatureCollection | null | undefined
): FeatureCollection {
  if (!collection || collection.type !== "FeatureCollection" || !Array.isArray(collection.features)) {
    return { type: "FeatureCollection", features: [] };
  }
  return {
    type: "FeatureCollection",
    features: collection.features.filter(
      (feat) =>
        feat &&
        feat.type === "Feature" &&
        isValidPolygonGeometry(feat.geometry)
    ),
  };
}

export function computeFeatureCollectionBounds(
  collection: FeatureCollection | null | undefined
): LngLatBoundsTuple | null {
  if (!collection || collection.type !== "FeatureCollection" || !Array.isArray(collection.features)) {
    return null;
  }

  let minLon = Infinity;
  let minLat = Infinity;
  let maxLon = -Infinity;
  let maxLat = -Infinity;

  const visitPos = (pos: unknown) => {
    if (!isValidWgs84Position(pos)) return;
    const [lon, lat] = pos;
    if (lon < minLon) minLon = lon;
    if (lon > maxLon) maxLon = lon;
    if (lat < minLat) minLat = lat;
    if (lat > maxLat) maxLat = lat;
  };

  for (const feat of collection.features) {
    const geom = feat?.geometry;
    if (!geom) continue;
    if (geom.type === "Polygon") {
      geom.coordinates.forEach((ring) => ring.forEach(visitPos));
    } else if (geom.type === "MultiPolygon") {
      geom.coordinates.forEach((poly) => poly.forEach((ring) => ring.forEach(visitPos)));
    }
  }

  if (
    !Number.isFinite(minLon) ||
    !Number.isFinite(minLat) ||
    !Number.isFinite(maxLon) ||
    !Number.isFinite(maxLat)
  ) {
    return null;
  }

  return [
    [minLon, minLat],
    [maxLon, maxLat],
  ];
}
