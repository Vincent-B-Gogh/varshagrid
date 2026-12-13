import { useCallback, useState } from "react";
import { NavRail } from "./components/layout/NavRail";
import { PlannedModuleView } from "./components/layout/PlannedModuleView";
import { TopBar } from "./components/layout/TopBar";
import type { InspectorTabId } from "./components/panels/FeatureInspector";
import { MonsoonMemoryView } from "./components/panels/MonsoonMemoryView";
import { NAV_DESTINATIONS } from "./config/navigation";
import { useMapLayers } from "./hooks/useMapLayers";
import { CommandCentrePage } from "./pages/CommandCentrePage";
import type { JurisdictionId, NavDestinationId } from "./types/domain";

export function App() {
  const [activeNav, setActiveNav] =
    useState<NavDestinationId>("command-centre");
  const [jurisdiction, setJurisdiction] = useState<JurisdictionId>("PMC");
  const [navExpanded, setNavExpanded] = useState<boolean>(false);

  const [reportOpen, setReportOpen] = useState<boolean>(false);
  const [requestedTab, setRequestedTab] = useState<InspectorTabId | null>(null);
  const [requestedEventRef, setRequestedEventRef] = useState<string | null>(null);
  const [civiceyeOnline, setCiviceyeOnline] = useState<boolean>(false);

  const {
    layers,
    hazardFilter,
    setHazardFilter,
    toggleLayer,
    setLayerOpacity,
    updateLayerStatus,
    isLayerEffectiveVisible,
  } = useMapLayers();

  const handleSelectNav = (id: NavDestinationId) => {
    setActiveNav(id);
    if (id === "citizen-intelligence") {
      setRequestedTab("civiceye");
    }
  };

  const handleHandledRequestedTab = useCallback(() => {
    setRequestedTab(null);
  }, []);

  const handleHandledRequestedEventRef = useCallback(() => {
    setRequestedEventRef(null);
  }, []);

  const handleOpenMonsoonInCommandCentre = useCallback((eventRef: string | null) => {
    if (eventRef) {
      setRequestedEventRef(eventRef);
    } else {
      setRequestedTab("event");
    }
    setActiveNav("command-centre");
  }, []);

  const currentDestination =
    NAV_DESTINATIONS.find((d) => d.id === activeNav) ?? NAV_DESTINATIONS[0];

  const showCommandCentre =
    activeNav === "command-centre" || activeNav === "citizen-intelligence";

  return (
    <div
      style={{
        display: "flex",
        width: "100vw",
        height: "100vh",
        overflow: "hidden",
        backgroundColor: "var(--bg-canvas)",
      }}
    >
      <NavRail
        activeId={activeNav}
        onSelect={handleSelectNav}
        expanded={navExpanded}
        onToggleExpanded={() => setNavExpanded((e) => !e)}
      />

      <div
        style={{
          flex: 1,
          display: "flex",
          flexDirection: "column",
          minWidth: 0,
          minHeight: 0,
        }}
      >
        <TopBar
          jurisdiction={jurisdiction}
          onChangeJurisdiction={setJurisdiction}
          hazardFilter={hazardFilter}
          onChangeHazardFilter={setHazardFilter}
          activeModuleLabel={currentDestination.label}
          civiceyeOnline={civiceyeOnline}
          onOpenReportIssue={() => {
            setActiveNav("command-centre");
            setReportOpen(true);
          }}
        />

        {showCommandCentre ? (
          <CommandCentrePage
            jurisdiction={jurisdiction}
            onChangeJurisdiction={setJurisdiction}
            layers={layers}
            onToggleLayer={toggleLayer}
            onChangeOpacity={setLayerOpacity}
            updateLayerStatus={updateLayerStatus}
            isEffectiveVisible={isLayerEffectiveVisible}
            reportOpen={reportOpen}
            onCloseReport={() => setReportOpen(false)}
            onOpenReport={() => setReportOpen(true)}
            requestedTab={requestedTab}
            onHandledRequestedTab={handleHandledRequestedTab}
            requestedEventRef={requestedEventRef}
            onHandledRequestedEventRef={handleHandledRequestedEventRef}
            onCivicEyeStatusChange={setCiviceyeOnline}
          />
        ) : activeNav === "monsoon-memory" ? (
          <MonsoonMemoryView
            onOpenInCommandCentre={handleOpenMonsoonInCommandCentre}
          />
        ) : (
          <PlannedModuleView
            destination={currentDestination}
            onReturnToCommandCentre={() => setActiveNav("command-centre")}
          />
        )}
      </div>
    </div>
  );
}

export default App;
