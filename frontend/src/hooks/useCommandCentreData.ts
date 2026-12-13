import type { Feature, FeatureCollection, Point } from "geojson";
import { useCallback, useEffect, useMemo, useState } from "react";
import { env } from "../config/env";
import {
  checkCivicEyeHealth,
  fetchComplaints,
} from "../services/civiceyeService";
import { parseFloodGeoJsonFile } from "../services/floodUploadService";
import { loadWardGeoJson } from "../services/geojsonLoader";
import { fetchPuneOsmBaseLayers } from "../services/overpassService";
import type {
  ComplaintFilters,
  ComplaintStatus,
  ComplaintSummary,
  DetectionConfidence,
  HazardType,
  SourceAvailability,
} from "../types/domain";
import type { LayerDataState, LayerId } from "../types/map";

interface CommandCentreCounts {
  pmcWardCount: number | null;
  pcmcWardCount: number | null;
  riverCount: number | null;
  roadCount: number | null;
  facilityCount: number | null;
  hospitalCount: number | null;
  schoolCount: number | null;
  fireStationCount: number | null;
  riverineFeatureCount: number;
  pluvialFeatureCount: number;
}

interface UseCommandCentreDataArgs {
  updateLayerStatus: (
    id: LayerId,
    availability: SourceAvailability,
    statusReason: string
  ) => void;
}

const EMPTY_STATUS_COUNTS: Record<ComplaintStatus, number> = {
  SUBMITTED: 0,
  UNDER_REVIEW: 0,
  VERIFIED: 0,
  ASSIGNED: 0,
  IN_PROGRESS: 0,
  RESOLVED: 0,
  REJECTED: 0,
};

function complaintsToGeoJson(
  items: ComplaintSummary[]
): FeatureCollection<Point> {
  const features: Feature<Point>[] = items.map((c) => ({
    type: "Feature",
    id: c.id,
    geometry: {
      type: "Point",
      coordinates: [c.longitude, c.latitude],
    },
    properties: {
      complaintId: c.id,
      reference_code: c.reference_code,
      category: c.category,
      severity: c.severity,
      status: c.status,
      jurisdiction: c.jurisdiction,
      ward_name: c.ward_name,
      assigned_to: c.assigned_to,
      description: c.description,
      submitted_at: c.submitted_at,
    },
  }));

  return {
    type: "FeatureCollection",
    features,
  };
}

export function useCommandCentreData({
  updateLayerStatus,
}: UseCommandCentreDataArgs) {
  const [data, setData] = useState<Omit<LayerDataState, "complaints">>({
    pmcWards: null,
    pcmcWards: null,
    rivers: null,
    roads: null,
    facilities: null,
    floodRiverine: null,
    floodPluvial: null,
  });

  const [counts, setCounts] = useState<CommandCentreCounts>({
    pmcWardCount: null,
    pcmcWardCount: null,
    riverCount: null,
    roadCount: null,
    facilityCount: null,
    hospitalCount: null,
    schoolCount: null,
    fireStationCount: null,
    riverineFeatureCount: 0,
    pluvialFeatureCount: 0,
  });

  const [osmLoading, setOsmLoading] = useState<boolean>(false);
  const [osmError, setOsmError] = useState<string | null>(null);
  const [osmLastUpdated, setOsmLastUpdated] = useState<string | null>(null);
  const [uploadError, setUploadError] = useState<string | null>(null);

  // CivicEye state
  const [complaints, setComplaints] = useState<ComplaintSummary[]>([]);
  const [complaintStatusCounts, setComplaintStatusCounts] = useState<
    Record<ComplaintStatus, number>
  >(EMPTY_STATUS_COUNTS);
  const [civiceyeOnline, setCiviceyeOnline] = useState<boolean>(false);
  const [civiceyeLoading, setCiviceyeLoading] = useState<boolean>(false);
  const [civiceyeError, setCiviceyeError] = useState<string | null>(null);

  // 1. Load local verified PMC & PCMC ward boundaries
  useEffect(() => {
    const controller = new AbortController();

    async function loadWards() {
      try {
        const pmc = await loadWardGeoJson(
          "/data/pune-admin-wards.geojson",
          "PMC",
          controller.signal
        );
        setData((prev) => ({ ...prev, pmcWards: pmc.collection }));
        setCounts((prev) => ({ ...prev, pmcWardCount: pmc.count }));
        updateLayerStatus(
          "wards-pmc",
          "connected",
          `${pmc.count} PMC admin wards (solid sky border).`
        );
      } catch (err) {
        if ((err as Error).name === "AbortError") return;
        updateLayerStatus(
          "wards-pmc",
          "unavailable",
          `Failed to load PMC wards: ${(err as Error).message}`
        );
      }

      try {
        const pcmc = await loadWardGeoJson(
          "/data/pcmc-electoral-wards.geojson",
          "PCMC",
          controller.signal
        );
        setData((prev) => ({ ...prev, pcmcWards: pcmc.collection }));
        setCounts((prev) => ({ ...prev, pcmcWardCount: pcmc.count }));
        updateLayerStatus(
          "wards-pcmc",
          "connected",
          `${pcmc.count} PCMC wards (dashed teal border).`
        );
      } catch (err) {
        if ((err as Error).name === "AbortError") return;
        updateLayerStatus(
          "wards-pcmc",
          "unavailable",
          `Failed to load PCMC wards: ${(err as Error).message}`
        );
      }
    }

    void loadWards();
    return () => controller.abort();
  }, [updateLayerStatus]);

  // 2. Fetch live OpenStreetMap rivers, arterial roads, & critical facilities
  const loadOsmLayers = useCallback(async () => {
    const controller = new AbortController();
    setOsmLoading(true);
    setOsmError(null);
    updateLayerStatus("rivers", "unavailable", "Querying live OSM Overpass API…");
    updateLayerStatus("roads", "unavailable", "Querying live OSM Overpass API…");
    updateLayerStatus("facilities", "unavailable", "Querying live OSM Overpass API…");

    try {
      const bundle = await fetchPuneOsmBaseLayers(
        env.overpassUrl,
        controller.signal
      );

      let hospitals = 0;
      let schools = 0;
      let fireStations = 0;
      for (const f of bundle.facilities.features) {
        const amenity = f.properties?.amenity;
        if (amenity === "hospital" || amenity === "clinic") hospitals += 1;
        else if (amenity === "school") schools += 1;
        else if (amenity === "fire_station") fireStations += 1;
      }

      setData((prev) => ({
        ...prev,
        rivers: bundle.rivers,
        roads: bundle.roads,
        facilities: bundle.facilities,
      }));
      setCounts((prev) => ({
        ...prev,
        riverCount: bundle.rivers.features.length,
        roadCount: bundle.roads.features.length,
        facilityCount: bundle.facilities.features.length,
        hospitalCount: hospitals,
        schoolCount: schools,
        fireStationCount: fireStations,
      }));
      setOsmLastUpdated(bundle.fetchedAt);

      updateLayerStatus(
        "rivers",
        "connected",
        `${bundle.rivers.features.length} river/canal segments loaded live from OSM.`
      );
      updateLayerStatus(
        "roads",
        "connected",
        `${bundle.roads.features.length} trunk/primary road segments loaded live from OSM.`
      );
      updateLayerStatus(
        "facilities",
        "connected",
        `${bundle.facilities.features.length} facilities (${hospitals} medical, ${schools} schools, ${fireStations} fire) loaded live from OSM.`
      );
    } catch (err) {
      if ((err as Error).name === "AbortError") return;
      const msg = (err as Error).message || "Overpass request failed";
      setOsmError(msg);
      const reason = `Unavailable: live OSM Overpass request failed (${msg}).`;
      updateLayerStatus("rivers", "unavailable", reason);
      updateLayerStatus("roads", "unavailable", reason);
      updateLayerStatus("facilities", "unavailable", reason);
    } finally {
      setOsmLoading(false);
    }
  }, [updateLayerStatus]);

  useEffect(() => {
    void loadOsmLayers();
  }, [loadOsmLayers]);

  // 3. Load CivicEye citizen complaints from local FastAPI + SQLite backend
  const refreshComplaints = useCallback(
    async (filters?: Partial<ComplaintFilters>) => {
      setCiviceyeLoading(true);
      setCiviceyeError(null);
      try {
        await checkCivicEyeHealth();
        const res = await fetchComplaints(filters);
        setComplaints(res.items);
        setComplaintStatusCounts(res.status_counts);
        setCiviceyeOnline(true);
        updateLayerStatus(
          "civiceye-complaints",
          "connected",
          `${res.total} CivicEye report${res.total === 1 ? "" : "s"} synced from SQLite backend.`
        );
      } catch (err) {
        const msg = (err as Error).message || "CivicEye backend unreachable";
        setCiviceyeOnline(false);
        setCiviceyeError(msg);
        updateLayerStatus(
          "civiceye-complaints",
          "unavailable",
          `Offline: start local CivicEye FastAPI server on port 8000 (${msg}).`
        );
      } finally {
        setCiviceyeLoading(false);
      }
    },
    [updateLayerStatus]
  );

  useEffect(() => {
    void refreshComplaints();
  }, [refreshComplaints]);

  // 4. Optional local GeoJSON flood extent loader
  const loadLocalFloodGeoJson = useCallback(
    async (
      file: File,
      hazardType: HazardType,
      defaultConfidence: DetectionConfidence
    ) => {
      setUploadError(null);
      try {
        const parsed = await parseFloodGeoJsonFile(
          file,
          hazardType,
          defaultConfidence
        );
        if (hazardType === "riverine") {
          setData((prev) => ({ ...prev, floodRiverine: parsed.collection }));
          setCounts((prev) => ({
            ...prev,
            riverineFeatureCount: parsed.featureCount,
          }));
          updateLayerStatus(
            "flood-riverine",
            "user-loaded",
            `Loaded ${parsed.featureCount} polygons from local GeoJSON (${parsed.fileName}).`
          );
        } else {
          setData((prev) => ({ ...prev, floodPluvial: parsed.collection }));
          setCounts((prev) => ({
            ...prev,
            pluvialFeatureCount: parsed.featureCount,
          }));
          updateLayerStatus(
            "flood-pluvial",
            "user-loaded",
            `Loaded ${parsed.featureCount} polygons from local GeoJSON (${parsed.fileName}).`
          );
        }
      } catch (err) {
        setUploadError((err as Error).message);
      }
    },
    [updateLayerStatus]
  );

  const clearLocalFloodLayer = useCallback(
    (hazardType: HazardType) => {
      if (hazardType === "riverine") {
        setData((prev) => ({ ...prev, floodRiverine: null }));
        setCounts((prev) => ({ ...prev, riverineFeatureCount: 0 }));
        updateLayerStatus(
          "flood-riverine",
          "unavailable",
          "Unavailable: FloodVision / NRSC Bhuvan disconnected."
        );
      } else {
        setData((prev) => ({ ...prev, floodPluvial: null }));
        setCounts((prev) => ({ ...prev, pluvialFeatureCount: 0 }));
        updateLayerStatus(
          "flood-pluvial",
          "unavailable",
          "Unavailable: Drainage / Satellite feeds disconnected."
        );
      }
    },
    [updateLayerStatus]
  );

  const complaintsGeoJson = useMemo(
    () => complaintsToGeoJson(complaints),
    [complaints]
  );

  const fullLayerData: LayerDataState = useMemo(
    () => ({
      ...data,
      complaints: complaintsGeoJson,
    }),
    [data, complaintsGeoJson]
  );

  return {
    data: fullLayerData,
    counts,
    osmLoading,
    osmError,
    osmLastUpdated,
    uploadError,
    retryOsm: loadOsmLayers,
    loadLocalFloodGeoJson,
    clearLocalFloodLayer,
    complaints,
    complaintStatusCounts,
    civiceyeOnline,
    civiceyeLoading,
    civiceyeError,
    refreshComplaints,
  };
}
