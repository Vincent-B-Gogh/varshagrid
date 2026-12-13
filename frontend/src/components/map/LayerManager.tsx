import {
  ChevronDown,
  ChevronRight,
  Eye,
  EyeOff,
  Layers,
  RefreshCw,
  Upload,
  X,
} from "lucide-react";
import { useRef, useState } from "react";
import type { DetectionConfidence, HazardType } from "../../types/domain";
import type { LayerCategory, LayerId, MapLayerConfig } from "../../types/map";

interface LayerManagerProps {
  layers: MapLayerConfig[];
  onToggleLayer: (id: LayerId) => void;
  onChangeOpacity: (id: LayerId, opacity: number) => void;
  isEffectiveVisible: (layer: MapLayerConfig) => boolean;
  osmLoading: boolean;
  onRetryOsm: () => void;
  onUploadFloodGeoJson: (
    file: File,
    hazardType: HazardType,
    confidence: DetectionConfidence
  ) => void;
  onClearFloodLayer: (hazardType: HazardType) => void;
  uploadError: string | null;
}

const CATEGORY_LABELS: Record<LayerCategory, string> = {
  administrative: "Administrative Boundaries",
  hydrology: "Hydrology & Drainage",
  transport: "Transport Network",
  infrastructure: "Critical Infrastructure",
  civic: "CivicEye Citizen Reports",
  hazard: "Satellite & Flood Products",
};

const CATEGORY_ORDER: LayerCategory[] = [
  "administrative",
  "hydrology",
  "transport",
  "infrastructure",
  "civic",
  "hazard",
];

function LayerSwatch({ id }: { id: LayerId }) {
  if (id === "wards-pmc") {
    return (
      <span
        title="PMC: solid sky-blue boundary"
        style={{
          width: "12px",
          height: "0",
          borderTop: "2px solid var(--accent-pmc)",
          flexShrink: 0,
        }}
      />
    );
  }
  if (id === "wards-pcmc") {
    return (
      <span
        title="PCMC: dashed teal boundary"
        style={{
          width: "12px",
          height: "0",
          borderTop: "2px dashed var(--accent-pcmc)",
          flexShrink: 0,
        }}
      />
    );
  }
  if (id === "rivers") {
    return (
      <span
        style={{
          width: "12px",
          height: "0",
          borderTop: "2px solid #0ea5e9",
          flexShrink: 0,
        }}
      />
    );
  }
  if (id === "roads") {
    return (
      <span
        style={{
          width: "12px",
          height: "0",
          borderTop: "2px solid #94a3b8",
          flexShrink: 0,
        }}
      />
    );
  }
  if (id === "facilities") {
    return (
      <span
        style={{
          width: "7px",
          height: "7px",
          borderRadius: "50%",
          backgroundColor: "#f43f5e",
          flexShrink: 0,
        }}
      />
    );
  }
  if (id === "civiceye-complaints") {
    return (
      <span
        style={{
          width: "8px",
          height: "8px",
          borderRadius: "50%",
          backgroundColor: "#fb923c",
          border: "1px solid #f8fafc",
          flexShrink: 0,
        }}
      />
    );
  }
  if (id === "flood-riverine") {
    return (
      <span
        style={{
          width: "10px",
          height: "8px",
          borderRadius: "2px",
          backgroundColor: "rgba(2, 132, 199, 0.5)",
          border: "1px solid #38bdf8",
          flexShrink: 0,
        }}
      />
    );
  }
  if (id === "flood-pluvial") {
    return (
      <span
        style={{
          width: "10px",
          height: "8px",
          borderRadius: "2px",
          backgroundColor: "rgba(124, 58, 237, 0.5)",
          border: "1px solid #c4b5fd",
          flexShrink: 0,
        }}
      />
    );
  }
  return (
    <span
      style={{
        width: "10px",
        height: "0",
        borderTop: "2px dotted var(--text-muted)",
        flexShrink: 0,
      }}
    />
  );
}

export function LayerManager({
  layers,
  onToggleLayer,
  onChangeOpacity,
  isEffectiveVisible,
  osmLoading,
  onRetryOsm,
  onUploadFloodGeoJson,
  onClearFloodLayer,
  uploadError,
}: LayerManagerProps) {
  const [collapsed, setCollapsed] = useState(false);
  const [uploadHazard, setUploadHazard] = useState<HazardType>("riverine");
  const [uploadConfidence, setUploadConfidence] =
    useState<DetectionConfidence>("inferred");
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  const activeCount = layers.filter((l) => isEffectiveVisible(l)).length;

  return (
    <div
      style={{
        position: "absolute",
        top: "10px",
        left: "10px",
        zIndex: 12,
        width: collapsed ? "auto" : "286px",
        maxHeight: "calc(100% - 140px)",
        backgroundColor: "rgba(13, 19, 29, 0.94)",
        border: "1px solid var(--border-strong)",
        borderRadius: "4px",
        display: "flex",
        flexDirection: "column",
        backdropFilter: "blur(8px)",
      }}
    >
      {/* Header */}
      <div
        style={{
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          padding: "7px 10px",
          borderBottom: collapsed ? "none" : "1px solid var(--border-subtle)",
          gap: "10px",
        }}
      >
        <button
          type="button"
          onClick={() => setCollapsed((c) => !c)}
          style={{
            display: "flex",
            alignItems: "center",
            gap: "6px",
            background: "transparent",
            border: "none",
            color: "var(--text-primary)",
            fontSize: "12px",
            fontWeight: 600,
            cursor: "pointer",
            padding: 0,
          }}
        >
          <Layers size={14} color="var(--accent-primary)" />
          <span>Layers</span>
          <span
            className="mono"
            style={{ fontSize: "10px", color: "var(--text-muted)" }}
          >
            ({activeCount}/{layers.length})
          </span>
          {collapsed ? <ChevronRight size={14} /> : <ChevronDown size={14} />}
        </button>

        {!collapsed && (
          <button
            type="button"
            onClick={onRetryOsm}
            disabled={osmLoading}
            title="Refresh live OpenStreetMap rivers, roads & facilities"
            style={{
              display: "inline-flex",
              alignItems: "center",
              gap: "4px",
              padding: "2px 6px",
              fontSize: "10.5px",
              borderRadius: "3px",
              border: "1px solid var(--border-strong)",
              backgroundColor: "var(--bg-elevated)",
              color: "var(--text-secondary)",
              cursor: osmLoading ? "wait" : "pointer",
            }}
          >
            <RefreshCw size={10} />
            {osmLoading ? "Syncing…" : "Sync OSM"}
          </button>
        )}
      </div>

      {!collapsed && (
        <div style={{ overflowY: "auto", padding: "8px 9px" }}>
          {CATEGORY_ORDER.map((category) => {
            const group = layers.filter((l) => l.category === category);
            return (
              <div key={category} style={{ marginBottom: "10px" }}>
                <div
                  style={{
                    fontSize: "9.5px",
                    fontWeight: 600,
                    letterSpacing: "0.06em",
                    textTransform: "uppercase",
                    color: "var(--text-muted)",
                    marginBottom: "4px",
                  }}
                >
                  {CATEGORY_LABELS[category]}
                </div>

                <div style={{ display: "flex", flexDirection: "column", gap: "5px" }}>
                  {group.map((layer) => {
                    const effectiveVisible = isEffectiveVisible(layer);
                    const isUnavailable = layer.availability === "unavailable";
                    return (
                      <div
                        key={layer.id}
                        style={{
                          padding: "6px 7px",
                          borderRadius: "4px",
                          border: "1px solid var(--border-subtle)",
                          backgroundColor: "var(--bg-panel)",
                        }}
                      >
                        <div
                          style={{
                            display: "flex",
                            alignItems: "center",
                            justifyContent: "space-between",
                            gap: "6px",
                          }}
                        >
                          <button
                            type="button"
                            onClick={() => onToggleLayer(layer.id)}
                            title={layer.statusReason}
                            style={{
                              display: "flex",
                              alignItems: "center",
                              gap: "6px",
                              background: "transparent",
                              border: "none",
                              padding: 0,
                              color: effectiveVisible
                                ? "var(--text-primary)"
                                : "var(--text-secondary)",
                              fontSize: "11.5px",
                              fontWeight: 500,
                              cursor: "pointer",
                              textAlign: "left",
                              minWidth: 0,
                            }}
                          >
                            {effectiveVisible ? (
                              <Eye size={13} color="var(--accent-primary)" />
                            ) : (
                              <EyeOff size={13} color="var(--text-muted)" />
                            )}
                            <LayerSwatch id={layer.id} />
                            <span
                              style={{
                                overflow: "hidden",
                                textOverflow: "ellipsis",
                                whiteSpace: "nowrap",
                              }}
                            >
                              {layer.label}
                            </span>
                          </button>

                          <StatusBadge availability={layer.availability} />
                        </div>

                        <div
                          style={{
                            fontSize: "10px",
                            color: "var(--text-muted)",
                            marginTop: "3px",
                            lineHeight: 1.35,
                          }}
                        >
                          {layer.statusReason}
                        </div>

                        {/* Consistent opacity control across all layers */}
                        <div
                          style={{
                            display: "flex",
                            alignItems: "center",
                            gap: "7px",
                            marginTop: "5px",
                            opacity: isUnavailable || !effectiveVisible ? 0.45 : 1,
                          }}
                        >
                          <span
                            className="mono"
                            style={{ fontSize: "9.5px", color: "var(--text-muted)" }}
                          >
                            {Math.round(layer.opacity * 100)}%
                          </span>
                          <input
                            type="range"
                            aria-label={`${layer.label} opacity`}
                            min={0.15}
                            max={1}
                            step={0.05}
                            disabled={isUnavailable || !effectiveVisible}
                            value={layer.opacity}
                            onChange={(e) =>
                              onChangeOpacity(layer.id, Number(e.target.value))
                            }
                            style={{
                              flex: 1,
                              accentColor: "var(--accent-primary)",
                              cursor:
                                isUnavailable || !effectiveVisible
                                  ? "not-allowed"
                                  : "pointer",
                            }}
                          />
                          {layer.availability === "user-loaded" &&
                            layer.hazardType && (
                              <button
                                type="button"
                                onClick={() => onClearFloodLayer(layer.hazardType!)}
                                title="Clear loaded flood GeoJSON"
                                style={{
                                  background: "transparent",
                                  border: "none",
                                  color: "var(--text-secondary)",
                                  cursor: "pointer",
                                  padding: 0,
                                  display: "inline-flex",
                                }}
                              >
                                <X size={12} />
                              </button>
                            )}
                        </div>
                      </div>
                    );
                  })}
                </div>
              </div>
            );
          })}

          {/* Optional local GeoJSON flood-extent inspection uploader */}
          <div
            style={{
              marginTop: "6px",
              padding: "7px",
              borderRadius: "4px",
              border: "1px dashed var(--border-strong)",
              backgroundColor: "rgba(17, 24, 36, 0.7)",
            }}
          >
            <div
              style={{
                fontSize: "10.5px",
                fontWeight: 600,
                color: "var(--text-secondary)",
                marginBottom: "5px",
              }}
            >
              Inspect Local Flood GeoJSON
            </div>
            <div style={{ display: "flex", gap: "5px", marginBottom: "5px" }}>
              <select
                aria-label="Hazard type for uploaded GeoJSON"
                value={uploadHazard}
                onChange={(e) => setUploadHazard(e.target.value as HazardType)}
                style={{
                  flex: 1,
                  backgroundColor: "var(--bg-elevated)",
                  color: "var(--text-primary)",
                  border: "1px solid var(--border-strong)",
                  borderRadius: "3px",
                  fontSize: "10.5px",
                  padding: "3px 5px",
                }}
              >
                <option value="riverine">Riverine</option>
                <option value="pluvial">Pluvial</option>
              </select>
              <select
                aria-label="Confidence tag for uploaded GeoJSON"
                value={uploadConfidence}
                onChange={(e) =>
                  setUploadConfidence(e.target.value as DetectionConfidence)
                }
                style={{
                  flex: 1,
                  backgroundColor: "var(--bg-elevated)",
                  color: "var(--text-primary)",
                  border: "1px solid var(--border-strong)",
                  borderRadius: "3px",
                  fontSize: "10.5px",
                  padding: "3px 5px",
                }}
              >
                <option value="verified">Verified</option>
                <option value="inferred">Inferred</option>
                <option value="uncertain">Uncertain</option>
              </select>
            </div>
            <input
              ref={fileInputRef}
              type="file"
              accept=".geojson,.json"
              style={{ display: "none" }}
              onChange={(e) => {
                const file = e.target.files?.[0];
                if (file) {
                  onUploadFloodGeoJson(file, uploadHazard, uploadConfidence);
                  e.target.value = "";
                }
              }}
            />
            <button
              type="button"
              onClick={() => fileInputRef.current?.click()}
              style={{
                width: "100%",
                display: "inline-flex",
                alignItems: "center",
                justifyContent: "center",
                gap: "5px",
                padding: "5px 8px",
                borderRadius: "3px",
                border: "1px solid var(--border-strong)",
                backgroundColor: "var(--bg-elevated)",
                color: "var(--text-primary)",
                fontSize: "11px",
                cursor: "pointer",
              }}
            >
              <Upload size={12} />
              Load Local GeoJSON
            </button>
            {uploadError && (
              <div
                style={{
                  marginTop: "5px",
                  fontSize: "10.5px",
                  color: "#fca5a5",
                }}
              >
                {uploadError}
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}

function StatusBadge({
  availability,
}: {
  availability: MapLayerConfig["availability"];
}) {
  const styles: Record<
    MapLayerConfig["availability"],
    { label: string; color: string; bg: string; border: string }
  > = {
    connected: {
      label: "LIVE",
      color: "#34d399",
      bg: "rgba(16, 185, 129, 0.1)",
      border: "rgba(16, 185, 129, 0.3)",
    },
    partial: {
      label: "PARTIAL",
      color: "#fbbf24",
      bg: "rgba(245, 158, 11, 0.1)",
      border: "rgba(245, 158, 11, 0.3)",
    },
    "user-loaded": {
      label: "FILE",
      color: "#38bdf8",
      bg: "rgba(56, 189, 248, 0.1)",
      border: "rgba(56, 189, 248, 0.3)",
    },
    unavailable: {
      label: "OFFLINE",
      color: "#94a3b8",
      bg: "rgba(100, 116, 139, 0.12)",
      border: "rgba(100, 116, 139, 0.28)",
    },
  };

  const s = styles[availability];
  return (
    <span
      className="mono"
      style={{
        fontSize: "8.5px",
        padding: "1px 4px",
        borderRadius: "3px",
        color: s.color,
        backgroundColor: s.bg,
        border: `1px solid ${s.border}`,
        flexShrink: 0,
      }}
    >
      {s.label}
    </span>
  );
}
