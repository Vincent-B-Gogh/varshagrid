import {
  CheckCircle2,
  Crosshair,
  ImagePlus,
  MapPin,
  Trash2,
  X,
} from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import {
  ALLOWED_IMAGE_MIME_TYPES,
  createComplaint,
  ISSUE_CATEGORY_LABELS,
  MAX_IMAGE_BYTES,
  SEVERITY_LABELS,
} from "../../services/civiceyeService";
import type {
  ComplaintDetail,
  IssueCategory,
  IssueSeverity,
} from "../../types/domain";
import type { LayerDataState } from "../../types/map";
import { pointInGeometry } from "../../utils/geometry";

interface ReportIssueDrawerProps {
  open: boolean;
  onClose: () => void;
  pickingLocation: boolean;
  onTogglePickLocation: () => void;
  pickedCoords: [number, number] | null; // [lon, lat]
  onChangeCoords: (coords: [number, number] | null) => void;
  layerData: LayerDataState;
  civiceyeOnline: boolean;
  onSubmitted: (created: ComplaintDetail) => void;
}

const CATEGORIES = Object.keys(ISSUE_CATEGORY_LABELS) as IssueCategory[];
const SEVERITIES: IssueSeverity[] = ["LOW", "MEDIUM", "HIGH", "CRITICAL"];

export function ReportIssueDrawer({
  open,
  onClose,
  pickingLocation,
  onTogglePickLocation,
  pickedCoords,
  onChangeCoords,
  layerData,
  civiceyeOnline,
  onSubmitted,
}: ReportIssueDrawerProps) {
  const [category, setCategory] = useState<IssueCategory>(
    "blocked_stormwater_drain"
  );
  const [severity, setSeverity] = useState<IssueSeverity>("HIGH");
  const [description, setDescription] = useState("");
  const [photo, setPhoto] = useState<File | null>(null);
  const [photoPreviewUrl, setPhotoPreviewUrl] = useState<string | null>(null);
  const [fileError, setFileError] = useState<string | null>(null);
  const [formError, setFormError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [submittedRecord, setSubmittedRecord] =
    useState<ComplaintDetail | null>(null);

  const fileInputRef = useRef<HTMLInputElement | null>(null);

  // Clean up object URL whenever preview changes or component unmounts
  useEffect(() => {
    return () => {
      if (photoPreviewUrl) {
        URL.revokeObjectURL(photoPreviewUrl);
      }
    };
  }, [photoPreviewUrl]);

  // Turn off location picking if report drawer closes (already handled by parent),
  // and reset post-submission banner when drawer closes so next open starts clean
  useEffect(() => {
    if (!open) {
      setSubmittedRecord(null);
      setFormError(null);
    }
  }, [open]);

  // Client-side ward preview against loaded DataMeet boundaries
  const resolvedWardPreview = useMemo(() => {
    if (!pickedCoords) return null;
    const [lon, lat] = pickedCoords;
    if (layerData.pmcWards) {
      for (const feat of layerData.pmcWards.features) {
        if (feat.geometry && pointInGeometry(lon, lat, feat.geometry)) {
          return {
            jurisdiction: "PMC",
            ward: String(
              feat.properties?.wardDisplayName ?? feat.properties?.name ?? "PMC Ward"
            ),
          };
        }
      }
    }
    if (layerData.pcmcWards) {
      for (const feat of layerData.pcmcWards.features) {
        if (feat.geometry && pointInGeometry(lon, lat, feat.geometry)) {
          return {
            jurisdiction: "PCMC",
            ward: String(
              feat.properties?.wardDisplayName ?? feat.properties?.name ?? "PCMC Ward"
            ),
          };
        }
      }
    }
    return { jurisdiction: "OUTSIDE_WARD", ward: null };
  }, [pickedCoords, layerData.pmcWards, layerData.pcmcWards]);

  if (!open) return null;

  const handlePhotoSelect = (file: File | undefined) => {
    setFileError(null);
    if (!file) return;

    if (
      !ALLOWED_IMAGE_MIME_TYPES.includes(
        file.type as (typeof ALLOWED_IMAGE_MIME_TYPES)[number]
      )
    ) {
      setFileError("Unsupported file type. Upload a JPEG, PNG, or WebP image.");
      return;
    }
    if (file.size === 0) {
      setFileError("Selected image file is empty.");
      return;
    }
    if (file.size > MAX_IMAGE_BYTES) {
      setFileError("Image exceeds the 5 MB upload limit.");
      return;
    }

    if (photoPreviewUrl) {
      URL.revokeObjectURL(photoPreviewUrl);
    }
    setPhoto(file);
    setPhotoPreviewUrl(URL.createObjectURL(file));
  };

  const clearPhoto = () => {
    if (photoPreviewUrl) {
      URL.revokeObjectURL(photoPreviewUrl);
    }
    setPhoto(null);
    setPhotoPreviewUrl(null);
    setFileError(null);
    if (fileInputRef.current) {
      fileInputRef.current.value = "";
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setFormError(null);

    const trimmed = description.trim();
    if (trimmed.length < 10) {
      setFormError("Please enter a description of at least 10 characters.");
      return;
    }
    if (!pickedCoords) {
      setFormError("Select a geographic location by clicking on the Pune map.");
      return;
    }

    const [lon, lat] = pickedCoords;
    if (
      !Number.isFinite(lat) ||
      lat < -90 ||
      lat > 90 ||
      !Number.isFinite(lon) ||
      lon < -180 ||
      lon > 180
    ) {
      setFormError("Coordinates must be valid WGS84 latitude/longitude values.");
      return;
    }

    setSubmitting(true);
    try {
      const created = await createComplaint({
        category,
        description: trimmed,
        severity,
        latitude: lat,
        longitude: lon,
        photo,
      });
      setSubmittedRecord(created);
      setDescription("");
      clearPhoto();
      onSubmitted(created);
    } catch (err) {
      setFormError((err as Error).message || "Failed to submit complaint.");
    } finally {
      setSubmitting(false);
    }
  };

  const timestampPreview = new Date().toLocaleString("en-IN", {
    dateStyle: "medium",
    timeStyle: "short",
  });

  return (
    <div
      role="dialog"
      aria-label="CivicEye Citizen Issue Reporting Form"
      style={{
        position: "absolute",
        top: "10px",
        right: "10px",
        zIndex: 20,
        width: "min(400px, calc(100% - 20px))",
        maxHeight: "calc(100% - 20px)",
        backgroundColor: "rgba(13, 19, 29, 0.97)",
        border: "1px solid var(--border-strong)",
        borderRadius: "4px",
        display: "flex",
        flexDirection: "column",
        backdropFilter: "blur(10px)",
      }}
    >
      {/* Header */}
      <div
        style={{
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          padding: "9px 12px",
          borderBottom: "1px solid var(--border-subtle)",
          backgroundColor: "var(--bg-surface)",
        }}
      >
        <div>
          <div style={{ fontSize: "12.5px", fontWeight: 600, color: "var(--text-primary)" }}>
            CivicEye — Report Civic Hazard
          </div>
          <div className="mono" style={{ fontSize: "10px", color: "var(--text-muted)" }}>
            {civiceyeOnline
              ? "Persisted to local SQLite backend"
              : "Backend offline — start FastAPI on :8000"}
          </div>
        </div>
        <button
          type="button"
          onClick={onClose}
          aria-label="Close reporting form"
          style={{
            width: "26px",
            height: "26px",
            borderRadius: "4px",
            border: "1px solid var(--border-subtle)",
            backgroundColor: "var(--bg-panel)",
            color: "var(--text-secondary)",
            display: "inline-flex",
            alignItems: "center",
            justifyContent: "center",
            cursor: "pointer",
          }}
        >
          <X size={14} />
        </button>
      </div>

      {/* Body */}
      <div style={{ overflowY: "auto", padding: "12px" }}>
        {submittedRecord ? (
          <div
            style={{
              padding: "12px",
              borderRadius: "4px",
              border: "1px solid rgba(16, 185, 129, 0.4)",
              backgroundColor: "rgba(16, 185, 129, 0.08)",
              display: "flex",
              flexDirection: "column",
              gap: "8px",
            }}
          >
            <div
              style={{
                display: "flex",
                alignItems: "center",
                gap: "6px",
                color: "#34d399",
                fontWeight: 600,
                fontSize: "12.5px",
              }}
            >
              <CheckCircle2 size={15} />
              Report Recorded
            </div>
            <div style={{ fontSize: "12px", color: "var(--text-primary)" }}>
              Reference:{" "}
              <span className="mono" style={{ fontWeight: 600, color: "var(--accent-primary)" }}>
                {submittedRecord.reference_code}
              </span>
            </div>
            <div style={{ fontSize: "11px", color: "var(--text-secondary)" }}>
              Jurisdiction: <strong>{submittedRecord.jurisdiction}</strong>
              {submittedRecord.ward_name ? ` · ${submittedRecord.ward_name}` : ""}
              <br />
              Status: <span className="mono">{submittedRecord.status}</span>
            </div>
            <div style={{ display: "flex", gap: "8px", marginTop: "4px" }}>
              <button
                type="button"
                onClick={() => setSubmittedRecord(null)}
                style={{
                  flex: 1,
                  padding: "6px 10px",
                  borderRadius: "4px",
                  border: "1px solid var(--border-strong)",
                  backgroundColor: "var(--bg-elevated)",
                  color: "var(--text-primary)",
                  fontSize: "11.5px",
                  cursor: "pointer",
                }}
              >
                Submit Another
              </button>
              <button
                type="button"
                onClick={onClose}
                style={{
                  flex: 1,
                  padding: "6px 10px",
                  borderRadius: "4px",
                  border: "1px solid rgba(56, 189, 248, 0.45)",
                  backgroundColor: "rgba(56, 189, 248, 0.14)",
                  color: "var(--accent-primary)",
                  fontSize: "11.5px",
                  fontWeight: 600,
                  cursor: "pointer",
                }}
              >
                View in Queue
              </button>
            </div>
          </div>
        ) : (
          <form
            onSubmit={handleSubmit}
            style={{ display: "flex", flexDirection: "column", gap: "10px" }}
          >
            {/* Category */}
            <div>
              <label
                htmlFor="civiceye-category"
                style={{
                  display: "block",
                  fontSize: "11px",
                  fontWeight: 600,
                  color: "var(--text-secondary)",
                  marginBottom: "4px",
                }}
              >
                Issue Category *
              </label>
              <select
                id="civiceye-category"
                value={category}
                onChange={(e) => setCategory(e.target.value as IssueCategory)}
                style={{
                  width: "100%",
                  padding: "6px 8px",
                  borderRadius: "4px",
                  border: "1px solid var(--border-strong)",
                  backgroundColor: "var(--bg-panel)",
                  color: "var(--text-primary)",
                  fontSize: "12px",
                }}
              >
                {CATEGORIES.map((cat) => (
                  <option key={cat} value={cat}>
                    {ISSUE_CATEGORY_LABELS[cat]}
                  </option>
                ))}
              </select>
            </div>

            {/* Severity */}
            <div>
              <div
                style={{
                  fontSize: "11px",
                  fontWeight: 600,
                  color: "var(--text-secondary)",
                  marginBottom: "4px",
                }}
              >
                Severity *
              </div>
              <div
                style={{
                  display: "grid",
                  gridTemplateColumns: "repeat(4, 1fr)",
                  gap: "5px",
                }}
              >
                {SEVERITIES.map((sev) => {
                  const active = severity === sev;
                  return (
                    <button
                      key={sev}
                      type="button"
                      onClick={() => setSeverity(sev)}
                      style={{
                        padding: "5px 4px",
                        borderRadius: "4px",
                        border: active
                          ? "1px solid var(--accent-primary)"
                          : "1px solid var(--border-strong)",
                        backgroundColor: active
                          ? "rgba(56, 189, 248, 0.14)"
                          : "var(--bg-panel)",
                        color: active
                          ? "var(--accent-primary)"
                          : "var(--text-secondary)",
                        fontSize: "11px",
                        fontWeight: active ? 600 : 500,
                        cursor: "pointer",
                      }}
                    >
                      {SEVERITY_LABELS[sev]}
                    </button>
                  );
                })}
              </div>
            </div>

            {/* Map Location Picker */}
            <div
              style={{
                padding: "8px 9px",
                borderRadius: "4px",
                border: pickingLocation
                  ? "1px solid var(--accent-primary)"
                  : "1px solid var(--border-subtle)",
                backgroundColor: "var(--bg-panel)",
              }}
            >
              <div
                style={{
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "space-between",
                  gap: "8px",
                  marginBottom: "6px",
                }}
              >
                <span
                  style={{
                    fontSize: "11px",
                    fontWeight: 600,
                    color: "var(--text-secondary)",
                    display: "inline-flex",
                    alignItems: "center",
                    gap: "5px",
                  }}
                >
                  <MapPin size={12} color="var(--accent-primary)" />
                  Location (Pune Map) *
                </span>
                <button
                  type="button"
                  onClick={onTogglePickLocation}
                  style={{
                    display: "inline-flex",
                    alignItems: "center",
                    gap: "4px",
                    padding: "3px 8px",
                    borderRadius: "3px",
                    border: pickingLocation
                      ? "1px solid var(--accent-primary)"
                      : "1px solid var(--border-strong)",
                    backgroundColor: pickingLocation
                      ? "rgba(56, 189, 248, 0.2)"
                      : "var(--bg-elevated)",
                    color: pickingLocation
                      ? "var(--accent-primary)"
                      : "var(--text-primary)",
                    fontSize: "11px",
                    fontWeight: 600,
                    cursor: "pointer",
                  }}
                >
                  <Crosshair size={11} />
                  {pickingLocation ? "Click on Map…" : "Pick on Map"}
                </button>
              </div>

              <div
                style={{
                  display: "grid",
                  gridTemplateColumns: "1fr 1fr",
                  gap: "6px",
                }}
              >
                <div>
                  <label
                    htmlFor="civiceye-lat"
                    style={{ fontSize: "9.5px", color: "var(--text-muted)" }}
                  >
                    Latitude
                  </label>
                  <input
                    id="civiceye-lat"
                    type="number"
                    step="0.00001"
                    placeholder="18.52040"
                    value={pickedCoords ? pickedCoords[1] : ""}
                    onChange={(e) => {
                      const val = Number(e.target.value);
                      if (e.target.value === "") {
                        onChangeCoords(null);
                      } else if (Number.isFinite(val)) {
                        onChangeCoords([pickedCoords?.[0] ?? 73.8567, val]);
                      }
                    }}
                    className="mono"
                    style={{
                      width: "100%",
                      padding: "4px 6px",
                      borderRadius: "3px",
                      border: "1px solid var(--border-strong)",
                      backgroundColor: "var(--bg-surface)",
                      color: "var(--text-primary)",
                      fontSize: "11px",
                    }}
                  />
                </div>
                <div>
                  <label
                    htmlFor="civiceye-lon"
                    style={{ fontSize: "9.5px", color: "var(--text-muted)" }}
                  >
                    Longitude
                  </label>
                  <input
                    id="civiceye-lon"
                    type="number"
                    step="0.00001"
                    placeholder="73.85670"
                    value={pickedCoords ? pickedCoords[0] : ""}
                    onChange={(e) => {
                      const val = Number(e.target.value);
                      if (e.target.value === "") {
                        onChangeCoords(null);
                      } else if (Number.isFinite(val)) {
                        onChangeCoords([val, pickedCoords?.[1] ?? 18.5204]);
                      }
                    }}
                    className="mono"
                    style={{
                      width: "100%",
                      padding: "4px 6px",
                      borderRadius: "3px",
                      border: "1px solid var(--border-strong)",
                      backgroundColor: "var(--bg-surface)",
                      color: "var(--text-primary)",
                      fontSize: "11px",
                    }}
                  />
                </div>
              </div>

              {resolvedWardPreview && (
                <div
                  className="mono"
                  style={{
                    marginTop: "5px",
                    fontSize: "10px",
                    color:
                      resolvedWardPreview.jurisdiction === "PCMC"
                        ? "var(--accent-pcmc)"
                        : resolvedWardPreview.jurisdiction === "PMC"
                        ? "var(--accent-pmc)"
                        : "var(--text-muted)",
                  }}
                >
                  Detected: {resolvedWardPreview.jurisdiction}
                  {resolvedWardPreview.ward
                    ? ` · ${resolvedWardPreview.ward}`
                    : " (outside loaded PMC/PCMC polygons)"}
                </div>
              )}
            </div>

            {/* Description */}
            <div>
              <div
                style={{
                  display: "flex",
                  justifyContent: "space-between",
                  marginBottom: "4px",
                }}
              >
                <label
                  htmlFor="civiceye-desc"
                  style={{
                    fontSize: "11px",
                    fontWeight: 600,
                    color: "var(--text-secondary)",
                  }}
                >
                  Description *
                </label>
                <span className="mono" style={{ fontSize: "10px", color: "var(--text-muted)" }}>
                  {description.trim().length}/2000
                </span>
              </div>
              <textarea
                id="civiceye-desc"
                rows={3}
                required
                minLength={10}
                maxLength={2000}
                placeholder="Describe exact landmark, water depth, blockage, or traffic impact (min 10 characters)…"
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                style={{
                  width: "100%",
                  padding: "6px 8px",
                  borderRadius: "4px",
                  border: "1px solid var(--border-strong)",
                  backgroundColor: "var(--bg-panel)",
                  color: "var(--text-primary)",
                  fontSize: "12px",
                  resize: "vertical",
                }}
              />
            </div>

            {/* Photo Upload + Preview */}
            <div>
              <div
                style={{
                  fontSize: "11px",
                  fontWeight: 600,
                  color: "var(--text-secondary)",
                  marginBottom: "4px",
                }}
              >
                Photo Evidence (Optional · JPEG/PNG/WebP · max 5 MB)
              </div>
              <input
                ref={fileInputRef}
                type="file"
                accept="image/jpeg,image/png,image/webp"
                style={{ display: "none" }}
                onChange={(e) => {
                  handlePhotoSelect(e.target.files?.[0]);
                  e.target.value = "";
                }}
              />
              {photoPreviewUrl ? (
                <div
                  style={{
                    border: "1px solid var(--border-strong)",
                    borderRadius: "4px",
                    padding: "6px",
                    backgroundColor: "var(--bg-panel)",
                  }}
                >
                  <img
                    src={photoPreviewUrl}
                    alt="Selected civic hazard preview"
                    style={{
                      width: "100%",
                      maxHeight: "150px",
                      objectFit: "cover",
                      borderRadius: "3px",
                      display: "block",
                    }}
                  />
                  <div
                    style={{
                      display: "flex",
                      alignItems: "center",
                      justifyContent: "space-between",
                      marginTop: "5px",
                      fontSize: "10.5px",
                      color: "var(--text-secondary)",
                    }}
                  >
                    <span className="mono">
                      {photo?.name} ({((photo?.size ?? 0) / 1024).toFixed(0)} KB)
                    </span>
                    <button
                      type="button"
                      onClick={clearPhoto}
                      style={{
                        display: "inline-flex",
                        alignItems: "center",
                        gap: "4px",
                        border: "none",
                        background: "transparent",
                        color: "#fca5a5",
                        cursor: "pointer",
                        fontSize: "10.5px",
                      }}
                    >
                      <Trash2 size={11} />
                      Remove
                    </button>
                  </div>
                </div>
              ) : (
                <button
                  type="button"
                  onClick={() => fileInputRef.current?.click()}
                  style={{
                    width: "100%",
                    display: "inline-flex",
                    alignItems: "center",
                    justifyContent: "center",
                    gap: "6px",
                    padding: "8px",
                    borderRadius: "4px",
                    border: "1px dashed var(--border-strong)",
                    backgroundColor: "var(--bg-panel)",
                    color: "var(--text-secondary)",
                    fontSize: "11.5px",
                    cursor: "pointer",
                  }}
                >
                  <ImagePlus size={14} />
                  Attach Photograph
                </button>
              )}
              {fileError && (
                <div style={{ marginTop: "4px", fontSize: "10.5px", color: "#fca5a5" }}>
                  {fileError}
                </div>
              )}
            </div>

            {/* Timestamp info */}
            <div
              className="mono"
              style={{
                fontSize: "10px",
                color: "var(--text-muted)",
                display: "flex",
                justifyContent: "space-between",
              }}
            >
              <span>Timestamp (IST): {timestampPreview}</span>
              <span>Status: SUBMITTED</span>
            </div>

            {formError && (
              <div
                role="alert"
                style={{
                  padding: "6px 8px",
                  borderRadius: "4px",
                  border: "1px solid rgba(239, 68, 68, 0.4)",
                  backgroundColor: "rgba(239, 68, 68, 0.1)",
                  color: "#fca5a5",
                  fontSize: "11px",
                }}
              >
                {formError}
              </div>
            )}

            <button
              type="submit"
              disabled={submitting}
              style={{
                width: "100%",
                padding: "8px 12px",
                borderRadius: "4px",
                border: "1px solid rgba(56, 189, 248, 0.5)",
                backgroundColor: "rgba(56, 189, 248, 0.16)",
                color: "var(--text-primary)",
                fontSize: "12px",
                fontWeight: 600,
                cursor: submitting ? "wait" : "pointer",
              }}
            >
              {submitting ? "Submitting Report…" : "Submit CivicEye Report"}
            </button>
          </form>
        )}
      </div>
    </div>
  );
}
