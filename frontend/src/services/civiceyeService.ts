import { env } from "../config/env";
import type {
  ComplaintDetail,
  ComplaintFilters,
  ComplaintListResponse,
  ComplaintStatus,
  CreateComplaintInput,
  IssueCategory,
  IssueSeverity,
  UpdateComplaintStatusInput,
} from "../types/domain";

export const ISSUE_CATEGORY_LABELS: Record<IssueCategory, string> = {
  pothole_road_damage: "Potholes & Damaged Roads",
  blocked_stormwater_drain: "Blocked Stormwater Drains",
  waterlogging: "Waterlogging",
  garbage_accumulation: "Garbage Accumulation",
  broken_streetlight: "Broken Streetlights",
  water_supply: "Water Supply Problems",
  fallen_tree: "Fallen Trees",
  other_civic_hazard: "Other Civic Hazards",
};

export const SEVERITY_LABELS: Record<IssueSeverity, string> = {
  LOW: "Low",
  MEDIUM: "Medium",
  HIGH: "High",
  CRITICAL: "Critical",
};

export const COMPLAINT_STATUS_LABELS: Record<ComplaintStatus, string> = {
  SUBMITTED: "Submitted",
  UNDER_REVIEW: "Under Review",
  VERIFIED: "Verified",
  ASSIGNED: "Assigned",
  IN_PROGRESS: "In Progress",
  RESOLVED: "Resolved",
  REJECTED: "Rejected",
};

export const ALLOWED_IMAGE_MIME_TYPES = [
  "image/jpeg",
  "image/png",
  "image/webp",
] as const;

export const MAX_IMAGE_BYTES = 5 * 1024 * 1024;

function apiUrl(path: string): string {
  const base = env.apiBaseUrl.replace(/\/+$/, "");
  return base ? `${base}${path}` : path;
}

export function resolveAttachmentUrl(
  attachmentUrl: string | null | undefined
): string | null {
  if (!attachmentUrl) return null;
  if (attachmentUrl.startsWith("http://") || attachmentUrl.startsWith("https://")) {
    return attachmentUrl;
  }
  return apiUrl(attachmentUrl);
}

async function parseErrorDetail(response: Response): Promise<string> {
  try {
    const body = (await response.json()) as { detail?: unknown };
    if (typeof body.detail === "string") return body.detail;
    if (Array.isArray(body.detail)) {
      return body.detail
        .map((item) =>
          typeof item === "object" && item && "msg" in item
            ? String((item as { msg: unknown }).msg)
            : JSON.stringify(item)
        )
        .join("; ");
    }
  } catch {
    // ignore non-JSON errors
  }
  return `HTTP ${response.status} (${response.statusText || "Request failed"})`;
}

export async function checkCivicEyeHealth(signal?: AbortSignal): Promise<{
  status: string;
  database: string;
  wards_loaded: Record<string, number>;
  auth_mode: string;
}> {
  const resp = await fetch(apiUrl("/api/v1/health"), { signal });
  if (!resp.ok) {
    throw new Error(await parseErrorDetail(resp));
  }
  return resp.json();
}

export async function fetchComplaints(
  filters?: Partial<ComplaintFilters>,
  signal?: AbortSignal
): Promise<ComplaintListResponse> {
  const params = new URLSearchParams();
  if (filters?.search?.trim()) params.set("search", filters.search.trim());
  if (filters?.category) params.set("category", filters.category);
  if (filters?.severity) params.set("severity", filters.severity);
  if (filters?.status) params.set("status", filters.status);
  if (filters?.jurisdiction && filters.jurisdiction !== "ALL") {
    params.set("jurisdiction", filters.jurisdiction);
  }
  const qs = params.toString();
  const resp = await fetch(
    apiUrl(`/api/v1/civiceye/complaints${qs ? `?${qs}` : ""}`),
    { signal }
  );
  if (!resp.ok) {
    throw new Error(await parseErrorDetail(resp));
  }
  return resp.json();
}

export async function fetchComplaintDetail(
  identifier: string | number,
  signal?: AbortSignal
): Promise<ComplaintDetail> {
  const resp = await fetch(
    apiUrl(`/api/v1/civiceye/complaints/${encodeURIComponent(String(identifier))}`),
    { signal }
  );
  if (!resp.ok) {
    throw new Error(await parseErrorDetail(resp));
  }
  return resp.json();
}

export async function createComplaint(
  input: CreateComplaintInput
): Promise<ComplaintDetail> {
  const form = new FormData();
  form.append("category", input.category);
  form.append("description", input.description.trim());
  form.append("severity", input.severity);
  form.append("latitude", String(input.latitude));
  form.append("longitude", String(input.longitude));
  form.append("submitted_at", new Date().toISOString());
  if (input.photo) {
    form.append("photo", input.photo);
  }

  const resp = await fetch(apiUrl("/api/v1/civiceye/complaints"), {
    method: "POST",
    body: form,
  });
  if (!resp.ok) {
    throw new Error(await parseErrorDetail(resp));
  }
  return resp.json();
}

export async function updateComplaintStatus(
  identifier: string | number,
  payload: UpdateComplaintStatusInput
): Promise<ComplaintDetail> {
  const resp = await fetch(
    apiUrl(
      `/api/v1/civiceye/complaints/${encodeURIComponent(
        String(identifier)
      )}/status`
    ),
    {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }
  );
  if (!resp.ok) {
    throw new Error(await parseErrorDetail(resp));
  }
  return resp.json();
}
