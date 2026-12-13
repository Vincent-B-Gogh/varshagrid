import type { Feature, FeatureCollection, Geometry } from "geojson";
import maplibregl, { type GeoJSONSource, type MapGeoJSONFeature } from "maplibre-gl";
import { useEffect, useRef, useState } from "react";
import { env } from "../../config/env";
import {
  HAZARD_COLORS,
  JURISDICTION_VIEWS,
  PUNE_CENTER,
} from "../../config/mapConfig";
import type {
  DetectionConfidence,
  HazardType,
  JurisdictionId,
  MonsoonFootprintCollection,
} from "../../types/domain";
import type {
  InspectedFeature,
  LayerDataState,
  LayerId,
  MapLayerConfig,
} from "../../types/map";
import {
  computeGeometryAreaKm2,
  computeGeometryCentroid,
  countFacilitiesInFeature,
} from "../../utils/geometry";
import { syncMonsoonFootprintOnMap } from "../../utils/monsoonMapSync";

interface PuneMapProps {
  jurisdiction: JurisdictionId;
  layers: MapLayerConfig[];
  layerData: LayerDataState;
  isEffectiveVisible: (layer: MapLayerConfig) => boolean;
  onSelectFeature: (feature: InspectedFeature) => void;
  onSelectComplaintId: (complaintId: number) => void;
  selectedComplaintId: number | null;
  focusedCoords: [number, number] | null; // [lon, lat]
  pickMode: boolean;
  pickedCoords: [number, number] | null; // [lon, lat]
  onPickLocation: (coords: [number, number]) => void;
  selectedMonsoonEventRef: string | null;
  monsoonFootprints: MonsoonFootprintCollection | null;
}

const EMPTY_FC: FeatureCollection = {
  type: "FeatureCollection",
  features: [],
};

const OFFLINE_FALLBACK_STYLE: maplibregl.StyleSpecification = {
  version: 8,
  sources: {},
  layers: [
    {
      id: "offline-background",
      type: "background",
      paint: { "background-color": "#070b11" },
    },
  ],
};

function findFullFeature(
  collection: FeatureCollection | null,
  rendered: MapGeoJSONFeature
): Feature<Geometry> | undefined {
  if (!collection) return undefined;
  const renderedId = rendered.id;
  if (renderedId !== undefined && renderedId !== null) {
    const byId = collection.features.find(
      (f) => String(f.id) === String(renderedId)
    );
    if (byId) return byId;
  }
  const renderedName = rendered.properties?.name;
  if (renderedName) {
    return collection.features.find((f) => f.properties?.name === renderedName);
  }
  return undefined;
}

function toInspectedFeature(
  feat: MapGeoJSONFeature,
  layerId: LayerId,
  layerData: LayerDataState
): { inspected: InspectedFeature; highlightCollection: FeatureCollection } {
  const props = (feat.properties ?? {}) as Record<
    string,
    string | number | boolean | null
  >;

  if (layerId === "wards-pmc" || layerId === "wards-pcmc") {
    const jur = layerId === "wards-pmc" ? "PMC" : "PCMC";
    const sourceCol = jur === "PMC" ? layerData.pmcWards : layerData.pcmcWards;
    const fullFeat = findFullFeature(sourceCol, feat);
    const geom = fullFeat?.geometry ?? feat.geometry;
    const areaKm2 = computeGeometryAreaKm2(geom);
    const centroid = computeGeometryCentroid(geom);
    const wardFacilities = countFacilitiesInFeature(
      fullFeat ??
        ({
          type: "Feature",
          geometry: geom,
          properties: props,
        } as Feature<Geometry>),
      layerData.facilities
    );

    const highlightCollection: FeatureCollection = fullFeat
      ? { type: "FeatureCollection", features: [fullFeat] }
      : EMPTY_FC;

    return {
      inspected: {
        id: String(feat.id ?? props.name ?? layerId),
        layerId,
        layerLabel:
          jur === "PMC" ? "PMC Administrative Ward" : "PCMC Electoral Ward",
        title: String(props.wardDisplayName ?? props.name ?? "Ward"),
        subtitle:
          jur === "PMC"
            ? "Pune Municipal Corporation"
            : `Pimpri-Chinchwad Municipal Corporation${
                props.zone ? ` · Zone ${props.zone}` : ""
              }`,
        jurisdiction: jur,
        geometryType: geom.type,
        areaKm2,
        coordinates: centroid,
        wardFacilities,
        provider: String(props.provider ?? "DataMeet Pune_wards (CC BY-SA)"),
        properties: props,
      },
      highlightCollection,
    };
  }

  if (layerId === "rivers") {
    const fullFeat = findFullFeature(layerData.rivers, feat);
    const geom = fullFeat?.geometry ?? feat.geometry;
    return {
      inspected: {
        id: String(props.osmId ?? feat.id ?? "river"),
        layerId,
        layerLabel: "River / Canal Corridor",
        title: String(props.name ?? "Unnamed Waterway"),
        subtitle: `OSM waterway=${props.waterway ?? "river"}`,
        jurisdiction: (props.jurisdictionHint as JurisdictionId) || "PMR",
        geometryType: geom.type,
        coordinates: computeGeometryCentroid(geom),
        provider: String(props.provider ?? "OpenStreetMap (ODbL)"),
        properties: props,
      },
      highlightCollection: EMPTY_FC,
    };
  }

  if (layerId === "roads") {
    const fullFeat = findFullFeature(layerData.roads, feat);
    const geom = fullFeat?.geometry ?? feat.geometry;
    return {
      inspected: {
        id: String(props.osmId ?? feat.id ?? "road"),
        layerId,
        layerLabel: "Arterial Road / Crossing",
        title: String(props.name ?? "Unnamed Arterial Road"),
        subtitle: `OSM highway=${props.highway ?? "primary"}${
          props.bridge === "yes" ? " · Bridge segment" : ""
        }`,
        jurisdiction: (props.jurisdictionHint as JurisdictionId) || "PMR",
        geometryType: geom.type,
        coordinates: computeGeometryCentroid(geom),
        provider: String(props.provider ?? "OpenStreetMap (ODbL)"),
        properties: props,
      },
      highlightCollection: EMPTY_FC,
    };
  }

  if (layerId === "facilities") {
    return {
      inspected: {
        id: String(props.osmId ?? feat.id ?? "facility"),
        layerId,
        layerLabel: "Critical Facility",
        title: String(props.name ?? "Unnamed Facility"),
        subtitle: `OSM amenity=${props.amenity ?? "facility"}`,
        jurisdiction: (props.jurisdictionHint as JurisdictionId) || "PMR",
        geometryType: feat.geometry.type,
        coordinates: computeGeometryCentroid(feat.geometry),
        provider: String(props.provider ?? "OpenStreetMap (ODbL)"),
        properties: props,
      },
      highlightCollection: EMPTY_FC,
    };
  }

  const hazardType: HazardType =
    layerId === "flood-pluvial" ? "pluvial" : "riverine";
  const sourceCol =
    hazardType === "pluvial" ? layerData.floodPluvial : layerData.floodRiverine;
  const fullFeat = findFullFeature(sourceCol, feat);
  const geom = fullFeat?.geometry ?? feat.geometry;
  const confidence = (props.confidence as DetectionConfidence) || "inferred";
  return {
    inspected: {
      id: String(feat.id ?? layerId),
      layerId,
      layerLabel:
        hazardType === "riverine"
          ? "Riverine Flood Extent"
          : "Pluvial Waterlogging",
      title:
        hazardType === "riverine"
          ? "Riverine Inundation Polygon"
          : "Pluvial Waterlogging Polygon",
      subtitle: String(props.sourceLabel ?? "User-loaded GeoJSON"),
      jurisdiction: "PMR",
      geometryType: geom.type,
      areaKm2: computeGeometryAreaKm2(geom),
      coordinates: computeGeometryCentroid(geom),
      provider: String(props.sourceLabel ?? "User-loaded GeoJSON"),
      hazardType,
      confidence,
      properties: props,
    },
    highlightCollection: EMPTY_FC,
  };
}

export function PuneMap({
  jurisdiction,
  layers,
  layerData,
  isEffectiveVisible,
  onSelectFeature,
  onSelectComplaintId,
  selectedComplaintId,
  focusedCoords,
  pickMode,
  pickedCoords,
  onPickLocation,
  selectedMonsoonEventRef,
  monsoonFootprints,
}: PuneMapProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<maplibregl.Map | null>(null);
  const lastFittedMonsoonKeyRef = useRef<string | null>(null);
  const [styleReady, setStyleReady] = useState(false);
  const [basemapFallback, setBasemapFallback] = useState(false);

  const onSelectRef = useRef(onSelectFeature);
  onSelectRef.current = onSelectFeature;

  const onSelectComplaintRef = useRef(onSelectComplaintId);
  onSelectComplaintRef.current = onSelectComplaintId;

  const onPickLocationRef = useRef(onPickLocation);
  onPickLocationRef.current = onPickLocation;

  const pickModeRef = useRef(pickMode);
  pickModeRef.current = pickMode;

  const layerDataRef = useRef(layerData);
  layerDataRef.current = layerData;

  // Initialize MapLibre instance + ResizeObserver
  useEffect(() => {
    const container = containerRef.current;
    if (!container || mapRef.current) return;

    const map = new maplibregl.Map({
      container,
      style: env.mapStyleUrl,
      center: PUNE_CENTER,
      zoom: JURISDICTION_VIEWS.PMC.zoom,
      attributionControl: false,
    });

    map.addControl(
      new maplibregl.AttributionControl({
        customAttribution: `${env.mapAttribution} | Wards: DataMeet CC BY-SA`,
        compact: false,
      }),
      "bottom-right"
    );
    map.addControl(new maplibregl.NavigationControl(), "top-right");
    map.addControl(
      new maplibregl.ScaleControl({ maxWidth: 120, unit: "metric" }),
      "bottom-right"
    );

    const registerOperationalLayers = () => {
      if (map.getSource("wards-pmc")) return;

      map.addSource("wards-pmc", { type: "geojson", data: EMPTY_FC });
      map.addSource("wards-pcmc", { type: "geojson", data: EMPTY_FC });
      map.addSource("selected-ward", { type: "geojson", data: EMPTY_FC });
      map.addSource("rivers", { type: "geojson", data: EMPTY_FC });
      map.addSource("roads", { type: "geojson", data: EMPTY_FC });
      map.addSource("facilities", { type: "geojson", data: EMPTY_FC });
      map.addSource("flood-riverine", { type: "geojson", data: EMPTY_FC });
      map.addSource("flood-pluvial", { type: "geojson", data: EMPTY_FC });
      map.addSource("monsoon-footprint", { type: "geojson", data: EMPTY_FC });
      map.addSource("civiceye-complaints", { type: "geojson", data: EMPTY_FC });
      map.addSource("civiceye-selected", { type: "geojson", data: EMPTY_FC });
      map.addSource("civiceye-pick-pin", { type: "geojson", data: EMPTY_FC });

      // 1. PMC & PCMC Wards
      map.addLayer({
        id: "wards-pmc-fill",
        type: "fill",
        source: "wards-pmc",
        paint: {
          "fill-color": "#38bdf8",
          "fill-opacity": 0.05,
        },
      });
      map.addLayer({
        id: "wards-pmc-line",
        type: "line",
        source: "wards-pmc",
        paint: {
          "line-color": "#38bdf8",
          "line-width": 1.6,
          "line-opacity": 0.85,
        },
      });

      map.addLayer({
        id: "wards-pcmc-fill",
        type: "fill",
        source: "wards-pcmc",
        paint: {
          "fill-color": "#2dd4bf",
          "fill-opacity": 0.045,
        },
      });
      map.addLayer({
        id: "wards-pcmc-line",
        type: "line",
        source: "wards-pcmc",
        paint: {
          "line-color": "#2dd4bf",
          "line-width": 1.35,
          "line-dasharray": [4, 2],
          "line-opacity": 0.8,
        },
      });

      map.addLayer({
        id: "selected-ward-fill",
        type: "fill",
        source: "selected-ward",
        paint: {
          "fill-color": "#f8fafc",
          "fill-opacity": 0.1,
        },
      });
      map.addLayer({
        id: "selected-ward-line",
        type: "line",
        source: "selected-ward",
        paint: {
          "line-color": "#f8fafc",
          "line-width": 2.4,
          "line-opacity": 0.95,
        },
      });

      // 2. Rivers & canals
      map.addLayer({
        id: "rivers-line",
        type: "line",
        source: "rivers",
        paint: {
          "line-color": "#0ea5e9",
          "line-width": ["match", ["get", "waterway"], "river", 2.6, 1.4],
          "line-opacity": 0.9,
        },
      });

      // 3. Arterial roads
      map.addLayer({
        id: "roads-line",
        type: "line",
        source: "roads",
        paint: {
          "line-color": [
            "case",
            ["==", ["get", "bridge"], "yes"],
            "#f59e0b",
            "#64748b",
          ],
          "line-width": ["case", ["==", ["get", "bridge"], "yes"], 2.2, 1.2],
          "line-opacity": 0.72,
        },
      });

      // 4. Riverine flood extent
      const riv = HAZARD_COLORS.riverine;
      map.addLayer({
        id: "flood-riverine-verified-fill",
        type: "fill",
        source: "flood-riverine",
        filter: ["==", ["get", "confidence"], "verified"],
        paint: { "fill-color": riv.verifiedFill, "fill-opacity": 0.45 },
      });
      map.addLayer({
        id: "flood-riverine-verified-line",
        type: "line",
        source: "flood-riverine",
        filter: ["==", ["get", "confidence"], "verified"],
        paint: { "line-color": riv.verifiedStroke, "line-width": 1.8 },
      });
      map.addLayer({
        id: "flood-riverine-inferred-fill",
        type: "fill",
        source: "flood-riverine",
        filter: ["==", ["get", "confidence"], "inferred"],
        paint: { "fill-color": riv.inferredFill, "fill-opacity": 0.28 },
      });
      map.addLayer({
        id: "flood-riverine-inferred-line",
        type: "line",
        source: "flood-riverine",
        filter: ["==", ["get", "confidence"], "inferred"],
        paint: {
          "line-color": riv.inferredStroke,
          "line-width": 1.4,
          "line-dasharray": [4, 3],
        },
      });
      map.addLayer({
        id: "flood-riverine-uncertain-fill",
        type: "fill",
        source: "flood-riverine",
        filter: ["==", ["get", "confidence"], "uncertain"],
        paint: { "fill-color": riv.uncertainFill, "fill-opacity": 0.18 },
      });
      map.addLayer({
        id: "flood-riverine-uncertain-line",
        type: "line",
        source: "flood-riverine",
        filter: ["==", ["get", "confidence"], "uncertain"],
        paint: {
          "line-color": riv.uncertainStroke,
          "line-width": 1.2,
          "line-dasharray": [1.5, 2.5],
        },
      });

      // 5. Pluvial waterlogging
      const plv = HAZARD_COLORS.pluvial;
      map.addLayer({
        id: "flood-pluvial-verified-fill",
        type: "fill",
        source: "flood-pluvial",
        filter: ["==", ["get", "confidence"], "verified"],
        paint: { "fill-color": plv.verifiedFill, "fill-opacity": 0.48 },
      });
      map.addLayer({
        id: "flood-pluvial-verified-line",
        type: "line",
        source: "flood-pluvial",
        filter: ["==", ["get", "confidence"], "verified"],
        paint: { "line-color": plv.verifiedStroke, "line-width": 1.8 },
      });
      map.addLayer({
        id: "flood-pluvial-inferred-fill",
        type: "fill",
        source: "flood-pluvial",
        filter: ["==", ["get", "confidence"], "inferred"],
        paint: { "fill-color": plv.inferredFill, "fill-opacity": 0.3 },
      });
      map.addLayer({
        id: "flood-pluvial-inferred-line",
        type: "line",
        source: "flood-pluvial",
        filter: ["==", ["get", "confidence"], "inferred"],
        paint: {
          "line-color": plv.inferredStroke,
          "line-width": 1.4,
          "line-dasharray": [4, 3],
        },
      });
      map.addLayer({
        id: "flood-pluvial-uncertain-fill",
        type: "fill",
        source: "flood-pluvial",
        filter: ["==", ["get", "confidence"], "uncertain"],
        paint: { "fill-color": plv.uncertainFill, "fill-opacity": 0.2 },
      });
      map.addLayer({
        id: "flood-pluvial-uncertain-line",
        type: "line",
        source: "flood-pluvial",
        filter: ["==", ["get", "confidence"], "uncertain"],
        paint: {
          "line-color": plv.uncertainStroke,
          "line-width": 1.3,
          "line-dasharray": [1.5, 2.5],
        },
      });

      // 5b. Selected Monsoon Memory Historical Footprint Overlay
      map.addLayer({
        id: "monsoon-footprint-verified-fill",
        type: "fill",
        source: "monsoon-footprint",
        filter: ["==", ["get", "verification_status"], "VERIFIED"],
        paint: {
          "fill-color": "#d97706",
          "fill-opacity": 0.36,
        },
      });
      map.addLayer({
        id: "monsoon-footprint-verified-line",
        type: "line",
        source: "monsoon-footprint",
        filter: ["==", ["get", "verification_status"], "VERIFIED"],
        paint: {
          "line-color": "#fbbf24",
          "line-width": 2.2,
        },
      });
      map.addLayer({
        id: "monsoon-footprint-unverified-fill",
        type: "fill",
        source: "monsoon-footprint",
        filter: ["!=", ["get", "verification_status"], "VERIFIED"],
        paint: {
          "fill-color": "#f59e0b",
          "fill-opacity": 0.18,
        },
      });
      map.addLayer({
        id: "monsoon-footprint-unverified-line",
        type: "line",
        source: "monsoon-footprint",
        filter: ["!=", ["get", "verification_status"], "VERIFIED"],
        paint: {
          "line-color": "#fcd34d",
          "line-width": 1.6,
          "line-dasharray": [4, 3],
        },
      });

      // 6. Critical facilities
      map.addLayer({
        id: "facilities-circle",
        type: "circle",
        source: "facilities",
        paint: {
          "circle-radius": [
            "match",
            ["get", "amenity"],
            "hospital",
            4.5,
            "fire_station",
            5,
            3.2,
          ],
          "circle-color": [
            "match",
            ["get", "amenity"],
            "hospital",
            "#f43f5e",
            "clinic",
            "#fb7185",
            "fire_station",
            "#f97316",
            "school",
            "#f59e0b",
            "#cbd5e1",
          ],
          "circle-stroke-color": "#070b11",
          "circle-stroke-width": 1,
          "circle-opacity": 0.92,
        },
      });

      // 7. CivicEye citizen complaint pins + selected highlight + pick target
      map.addLayer({
        id: "civiceye-complaints-circle",
        type: "circle",
        source: "civiceye-complaints",
        paint: {
          "circle-radius": [
            "match",
            ["get", "severity"],
            "CRITICAL",
            7,
            "HIGH",
            6,
            "MEDIUM",
            5.2,
            4.5,
          ],
          "circle-color": [
            "case",
            ["in", ["get", "status"], ["literal", ["RESOLVED", "REJECTED"]]],
            "#64748b",
            [
              "match",
              ["get", "severity"],
              "CRITICAL",
              "#ef4444",
              "HIGH",
              "#f97316",
              "MEDIUM",
              "#f59e0b",
              "#38bdf8",
            ],
          ],
          "circle-stroke-color": "#f8fafc",
          "circle-stroke-width": 1.4,
          "circle-opacity": 0.95,
        },
      });

      map.addLayer({
        id: "civiceye-selected-ring",
        type: "circle",
        source: "civiceye-selected",
        paint: {
          "circle-radius": 12,
          "circle-color": "rgba(56, 189, 248, 0.14)",
          "circle-stroke-color": "#38bdf8",
          "circle-stroke-width": 2,
        },
      });

      map.addLayer({
        id: "civiceye-pick-pin-ring",
        type: "circle",
        source: "civiceye-pick-pin",
        paint: {
          "circle-radius": 11,
          "circle-color": "rgba(56, 189, 248, 0.2)",
          "circle-stroke-color": "#38bdf8",
          "circle-stroke-width": 2,
        },
      });
      map.addLayer({
        id: "civiceye-pick-pin-dot",
        type: "circle",
        source: "civiceye-pick-pin",
        paint: {
          "circle-radius": 4,
          "circle-color": "#f8fafc",
        },
      });

      const clickableLayers: Array<{ mapLayer: string; layerId: LayerId }> = [
        { mapLayer: "civiceye-complaints-circle", layerId: "civiceye-complaints" },
        { mapLayer: "facilities-circle", layerId: "facilities" },
        { mapLayer: "flood-pluvial-verified-fill", layerId: "flood-pluvial" },
        { mapLayer: "flood-pluvial-inferred-fill", layerId: "flood-pluvial" },
        { mapLayer: "flood-pluvial-uncertain-fill", layerId: "flood-pluvial" },
        { mapLayer: "flood-riverine-verified-fill", layerId: "flood-riverine" },
        { mapLayer: "flood-riverine-inferred-fill", layerId: "flood-riverine" },
        { mapLayer: "flood-riverine-uncertain-fill", layerId: "flood-riverine" },
        { mapLayer: "rivers-line", layerId: "rivers" },
        { mapLayer: "roads-line", layerId: "roads" },
        { mapLayer: "wards-pmc-fill", layerId: "wards-pmc" },
        { mapLayer: "wards-pcmc-fill", layerId: "wards-pcmc" },
      ];

      map.on("click", (e) => {
        if (pickModeRef.current) {
          onPickLocationRef.current([
            Number(e.lngLat.lng.toFixed(6)),
            Number(e.lngLat.lat.toFixed(6)),
          ]);
          return;
        }

        const layerNames = clickableLayers
          .map((c) => c.mapLayer)
          .filter((name) => Boolean(map.getLayer(name)));
        const hits = map.queryRenderedFeatures(e.point, { layers: layerNames });
        if (hits.length > 0) {
          const top = hits[0];
          const mapping = clickableLayers.find(
            (c) => c.mapLayer === top.layer.id
          );
          if (!mapping) return;

          if (mapping.layerId === "civiceye-complaints") {
            const cid = Number(top.properties?.complaintId ?? top.id);
            if (Number.isFinite(cid)) {
              onSelectComplaintRef.current(cid);
            }
            return;
          }

          const { inspected, highlightCollection } = toInspectedFeature(
            top,
            mapping.layerId,
            layerDataRef.current
          );
          const hlSrc = map.getSource("selected-ward") as
            | GeoJSONSource
            | undefined;
          hlSrc?.setData(highlightCollection);
          onSelectRef.current(inspected);
        }
      });

      for (const { mapLayer } of clickableLayers) {
        map.on("mouseenter", mapLayer, () => {
          if (!pickModeRef.current) {
            map.getCanvas().style.cursor = "pointer";
          }
        });
        map.on("mouseleave", mapLayer, () => {
          map.getCanvas().style.cursor = pickModeRef.current ? "crosshair" : "";
        });
      }

      setStyleReady(true);
    };

    map.on("load", registerOperationalLayers);
    map.on("error", (ev) => {
      if (!map.isStyleLoaded() && ev.error) {
        setBasemapFallback(true);
        map.setStyle(OFFLINE_FALLBACK_STYLE);
        map.once("style.load", registerOperationalLayers);
      }
    });

    const observer = new ResizeObserver(() => {
      map.resize();
    });
    observer.observe(container);

    mapRef.current = map;
    return () => {
      observer.disconnect();
      map.remove();
      mapRef.current = null;
    };
  }, []);

  // Update cursor when pickMode toggles
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;
    map.getCanvas().style.cursor = pickMode ? "crosshair" : "";
  }, [pickMode]);

  // Fly to selected jurisdiction
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;
    const target = JURISDICTION_VIEWS[jurisdiction];
    map.flyTo({
      center: target.center,
      zoom: target.zoom,
      duration: 650,
    });
  }, [jurisdiction]);

  // Fly to focused complaint coordinates when selected in queue
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !focusedCoords) return;
    map.flyTo({
      center: focusedCoords,
      zoom: Math.max(map.getZoom(), 14),
      duration: 650,
    });
  }, [focusedCoords]);

  // Sync GeoJSON data into sources
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !styleReady) return;

    const updates: Array<[string, FeatureCollection | null]> = [
      ["wards-pmc", layerData.pmcWards],
      ["wards-pcmc", layerData.pcmcWards],
      ["rivers", layerData.rivers],
      ["roads", layerData.roads],
      ["facilities", layerData.facilities],
      ["civiceye-complaints", layerData.complaints],
      ["flood-riverine", layerData.floodRiverine],
      ["flood-pluvial", layerData.floodPluvial],
    ];

    for (const [sourceId, fc] of updates) {
      const src = map.getSource(sourceId) as GeoJSONSource | undefined;
      if (src) {
        src.setData(fc ?? EMPTY_FC);
      }
    }
  }, [layerData, styleReady]);

  // Highlight selected complaint on map
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !styleReady) return;
    const src = map.getSource("civiceye-selected") as GeoJSONSource | undefined;
    if (!src) return;
    if (selectedComplaintId === null || !layerData.complaints) {
      src.setData(EMPTY_FC);
      return;
    }
    const match = layerData.complaints.features.find(
      (f) => Number(f.properties?.complaintId ?? f.id) === selectedComplaintId
    );
    src.setData(
      match ? { type: "FeatureCollection", features: [match] } : EMPTY_FC
    );
  }, [selectedComplaintId, layerData.complaints, styleReady]);

  // Sync selected Monsoon Memory event footprints and fit viewport when valid
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !styleReady) return;
    const { nextFittedKey } = syncMonsoonFootprintOnMap({
      map,
      selectedEventRef: selectedMonsoonEventRef,
      monsoonFootprints,
      lastFittedKey: lastFittedMonsoonKeyRef.current,
    });
    lastFittedMonsoonKeyRef.current = nextFittedKey;
  }, [monsoonFootprints, selectedMonsoonEventRef, styleReady]);

  // Display temporary pick pin on map
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !styleReady) return;
    const src = map.getSource("civiceye-pick-pin") as GeoJSONSource | undefined;
    if (!src) return;
    if (!pickedCoords) {
      src.setData(EMPTY_FC);
      return;
    }
    src.setData({
      type: "FeatureCollection",
      features: [
        {
          type: "Feature",
          geometry: { type: "Point", coordinates: pickedCoords },
          properties: {},
        },
      ],
    });
  }, [pickedCoords, styleReady]);

  // Sync visibility, jurisdiction emphasis & opacity
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !styleReady) return;

    const setVis = (mapLayerId: string, visible: boolean) => {
      if (map.getLayer(mapLayerId)) {
        map.setLayoutProperty(
          mapLayerId,
          "visibility",
          visible ? "visible" : "none"
        );
      }
    };

    const layerMap = new Map(layers.map((l) => [l.id, l]));

    const pmc = layerMap.get("wards-pmc");
    if (pmc) {
      const vis = isEffectiveVisible(pmc) && jurisdiction !== "PCMC";
      setVis("wards-pmc-fill", vis);
      setVis("wards-pmc-line", vis);
      if (map.getLayer("wards-pmc-line")) {
        map.setPaintProperty("wards-pmc-line", "line-opacity", pmc.opacity);
      }
    }

    const pcmc = layerMap.get("wards-pcmc");
    if (pcmc) {
      const vis = isEffectiveVisible(pcmc) && jurisdiction !== "PMC";
      setVis("wards-pcmc-fill", vis);
      setVis("wards-pcmc-line", vis);
      if (map.getLayer("wards-pcmc-line")) {
        map.setPaintProperty("wards-pcmc-line", "line-opacity", pcmc.opacity);
      }
    }

    const rivers = layerMap.get("rivers");
    if (rivers) {
      setVis("rivers-line", isEffectiveVisible(rivers));
      if (map.getLayer("rivers-line")) {
        map.setPaintProperty("rivers-line", "line-opacity", rivers.opacity);
      }
    }

    const roads = layerMap.get("roads");
    if (roads) {
      setVis("roads-line", isEffectiveVisible(roads));
      if (map.getLayer("roads-line")) {
        map.setPaintProperty("roads-line", "line-opacity", roads.opacity);
      }
    }

    const facilities = layerMap.get("facilities");
    if (facilities) {
      setVis("facilities-circle", isEffectiveVisible(facilities));
      if (map.getLayer("facilities-circle")) {
        map.setPaintProperty(
          "facilities-circle",
          "circle-opacity",
          facilities.opacity
        );
      }
    }

    const civic = layerMap.get("civiceye-complaints");
    if (civic) {
      const vis = isEffectiveVisible(civic);
      setVis("civiceye-complaints-circle", vis);
      setVis("civiceye-selected-ring", vis);
      if (map.getLayer("civiceye-complaints-circle")) {
        map.setPaintProperty(
          "civiceye-complaints-circle",
          "circle-opacity",
          civic.opacity
        );
      }
    }

    const riv = layerMap.get("flood-riverine");
    if (riv) {
      const vis = isEffectiveVisible(riv);
      for (const suffix of [
        "verified-fill",
        "verified-line",
        "inferred-fill",
        "inferred-line",
        "uncertain-fill",
        "uncertain-line",
      ]) {
        setVis(`flood-riverine-${suffix}`, vis);
      }
    }

    const plv = layerMap.get("flood-pluvial");
    if (plv) {
      const vis = isEffectiveVisible(plv);
      for (const suffix of [
        "verified-fill",
        "verified-line",
        "inferred-fill",
        "inferred-line",
        "uncertain-fill",
        "uncertain-line",
      ]) {
        setVis(`flood-pluvial-${suffix}`, vis);
      }
    }
  }, [layers, jurisdiction, isEffectiveVisible, styleReady]);

  return (
    <div style={{ position: "relative", flex: 1, minWidth: 0, height: "100%" }}>
      <div ref={containerRef} style={{ width: "100%", height: "100%" }} />

      {pickMode && (
        <div
          className="mono"
          style={{
            position: "absolute",
            top: "10px",
            left: "50%",
            transform: "translateX(-50%)",
            zIndex: 13,
            backgroundColor: "rgba(13, 19, 29, 0.94)",
            border: "1px solid var(--accent-primary)",
            borderRadius: "4px",
            padding: "5px 10px",
            fontSize: "11px",
            color: "var(--accent-primary)",
          }}
        >
          Click anywhere on the Pune map to place the CivicEye report pin
        </div>
      )}

      {basemapFallback && (
        <div
          className="mono"
          style={{
            position: "absolute",
            top: pickMode ? "44px" : "10px",
            left: "50%",
            transform: "translateX(-50%)",
            zIndex: 11,
            backgroundColor: "rgba(13, 19, 29, 0.92)",
            border: "1px solid var(--border-strong)",
            borderRadius: "4px",
            padding: "4px 10px",
            fontSize: "10.5px",
            color: "var(--text-secondary)",
          }}
        >
          Basemap tiles unreachable — dark vector canvas fallback active
        </div>
      )}
    </div>
  );
}
