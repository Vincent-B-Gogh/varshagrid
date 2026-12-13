import { useEffect, useState } from "react";
import { ReportIssueDrawer } from "../components/civiceye/ReportIssueDrawer";
import { LayerManager } from "../components/map/LayerManager";
import { MapLegend } from "../components/map/MapLegend";
import { PuneMap } from "../components/map/PuneMap";
import {
  FeatureInspector,
  type InspectorTabId,
} from "../components/panels/FeatureInspector";
import { KpiStrip } from "../components/panels/KpiStrip";
import { TimelineBar } from "../components/panels/TimelineBar";
import { useCommandCentreData } from "../hooks/useCommandCentreData";
import { useMonsoonMemory } from "../hooks/useMonsoonMemory";
import type {
  ComplaintDetail,
  ComplaintSummary,
  DetectionConfidence,
  HazardType,
  JurisdictionId,
} from "../types/domain";
import type { InspectedFeature, LayerId, MapLayerConfig } from "../types/map";

interface CommandCentrePageProps {
  jurisdiction: JurisdictionId;
  onChangeJurisdiction: (id: JurisdictionId) => void;
  layers: MapLayerConfig[];
  onToggleLayer: (id: LayerId) => void;
  onChangeOpacity: (id: LayerId, opacity: number) => void;
  updateLayerStatus: (
    id: LayerId,
    availability: MapLayerConfig["availability"],
    statusReason: string
  ) => void;
  isEffectiveVisible: (layer: MapLayerConfig) => boolean;
  reportOpen: boolean;
  onCloseReport: () => void;
  onOpenReport: () => void;
  requestedTab: InspectorTabId | null;
  onHandledRequestedTab: () => void;
  requestedEventRef: string | null;
  onHandledRequestedEventRef: () => void;
  onCivicEyeStatusChange: (online: boolean) => void;
}

export function CommandCentrePage({
  jurisdiction,
  onChangeJurisdiction,
  layers,
  onToggleLayer,
  onChangeOpacity,
  updateLayerStatus,
  isEffectiveVisible,
  reportOpen,
  onCloseReport,
  onOpenReport,
  requestedTab,
  onHandledRequestedTab,
  requestedEventRef,
  onHandledRequestedEventRef,
  onCivicEyeStatusChange,
}: CommandCentrePageProps) {
  const {
    data,
    counts,
    osmLoading,
    osmError,
    osmLastUpdated,
    uploadError,
    retryOsm,
    loadLocalFloodGeoJson,
    clearLocalFloodLayer,
    complaints,
    complaintStatusCounts,
    civiceyeOnline,
    civiceyeLoading,
    civiceyeError,
    refreshComplaints,
  } = useCommandCentreData({ updateLayerStatus });

  const [selectedFeature, setSelectedFeature] =
    useState<InspectedFeature | null>(null);
  const [inspectorOpen, setInspectorOpen] = useState(true);
  const [inspectorTab, setInspectorTab] = useState<InspectorTabId>("inspector");

  // CivicEye interaction states
  const [selectedComplaintId, setSelectedComplaintId] = useState<number | null>(
    null
  );
  const [focusedCoords, setFocusedCoords] = useState<[number, number] | null>(
    null
  );
  const [pickingLocation, setPickingLocation] = useState(false);
  const [pickedCoords, setPickedCoords] = useState<[number, number] | null>(
    null
  );

  const {
    timelineItems,
    timelineLoading,
    timelineError,
    retryTimeline,
    selectedEventRef,
    eventDetail,
    eventDetailLoading,
    eventDetailError,
    eventFootprints,
    footprintsLoading,
    footprintsError,
    selectEvent,
    retrySelectedEvent,
  } = useMonsoonMemory();

  useEffect(() => {
    onCivicEyeStatusChange(civiceyeOnline);
  }, [civiceyeOnline, onCivicEyeStatusChange]);

  useEffect(() => {
    if (requestedTab) {
      setInspectorTab(requestedTab);
      setInspectorOpen(true);
      onHandledRequestedTab();
    }
  }, [requestedTab, onHandledRequestedTab]);

  useEffect(() => {
    if (requestedEventRef) {
      selectEvent(requestedEventRef);
      setInspectorTab("event");
      setInspectorOpen(true);
      onHandledRequestedEventRef();
    }
  }, [requestedEventRef, selectEvent, onHandledRequestedEventRef]);

  // Turn off location picking if report drawer closes
  useEffect(() => {
    if (!reportOpen) {
      setPickingLocation(false);
    }
  }, [reportOpen]);

  const handleSelectFeature = (feature: InspectedFeature) => {
    setSelectedFeature(feature);
    setInspectorTab("inspector");
    setInspectorOpen(true);
  };

  const handleSelectComplaintId = (complaintId: number) => {
    setSelectedComplaintId(complaintId);
    setInspectorTab("civiceye");
    setInspectorOpen(true);
    const match = complaints.find((c) => c.id === complaintId);
    if (match) {
      setFocusedCoords([match.longitude, match.latitude]);
    }
  };

  const handleFocusComplaint = (complaint: ComplaintSummary) => {
    setFocusedCoords([complaint.longitude, complaint.latitude]);
  };

  const handlePickLocation = (coords: [number, number]) => {
    setPickedCoords(coords);
    setPickingLocation(false);
  };

  const handleReportSubmitted = (created: ComplaintDetail) => {
    setSelectedComplaintId(created.id);
    setFocusedCoords([created.longitude, created.latitude]);
    setPickedCoords(null);
    setInspectorTab("civiceye");
    setInspectorOpen(true);
    void refreshComplaints();
  };

  const handleUploadFloodGeoJson = (
    file: File,
    hazardType: HazardType,
    confidence: DetectionConfidence
  ) => {
    void loadLocalFloodGeoJson(file, hazardType, confidence);
  };

  const handleSelectMonsoonEvent = (referenceCode: string | null) => {
    selectEvent(referenceCode);
    if (referenceCode !== null) {
      setInspectorTab("event");
      setInspectorOpen(true);
    } else {
      setInspectorTab((tab) => (tab === "event" ? "inspector" : tab));
    }
  };

  const totalComplaints = Object.values(complaintStatusCounts).reduce(
    (a, b) => a + b,
    0
  );

  const verifiedFootprintEventCount = timelineItems.filter(
    (item) => item.has_verified_footprint
  ).length;

  return (
    <div
      style={{
        flex: 1,
        display: "flex",
        flexDirection: "column",
        minHeight: 0,
        minWidth: 0,
      }}
    >
      <KpiStrip
        jurisdiction={jurisdiction}
        pmcWardCount={counts.pmcWardCount}
        pcmcWardCount={counts.pcmcWardCount}
        riverCount={counts.riverCount}
        roadCount={counts.roadCount}
        facilityCount={counts.facilityCount}
        riverineFeatureCount={counts.riverineFeatureCount}
        pluvialFeatureCount={counts.pluvialFeatureCount}
        osmLoading={osmLoading}
        osmError={osmError}
        civiceyeOnline={civiceyeOnline}
        civiceyeTotalCount={totalComplaints}
        monsoonEventCount={timelineItems.length}
        monsoonVerifiedFootprintCount={verifiedFootprintEventCount}
        monsoonLoading={timelineLoading}
        monsoonError={timelineError}
      />

      {/* Center workspace: Dominant Map + Collapsible Right Contextual Inspector */}
      <div style={{ flex: 1, display: "flex", minHeight: 0, minWidth: 0 }}>
        <div
          style={{
            position: "relative",
            flex: 1,
            display: "flex",
            minHeight: 0,
            minWidth: 0,
          }}
        >
          <PuneMap
            jurisdiction={jurisdiction}
            layers={layers}
            layerData={data}
            isEffectiveVisible={isEffectiveVisible}
            onSelectFeature={handleSelectFeature}
            onSelectComplaintId={handleSelectComplaintId}
            selectedComplaintId={selectedComplaintId}
            focusedCoords={focusedCoords}
            pickMode={pickingLocation}
            pickedCoords={pickedCoords}
            onPickLocation={handlePickLocation}
            selectedMonsoonEventRef={selectedEventRef}
            monsoonFootprints={eventFootprints}
          />

          <LayerManager
            layers={layers}
            onToggleLayer={onToggleLayer}
            onChangeOpacity={onChangeOpacity}
            isEffectiveVisible={isEffectiveVisible}
            osmLoading={osmLoading}
            onRetryOsm={() => void retryOsm()}
            onUploadFloodGeoJson={handleUploadFloodGeoJson}
            onClearFloodLayer={clearLocalFloodLayer}
            uploadError={uploadError}
          />

          <MapLegend />

          <ReportIssueDrawer
            open={reportOpen}
            onClose={onCloseReport}
            pickingLocation={pickingLocation}
            onTogglePickLocation={() => setPickingLocation((p) => !p)}
            pickedCoords={pickedCoords}
            onChangeCoords={setPickedCoords}
            layerData={data}
            civiceyeOnline={civiceyeOnline}
            onSubmitted={handleReportSubmitted}
          />
        </div>

        <FeatureInspector
          feature={selectedFeature}
          osmLastUpdated={osmLastUpdated}
          osmError={osmError}
          open={inspectorOpen}
          onToggleOpen={() => setInspectorOpen((o) => !o)}
          activeTab={inspectorTab}
          onChangeTab={setInspectorTab}
          selectedEventRef={selectedEventRef}
          eventDetail={eventDetail}
          eventDetailLoading={eventDetailLoading}
          eventDetailError={eventDetailError}
          eventFootprints={eventFootprints}
          footprintsLoading={footprintsLoading}
          footprintsError={footprintsError}
          onRetrySelectedEvent={retrySelectedEvent}
          onClearSelectedEvent={() => handleSelectMonsoonEvent(null)}
          complaints={complaints}
          statusCounts={complaintStatusCounts}
          civiceyeOnline={civiceyeOnline}
          civiceyeLoading={civiceyeLoading}
          civiceyeError={civiceyeError}
          selectedComplaintId={selectedComplaintId}
          onSelectComplaint={(c) => setSelectedComplaintId(c?.id ?? null)}
          onFocusComplaint={handleFocusComplaint}
          onOpenReportForm={onOpenReport}
          onRefreshQueue={refreshComplaints}
        />
      </div>

      <TimelineBar
        items={timelineItems}
        loading={timelineLoading}
        error={timelineError}
        selectedEventRef={selectedEventRef}
        onSelectEvent={handleSelectMonsoonEvent}
        onRetry={() => void retryTimeline()}
        onFocusJurisdiction={onChangeJurisdiction}
      />
    </div>
  );
}
