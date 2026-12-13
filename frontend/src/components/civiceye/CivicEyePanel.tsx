import {
  ArrowLeft,
  Check,
  Clock,
  Crosshair,
  Plus,
  RefreshCw,
  Search,
  ShieldAlert,
} from "lucide-react";
import { useEffect, useState } from "react";
import {
  COMPLAINT_STATUS_LABELS,
  fetchComplaintDetail,
  ISSUE_CATEGORY_LABELS,
  resolveAttachmentUrl,
  SEVERITY_LABELS,
  updateComplaintStatus,
} from "../../services/civiceyeService";
import type {
  ComplaintDetail,
  ComplaintFilters,
  ComplaintStatus,
  ComplaintSummary,
  IssueCategory,
  IssueSeverity,
} from "../../types/domain";

interface CivicEyePanelProps {
  complaints: ComplaintSummary[];
  statusCounts: Record<ComplaintStatus, number>;
  civiceyeOnline: boolean;
  loading: boolean;
  error: string | null;
  selectedComplaintId: number | null;
  onSelectComplaint: (complaint: ComplaintSummary | null) => void;
  onFocusComplaint: (complaint: ComplaintSummary) => void;
  onOpenReportForm: () => void;
  onRefreshQueue: (filters?: Partial<ComplaintFilters>) => Promise<void>;
}

const CATEGORIES = Object.keys(ISSUE_CATEGORY_LABELS) as IssueCategory[];
const SEVERITIES: IssueSeverity[] = ["LOW", "MEDIUM", "HIGH", "CRITICAL"];
const STATUSES: ComplaintStatus[] = [
  "SUBMITTED",
  "UNDER_REVIEW",
  "VERIFIED",
  "ASSIGNED",
  "IN_PROGRESS",
  "RESOLVED",
  "REJECTED",
];

const SEVERITY_COLORS: Record<IssueSeverity, string> = {
  LOW: "#38bdf8",
  MEDIUM: "#f59e0b",
  HIGH: "#f97316",
  CRITICAL: "#ef4444",
};

const ASSIGNEE_SUGGESTIONS = [
  "PMC Drainage Cell",
  "PMC Road Maintenance Dept",
  "PMC Electrical & Streetlights",
  "PCMC Ward Office",
  "PCMC Water Supply Dept",
  "Fire & Emergency Cell",
];

export function CivicEyePanel({
  complaints,
  statusCounts,
  civiceyeOnline,
  loading,
  error,
  selectedComplaintId,
  onSelectComplaint,
  onFocusComplaint,
  onOpenReportForm,
  onRefreshQueue,
}: CivicEyePanelProps) {
  const [filters, setFilters] = useState<ComplaintFilters>({
    search: "",
    category: "",
    severity: "",
    status: "",
    jurisdiction: "",
  });

  const [detail, setDetail] = useState<ComplaintDetail | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [detailError, setDetailError] = useState<string | null>(null);

  const [nextStatus, setNextStatus] = useState<ComplaintStatus>("UNDER_REVIEW");
  const [assignedTo, setAssignedTo] = useState("");
  const [note, setNote] = useState("");
  const [savingUpdate, setSavingUpdate] = useState(false);
  const [updateError, setUpdateError] = useState<string | null>(null);
  const [updateSuccess, setUpdateSuccess] = useState<string | null>(null);

  // Sync filtered queue when filter controls change
  useEffect(() => {
    const timer = window.setTimeout(() => {
      void onRefreshQueue(filters);
    }, 180);
    return () => window.clearTimeout(timer);
  }, [filters, onRefreshQueue]);

  // Fetch full complaint detail + immutable history when selected
  useEffect(() => {
    if (selectedComplaintId === null) {
      setDetail(null);
      return;
    }
    const controller = new AbortController();
    setDetailLoading(true);
    setDetailError(null);
    setUpdateError(null);
    setUpdateSuccess(null);

    fetchComplaintDetail(selectedComplaintId, controller.signal)
      .then((res) => {
        setDetail(res);
        setNextStatus(res.status);
        setAssignedTo(res.assigned_to ?? "");
        setNote("");
      })
      .catch((err) => {
        if ((err as Error).name !== "AbortError") {
          setDetailError((err as Error).message);
        }
      })
      .finally(() => {
        setDetailLoading(false);
      });

    return () => controller.abort();
  }, [selectedComplaintId]);

  const handleSaveStatusUpdate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!detail) return;
    setSavingUpdate(true);
    setUpdateError(null);
    setUpdateSuccess(null);
    try {
      const updated = await updateComplaintStatus(detail.reference_code, {
        status: nextStatus,
        assigned_to: assignedTo.trim() || null,
        note: note.trim() || null,
      });
      setDetail(updated);
      setNextStatus(updated.status);
      setAssignedTo(updated.assigned_to ?? "");
      setNote("");
      setUpdateSuccess("Status & history updated.");
      await onRefreshQueue(filters);
    } catch (err) {
      setUpdateError((err as Error).message);
    } finally {
      setSavingUpdate(false);
    }
  };

  if (!civiceyeOnline && error) {
    return (
      <div style={{ display: "flex", flexDirection: "column", gap: "10px" }}>
        <div
          style={{
            padding: "10px",
            borderRadius: "4px",
            border: "1px solid rgba(245, 158, 11, 0.35)",
            backgroundColor: "rgba(245, 158, 11, 0.08)",
            fontSize: "11.5px",
            color: "var(--text-secondary)",
            lineHeight: 1.45,
          }}
        >
          <div
            style={{
              display: "flex",
              alignItems: "center",
              gap: "6px",
              color: "#fbbf24",
              fontWeight: 600,
              marginBottom: "4px",
            }}
          >
            <ShieldAlert size={14} />
            CivicEye Backend Offline
          </div>
          Start the local FastAPI SQLite server (<code>uvicorn app.main:app --port 8000</code>{" "}
          in <code>backend/</code>) to enable persistent reporting and the authority queue.
          <div className="mono" style={{ marginTop: "6px", fontSize: "10px", color: "var(--text-muted)" }}>
            Detail: {error}
          </div>
        </div>
        <button
          type="button"
          onClick={() => void onRefreshQueue(filters)}
          style={{
            display: "inline-flex",
            alignItems: "center",
            justifyContent: "center",
            gap: "6px",
            padding: "6px 10px",
            borderRadius: "4px",
            border: "1px solid var(--border-strong)",
            backgroundColor: "var(--bg-elevated)",
            color: "var(--text-primary)",
            fontSize: "11.5px",
            cursor: "pointer",
          }}
        >
          <RefreshCw size={12} />
          Retry Connection
        </button>
      </div>
    );
  }

  // Detail & Authority Action View
  if (selectedComplaintId !== null) {
    const attachmentSrc = resolveAttachmentUrl(detail?.attachment_url);
    const selectableStatuses = detail
      ? [detail.status, ...detail.allowed_next_statuses]
      : [];

    return (
      <div style={{ display: "flex", flexDirection: "column", gap: "10px" }}>
        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: "6px" }}>
          <button
            type="button"
            onClick={() => onSelectComplaint(null)}
            style={{
              display: "inline-flex",
              alignItems: "center",
              gap: "4px",
              padding: "4px 8px",
              borderRadius: "3px",
              border: "1px solid var(--border-strong)",
              backgroundColor: "var(--bg-surface)",
              color: "var(--text-secondary)",
              fontSize: "11px",
              cursor: "pointer",
            }}
          >
            <ArrowLeft size={12} />
            Back to Queue
          </button>

          {detail && (
            <button
              type="button"
              onClick={() => onFocusComplaint(detail)}
              style={{
                display: "inline-flex",
                alignItems: "center",
                gap: "4px",
                padding: "4px 8px",
                borderRadius: "3px",
                border: "1px solid var(--border-strong)",
                backgroundColor: "var(--bg-surface)",
                color: "var(--accent-primary)",
                fontSize: "11px",
                cursor: "pointer",
              }}
            >
              <Crosshair size={12} />
              Locate
            </button>
          )}
        </div>

        {detailLoading && (
          <div className="mono" style={{ fontSize: "11px", color: "var(--text-muted)" }}>
            Loading complaint detail…
          </div>
        )}
        {detailError && (
          <div style={{ fontSize: "11px", color: "#fca5a5" }}>{detailError}</div>
        )}

        {detail && (
          <>
            {/* Summary card */}
            <div
              style={{
                padding: "9px 10px",
                borderRadius: "4px",
                border: "1px solid var(--border-strong)",
                backgroundColor: "var(--bg-surface)",
              }}
            >
              <div
                style={{
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "space-between",
                  gap: "6px",
                  marginBottom: "4px",
                }}
              >
                <span
                  className="mono"
                  style={{ fontSize: "11px", fontWeight: 600, color: "var(--accent-primary)" }}
                >
                  {detail.reference_code}
                </span>
                <span
                  className="mono"
                  style={{
                    fontSize: "9.5px",
                    padding: "1px 5px",
                    borderRadius: "3px",
                    border: `1px solid ${SEVERITY_COLORS[detail.severity]}`,
                    color: SEVERITY_COLORS[detail.severity],
                  }}
                >
                  {detail.severity}
                </span>
              </div>

              <div style={{ fontSize: "12.5px", fontWeight: 600, color: "var(--text-primary)" }}>
                {ISSUE_CATEGORY_LABELS[detail.category]}
              </div>
              <div style={{ fontSize: "11px", color: "var(--text-secondary)", marginTop: "3px" }}>
                {detail.description}
              </div>

              <div
                className="mono"
                style={{
                  marginTop: "6px",
                  fontSize: "10px",
                  color: "var(--text-muted)",
                  display: "flex",
                  flexDirection: "column",
                  gap: "2px",
                }}
              >
                <span>
                  Jurisdiction: {detail.jurisdiction}
                  {detail.ward_name ? ` · ${detail.ward_name}` : ""}
                </span>
                <span>
                  Coords: {detail.latitude.toFixed(5)}°N, {detail.longitude.toFixed(5)}°E
                </span>
                <span>
                  Submitted: {new Date(detail.submitted_at).toLocaleString()}
                </span>
              </div>
            </div>

            {/* Evidence Attachment */}
            {attachmentSrc && (
              <div
                style={{
                  padding: "6px",
                  borderRadius: "4px",
                  border: "1px solid var(--border-subtle)",
                  backgroundColor: "var(--bg-surface)",
                }}
              >
                <div style={{ fontSize: "10px", color: "var(--text-muted)", marginBottom: "4px" }}>
                  Submitted Photo Evidence
                </div>
                <img
                  src={attachmentSrc}
                  alt={`Evidence for ${detail.reference_code}`}
                  style={{
                    width: "100%",
                    maxHeight: "160px",
                    objectFit: "cover",
                    borderRadius: "3px",
                    display: "block",
                  }}
                />
              </div>
            )}

            {/* Authority Update Form */}
            <form
              onSubmit={handleSaveStatusUpdate}
              style={{
                padding: "9px 10px",
                borderRadius: "4px",
                border: "1px solid var(--border-subtle)",
                backgroundColor: "var(--bg-surface)",
                display: "flex",
                flexDirection: "column",
                gap: "8px",
              }}
            >
              <div
                style={{
                  fontSize: "10px",
                  fontWeight: 600,
                  textTransform: "uppercase",
                  letterSpacing: "0.05em",
                  color: "var(--text-muted)",
                }}
              >
                Authority Triage &amp; Assignment (Local MVP)
              </div>

              <div>
                <label
                  htmlFor="authority-status"
                  style={{ display: "block", fontSize: "10.5px", color: "var(--text-secondary)", marginBottom: "3px" }}
                >
                  Next Status (Current: {detail.status})
                </label>
                <select
                  id="authority-status"
                  value={nextStatus}
                  onChange={(e) => setNextStatus(e.target.value as ComplaintStatus)}
                  style={{
                    width: "100%",
                    padding: "5px 7px",
                    borderRadius: "3px",
                    border: "1px solid var(--border-strong)",
                    backgroundColor: "var(--bg-panel)",
                    color: "var(--text-primary)",
                    fontSize: "11.5px",
                  }}
                >
                  {selectableStatuses.map((st) => (
                    <option key={st} value={st}>
                      {st} ({COMPLAINT_STATUS_LABELS[st]})
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label
                  htmlFor="authority-assignee"
                  style={{ display: "block", fontSize: "10.5px", color: "var(--text-secondary)", marginBottom: "3px" }}
                >
                  Assigned Unit / Team
                </label>
                <input
                  id="authority-assignee"
                  list="civiceye-assignee-list"
                  placeholder="e.g. PMC Drainage Cell"
                  value={assignedTo}
                  onChange={(e) => setAssignedTo(e.target.value)}
                  style={{
                    width: "100%",
                    padding: "5px 7px",
                    borderRadius: "3px",
                    border: "1px solid var(--border-strong)",
                    backgroundColor: "var(--bg-panel)",
                    color: "var(--text-primary)",
                    fontSize: "11.5px",
                  }}
                />
                <datalist id="civiceye-assignee-list">
                  {ASSIGNEE_SUGGESTIONS.map((item) => (
                    <option key={item} value={item} />
                  ))}
                </datalist>
              </div>

              <div>
                <label
                  htmlFor="authority-note"
                  style={{ display: "block", fontSize: "10.5px", color: "var(--text-secondary)", marginBottom: "3px" }}
                >
                  Operator Note
                </label>
                <input
                  id="authority-note"
                  type="text"
                  maxLength={500}
                  placeholder="Verification or field dispatch note…"
                  value={note}
                  onChange={(e) => setNote(e.target.value)}
                  style={{
                    width: "100%",
                    padding: "5px 7px",
                    borderRadius: "3px",
                    border: "1px solid var(--border-strong)",
                    backgroundColor: "var(--bg-panel)",
                    color: "var(--text-primary)",
                    fontSize: "11.5px",
                  }}
                />
              </div>

              {updateError && (
                <div style={{ fontSize: "10.5px", color: "#fca5a5" }}>
                  {updateError}
                </div>
              )}
              {updateSuccess && (
                <div
                  style={{
                    display: "flex",
                    alignItems: "center",
                    gap: "5px",
                    fontSize: "10.5px",
                    color: "#34d399",
                  }}
                >
                  <Check size={12} />
                  {updateSuccess}
                </div>
              )}

              <button
                type="submit"
                disabled={savingUpdate}
                style={{
                  padding: "6px 10px",
                  borderRadius: "3px",
                  border: "1px solid rgba(56, 189, 248, 0.45)",
                  backgroundColor: "rgba(56, 189, 248, 0.14)",
                  color: "var(--accent-primary)",
                  fontSize: "11.5px",
                  fontWeight: 600,
                  cursor: savingUpdate ? "wait" : "pointer",
                }}
              >
                {savingUpdate ? "Saving…" : "Record Status Update"}
              </button>
            </form>

            {/* Immutable Status History */}
            <div
              style={{
                padding: "9px 10px",
                borderRadius: "4px",
                border: "1px solid var(--border-subtle)",
                backgroundColor: "var(--bg-surface)",
              }}
            >
              <div
                style={{
                  display: "flex",
                  alignItems: "center",
                  gap: "5px",
                  fontSize: "10px",
                  fontWeight: 600,
                  textTransform: "uppercase",
                  letterSpacing: "0.05em",
                  color: "var(--text-muted)",
                  marginBottom: "7px",
                }}
              >
                <Clock size={11} />
                Immutable Status History ({detail.status_history.length})
              </div>

              <div style={{ display: "flex", flexDirection: "column", gap: "7px" }}>
                {detail.status_history.map((entry) => (
                  <div
                    key={entry.id}
                    style={{
                      paddingLeft: "8px",
                      borderLeft: "2px solid var(--border-strong)",
                      fontSize: "11px",
                    }}
                  >
                    <div className="mono" style={{ fontSize: "10.5px", color: "var(--text-primary)" }}>
                      {entry.from_status ? `${entry.from_status} → ` : ""}
                      <strong>{entry.to_status}</strong>
                    </div>
                    {entry.assigned_to && (
                      <div style={{ fontSize: "10.5px", color: "var(--accent-primary)" }}>
                        Assigned: {entry.assigned_to}
                      </div>
                    )}
                    {entry.note && (
                      <div style={{ fontSize: "10.5px", color: "var(--text-secondary)" }}>
                        {entry.note}
                      </div>
                    )}
                    <div className="mono" style={{ fontSize: "9.5px", color: "var(--text-muted)" }}>
                      {new Date(entry.changed_at).toLocaleString()}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </>
        )}
      </div>
    );
  }

  // Authority Queue View
  const totalAll = Object.values(statusCounts).reduce((a, b) => a + b, 0);

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "8px" }}>
      {/* Action Header */}
      <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: "6px" }}>
        <div className="mono" style={{ fontSize: "10.5px", color: "var(--text-secondary)" }}>
          Queue: {complaints.length} shown · {totalAll} total
        </div>
        <div style={{ display: "flex", gap: "5px" }}>
          <button
            type="button"
            onClick={() => void onRefreshQueue(filters)}
            disabled={loading}
            title="Refresh complaint queue"
            style={{
              padding: "4px 6px",
              borderRadius: "3px",
              border: "1px solid var(--border-strong)",
              backgroundColor: "var(--bg-surface)",
              color: "var(--text-secondary)",
              cursor: "pointer",
              display: "inline-flex",
              alignItems: "center",
            }}
          >
            <RefreshCw size={11} />
          </button>
          <button
            type="button"
            onClick={onOpenReportForm}
            style={{
              display: "inline-flex",
              alignItems: "center",
              gap: "4px",
              padding: "4px 8px",
              borderRadius: "3px",
              border: "1px solid rgba(56, 189, 248, 0.45)",
              backgroundColor: "rgba(56, 189, 248, 0.14)",
              color: "var(--accent-primary)",
              fontSize: "11px",
              fontWeight: 600,
              cursor: "pointer",
            }}
          >
            <Plus size={12} />
            Report
          </button>
        </div>
      </div>

      {/* Search + Filters */}
      <div
        style={{
          display: "flex",
          flexDirection: "column",
          gap: "5px",
          padding: "7px",
          borderRadius: "4px",
          border: "1px solid var(--border-subtle)",
          backgroundColor: "var(--bg-surface)",
        }}
      >
        <div style={{ position: "relative" }}>
          <Search
            size={12}
            color="var(--text-muted)"
            style={{ position: "absolute", left: "7px", top: "7px" }}
          />
          <input
            type="search"
            aria-label="Search complaints"
            placeholder="Search reference, ward, description…"
            value={filters.search}
            onChange={(e) =>
              setFilters((f) => ({ ...f, search: e.target.value }))
            }
            style={{
              width: "100%",
              padding: "4px 7px 4px 24px",
              borderRadius: "3px",
              border: "1px solid var(--border-strong)",
              backgroundColor: "var(--bg-panel)",
              color: "var(--text-primary)",
              fontSize: "11px",
            }}
          />
        </div>

        <select
          aria-label="Filter by category"
          value={filters.category}
          onChange={(e) =>
            setFilters((f) => ({
              ...f,
              category: e.target.value as IssueCategory | "",
            }))
          }
          style={{
            padding: "4px 6px",
            borderRadius: "3px",
            border: "1px solid var(--border-strong)",
            backgroundColor: "var(--bg-panel)",
            color: "var(--text-primary)",
            fontSize: "11px",
          }}
        >
          <option value="">All Categories</option>
          {CATEGORIES.map((c) => (
            <option key={c} value={c}>
              {ISSUE_CATEGORY_LABELS[c]}
            </option>
          ))}
        </select>

        <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "5px" }}>
          <select
            aria-label="Filter by severity"
            value={filters.severity}
            onChange={(e) =>
              setFilters((f) => ({
                ...f,
                severity: e.target.value as IssueSeverity | "",
              }))
            }
            style={{
              padding: "4px 6px",
              borderRadius: "3px",
              border: "1px solid var(--border-strong)",
              backgroundColor: "var(--bg-panel)",
              color: "var(--text-primary)",
              fontSize: "11px",
            }}
          >
            <option value="">All Severities</option>
            {SEVERITIES.map((s) => (
              <option key={s} value={s}>
                {SEVERITY_LABELS[s]}
              </option>
            ))}
          </select>

          <select
            aria-label="Filter by status"
            value={filters.status}
            onChange={(e) =>
              setFilters((f) => ({
                ...f,
                status: e.target.value as ComplaintStatus | "",
              }))
            }
            style={{
              padding: "4px 6px",
              borderRadius: "3px",
              border: "1px solid var(--border-strong)",
              backgroundColor: "var(--bg-panel)",
              color: "var(--text-primary)",
              fontSize: "11px",
            }}
          >
            <option value="">All Statuses</option>
            {STATUSES.map((st) => (
              <option key={st} value={st}>
                {st}
              </option>
            ))}
          </select>
        </div>
      </div>

      {/* Queue List */}
      {complaints.length === 0 ? (
        <div
          style={{
            padding: "14px 10px",
            borderRadius: "4px",
            border: "1px dashed var(--border-strong)",
            backgroundColor: "var(--bg-surface)",
            color: "var(--text-muted)",
            fontSize: "11.5px",
            textAlign: "center",
          }}
        >
          {loading
            ? "Loading CivicEye reports…"
            : "No matching CivicEye reports yet. Click Report to submit an issue on the Pune map."}
        </div>
      ) : (
        <div style={{ display: "flex", flexDirection: "column", gap: "6px" }}>
          {complaints.map((item) => (
            <button
              key={item.id}
              type="button"
              onClick={() => {
                onSelectComplaint(item);
                onFocusComplaint(item);
              }}
              style={{
                textAlign: "left",
                padding: "8px 9px",
                borderRadius: "4px",
                border: "1px solid var(--border-subtle)",
                backgroundColor: "var(--bg-surface)",
                cursor: "pointer",
                display: "flex",
                flexDirection: "column",
                gap: "3px",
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
                <span
                  className="mono"
                  style={{
                    fontSize: "10.5px",
                    fontWeight: 600,
                    color: "var(--accent-primary)",
                  }}
                >
                  {item.reference_code}
                </span>
                <span
                  className="mono"
                  style={{
                    fontSize: "9px",
                    padding: "1px 4px",
                    borderRadius: "3px",
                    border: `1px solid ${SEVERITY_COLORS[item.severity]}`,
                    color: SEVERITY_COLORS[item.severity],
                  }}
                >
                  {item.severity}
                </span>
              </div>

              <div
                style={{
                  fontSize: "11.5px",
                  fontWeight: 600,
                  color: "var(--text-primary)",
                }}
              >
                {ISSUE_CATEGORY_LABELS[item.category]}
              </div>

              <div
                style={{
                  fontSize: "11px",
                  color: "var(--text-secondary)",
                  overflow: "hidden",
                  textOverflow: "ellipsis",
                  whiteSpace: "nowrap",
                }}
              >
                {item.description}
              </div>

              <div
                className="mono"
                style={{
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "space-between",
                  gap: "6px",
                  fontSize: "9.5px",
                  color: "var(--text-muted)",
                  marginTop: "2px",
                }}
              >
                <span>
                  {item.jurisdiction}
                  {item.ward_name ? ` · ${item.ward_name}` : ""}
                </span>
                <span style={{ color: "var(--text-secondary)" }}>
                  {item.status}
                </span>
              </div>
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
