import { Compass, Database, History, Info } from "lucide-react";
import { useMonsoonMemory } from "../../hooks/useMonsoonMemory";
import { MonsoonEventPanel } from "../panels/MonsoonEventPanel";
import { TimelineBar } from "../panels/TimelineBar";

interface MonsoonMemoryViewProps {
  onOpenInCommandCentre: (selectedEventRef: string | null) => void;
}

export function MonsoonMemoryView({
  onOpenInCommandCentre,
}: MonsoonMemoryViewProps) {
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

  return (
    <div
      style={{
        flex: 1,
        display: "flex",
        flexDirection: "column",
        minHeight: 0,
        minWidth: 0,
        backgroundColor: "var(--bg-canvas)",
      }}
    >
      {/* Header Banner */}
      <div
        style={{
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          gap: "12px",
          flexWrap: "wrap",
          padding: "12px 16px",
          backgroundColor: "var(--bg-surface)",
          borderBottom: "1px solid var(--border-subtle)",
          flexShrink: 0,
        }}
      >
        <div style={{ display: "flex", flexDirection: "column", gap: "4px", minWidth: 0 }}>
          <div style={{ display: "flex", alignItems: "center", gap: "8px", flexWrap: "wrap" }}>
            <History size={16} color="var(--accent-primary)" />
            <h2
              style={{
                margin: 0,
                fontSize: "15px",
                fontWeight: 600,
                color: "var(--text-primary)",
              }}
            >
              Monsoon Memory — Pune Historical Flood Registry
            </h2>
            <span
              className="mono"
              style={{
                fontSize: "9.5px",
                padding: "1px 6px",
                borderRadius: "3px",
                border: "1px solid rgba(16, 185, 129, 0.45)",
                backgroundColor: "rgba(16, 185, 129, 0.12)",
                color: "#34d399",
              }}
            >
              ACTIVE MVP · PUNE READ API
            </span>
          </div>
          <div style={{ fontSize: "12px", color: "var(--text-secondary)" }}>
            Curated Pune flood chronology, temporal precision bounds, and documentary citations
            served directly from{" "}
            <span className="mono">/api/v1/monsoon</span>.
          </div>
        </div>

        <button
          type="button"
          onClick={() => onOpenInCommandCentre(selectedEventRef)}
          style={{
            display: "inline-flex",
            alignItems: "center",
            gap: "6px",
            padding: "7px 12px",
            borderRadius: "4px",
            border: "1px solid rgba(56, 189, 248, 0.45)",
            backgroundColor: "rgba(56, 189, 248, 0.14)",
            color: "var(--accent-primary)",
            fontSize: "12px",
            fontWeight: 600,
            cursor: "pointer",
            flexShrink: 0,
          }}
        >
          <Compass size={14} />
          {selectedEventRef
            ? `Inspect ${selectedEventRef} in Command Centre`
            : "Open Timeline in Command Centre"}
        </button>
      </div>

      {/* Main Content Area: Context + Shared Event Inspector */}
      <div
        style={{
          flex: 1,
          minHeight: 0,
          overflowY: "auto",
          padding: "16px",
          display: "grid",
          gridTemplateColumns: "minmax(260px, 340px) minmax(0, 1fr)",
          gap: "14px",
          alignItems: "start",
        }}
      >
        <div style={{ display: "flex", flexDirection: "column", gap: "10px" }}>
          <div
            style={{
              padding: "12px",
              borderRadius: "4px",
              backgroundColor: "var(--bg-panel)",
              border: "1px solid var(--border-subtle)",
              fontSize: "12px",
              color: "var(--text-secondary)",
              lineHeight: 1.55,
            }}
          >
            <div
              style={{
                display: "flex",
                alignItems: "center",
                gap: "6px",
                color: "var(--text-primary)",
                fontWeight: 600,
                marginBottom: "6px",
              }}
            >
              <Database size={14} color="var(--accent-primary)" />
              Current Pune Registry Scope
            </div>
            <p style={{ margin: "0 0 8px" }}>
              Select any event from the timeline bar below to review its exact or approximate
              calendar bounds, verification workflow status, and documentary evidence links.
            </p>
            <div className="mono" style={{ fontSize: "10.5px", color: "var(--text-muted)" }}>
              Loaded records: {timelineItems.length} event
              {timelineItems.length === 1 ? "" : "s"}
            </div>
          </div>

          <div
            style={{
              padding: "12px",
              borderRadius: "4px",
              backgroundColor: "rgba(245, 158, 11, 0.08)",
              border: "1px solid rgba(245, 158, 11, 0.35)",
              fontSize: "11.5px",
              color: "var(--text-secondary)",
              lineHeight: 1.55,
            }}
          >
            <div
              style={{
                display: "flex",
                alignItems: "center",
                gap: "6px",
                color: "#fbbf24",
                fontWeight: 600,
                marginBottom: "6px",
              }}
            >
              <Info size={14} />
              Geographic Footprint Availability
            </div>
            <p style={{ margin: 0 }}>
              Verified historic flood polygons are not yet populated for the initial seeded Pune
              records (2019 and 2024). Events without verified geometry omit map polygons rather
              than inventing synthetic circles, ward fills, or approximations.
            </p>
          </div>
        </div>

        <div
          style={{
            backgroundColor: "var(--bg-panel)",
            border: "1px solid var(--border-subtle)",
            borderRadius: "4px",
            padding: "12px",
            minWidth: 0,
          }}
        >
          <MonsoonEventPanel
            selectedEventRef={selectedEventRef}
            eventDetail={eventDetail}
            detailLoading={eventDetailLoading}
            detailError={eventDetailError}
            eventFootprints={eventFootprints}
            footprintsLoading={footprintsLoading}
            footprintsError={footprintsError}
            onRetry={retrySelectedEvent}
            onClearEvent={() => selectEvent(null)}
          />
        </div>
      </div>

      {/* Shared Live Timeline Component */}
      <TimelineBar
        items={timelineItems}
        loading={timelineLoading}
        error={timelineError}
        selectedEventRef={selectedEventRef}
        onSelectEvent={selectEvent}
        onRetry={() => void retryTimeline()}
      />
    </div>
  );
}
