import type {
  MonsoonEventDetail,
  MonsoonFootprintCollection,
  MonsoonFootprintFeature,
  MonsoonTimelineItem,
} from "../types/domain.ts";

export class MonsoonApiError extends Error {
  readonly status?: number;
  readonly isAbort: boolean;

  constructor(
    message: string,
    options?: { status?: number; isAbort?: boolean; cause?: unknown }
  ) {
    super(message, options?.cause !== undefined ? { cause: options.cause } : undefined);
    this.name = "MonsoonApiError";
    this.status = options?.status;
    this.isAbort = Boolean(options?.isAbort);
  }
}

export interface MonsoonRequestOptions {
  signal?: AbortSignal;
}

export interface MonsoonClientConfig {
  baseUrl?: string;
  fetchImpl?: typeof fetch;
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function isNonEmptyString(value: unknown): value is string {
  return typeof value === "string" && value.trim().length > 0;
}

function isOptionalString(value: unknown): value is string | null {
  return value === null || typeof value === "string";
}

function buildApiUrl(baseUrl: string, path: string): string {
  const trimmedBase = baseUrl.trim().replace(/\/+$/, "");
  const normalizedPath = path.startsWith("/") ? path : `/${path}`;
  return `${trimmedBase}${normalizedPath}`;
}

async function parseErrorDetail(response: Response): Promise<string> {
  const fallback = `HTTP ${response.status} (${response.statusText || "Request failed"})`;
  try {
    const body: unknown = await response.json();
    if (isRecord(body) && typeof body.detail === "string" && body.detail.trim()) {
      return body.detail;
    }
    return fallback;
  } catch {
    return fallback;
  }
}

export function validateTimelineResponse(payload: unknown): MonsoonTimelineItem[] {
  if (!Array.isArray(payload)) {
    throw new MonsoonApiError("Invalid Monsoon timeline response: expected an array.");
  }

  for (let i = 0; i < payload.length; i += 1) {
    const item = payload[i];
    if (!isRecord(item)) {
      throw new MonsoonApiError(
        `Invalid Monsoon timeline item at index ${i}: expected an object.`
      );
    }
    if (
      typeof item.id !== "number" ||
      !isNonEmptyString(item.reference_code) ||
      !isNonEmptyString(item.date_precision) ||
      !isNonEmptyString(item.date_label) ||
      !isNonEmptyString(item.title) ||
      typeof item.location_label !== "string" ||
      !isNonEmptyString(item.hazard_type) ||
      !isNonEmptyString(item.authority_code) ||
      !isNonEmptyString(item.verification_status) ||
      !isNonEmptyString(item.evidence_class) ||
      typeof item.has_verified_footprint !== "boolean" ||
      typeof item.provenance_summary !== "string"
    ) {
      throw new MonsoonApiError(
        `Invalid Monsoon timeline item at index ${i}: missing required fields.`
      );
    }
  }

  return payload as MonsoonTimelineItem[];
}

export function validateEventDetailResponse(payload: unknown): MonsoonEventDetail {
  if (!isRecord(payload)) {
    throw new MonsoonApiError("Invalid Monsoon event detail response: expected an object.");
  }
  if (
    typeof payload.id !== "number" ||
    !isNonEmptyString(payload.reference_code) ||
    !isNonEmptyString(payload.title) ||
    typeof payload.summary !== "string" ||
    !isOptionalString(payload.description) ||
    !isNonEmptyString(payload.hazard_type) ||
    !isNonEmptyString(payload.city_name) ||
    !isNonEmptyString(payload.authority_code) ||
    !isNonEmptyString(payload.date_precision) ||
    !isNonEmptyString(payload.date_label) ||
    !isNonEmptyString(payload.evidence_class) ||
    !isNonEmptyString(payload.verification_status) ||
    !Array.isArray(payload.affected_wards) ||
    !Array.isArray(payload.sources) ||
    !Array.isArray(payload.footprints) ||
    typeof payload.footprint_count !== "number" ||
    typeof payload.has_verified_footprint !== "boolean" ||
    typeof payload.linked_complaints_count !== "number" ||
    typeof payload.provenance_summary !== "string"
  ) {
    throw new MonsoonApiError(
      "Invalid Monsoon event detail response: missing required fields."
    );
  }

  return payload as unknown as MonsoonEventDetail;
}

export function validateFootprintsResponse(
  payload: unknown
): MonsoonFootprintCollection {
  if (!isRecord(payload) || payload.type !== "FeatureCollection") {
    throw new MonsoonApiError(
      "Invalid Monsoon footprints response: expected a GeoJSON FeatureCollection."
    );
  }
  if (!Array.isArray(payload.features)) {
    throw new MonsoonApiError(
      "Invalid Monsoon footprints response: features must be an array."
    );
  }

  const validFeatures: MonsoonFootprintFeature[] = [];
  for (let i = 0; i < payload.features.length; i += 1) {
    const feat = payload.features[i];
    if (!isRecord(feat) || feat.type !== "Feature") {
      throw new MonsoonApiError(
        `Invalid Monsoon footprint feature at index ${i}: expected a GeoJSON Feature.`
      );
    }
    if (!isRecord(feat.geometry) || !isRecord(feat.properties)) {
      throw new MonsoonApiError(
        `Invalid Monsoon footprint feature at index ${i}: missing geometry or properties.`
      );
    }
    validFeatures.push(feat as unknown as MonsoonFootprintFeature);
  }

  return {
    type: "FeatureCollection",
    features: validFeatures,
  };
}

function isAbortFailure(err: unknown, signal?: AbortSignal): boolean {
  if (signal?.aborted) return true;
  if (err instanceof DOMException && err.name === "AbortError") return true;
  return err instanceof Error && err.name === "AbortError";
}

export function createMonsoonClient(config: MonsoonClientConfig = {}) {
  const baseUrl = config.baseUrl ?? "";
  const fetchFn = config.fetchImpl ?? globalThis.fetch;

  async function requestJson(
    path: string,
    options?: MonsoonRequestOptions
  ): Promise<unknown> {
    if (options?.signal?.aborted) {
      throw new MonsoonApiError("Request cancelled.", { isAbort: true });
    }

    let response: Response;
    try {
      response = await fetchFn(buildApiUrl(baseUrl, path), {
        method: "GET",
        headers: { Accept: "application/json" },
        signal: options?.signal,
      });
    } catch (err) {
      if (isAbortFailure(err, options?.signal)) {
        throw new MonsoonApiError("Request cancelled.", {
          isAbort: true,
          cause: err,
        });
      }
      const message =
        err instanceof Error && err.message
          ? `Network error contacting Monsoon Memory API: ${err.message}`
          : "Network error contacting Monsoon Memory API.";
      throw new MonsoonApiError(message, { cause: err });
    }

    if (!response.ok) {
      const detail = await parseErrorDetail(response);
      throw new MonsoonApiError(detail, { status: response.status });
    }

    try {
      return await response.json();
    } catch (err) {
      throw new MonsoonApiError("Monsoon Memory API returned invalid JSON.", {
        status: response.status,
        cause: err,
      });
    }
  }

  return {
    async fetchMonsoonTimeline(
      options?: MonsoonRequestOptions
    ): Promise<MonsoonTimelineItem[]> {
      const raw = await requestJson("/api/v1/monsoon/timeline", options);
      return validateTimelineResponse(raw);
    },

    async fetchMonsoonEventDetail(
      referenceCode: string,
      options?: MonsoonRequestOptions
    ): Promise<MonsoonEventDetail> {
      const trimmed = referenceCode.trim();
      if (!trimmed) {
        throw new MonsoonApiError("Event reference code is required.");
      }
      const raw = await requestJson(
        `/api/v1/monsoon/events/${encodeURIComponent(trimmed)}`,
        options
      );
      return validateEventDetailResponse(raw);
    },

    async fetchMonsoonEventFootprints(
      referenceCode: string,
      options?: MonsoonRequestOptions
    ): Promise<MonsoonFootprintCollection> {
      const trimmed = referenceCode.trim();
      if (!trimmed) {
        throw new MonsoonApiError("Event reference code is required.");
      }
      const raw = await requestJson(
        `/api/v1/monsoon/events/${encodeURIComponent(trimmed)}/footprints`,
        options
      );
      return validateFootprintsResponse(raw);
    },
  };
}
