import assert from "node:assert/strict";
import test from "node:test";
import { MonsoonApiError, createMonsoonClient } from "../src/services/monsoonClient.ts";
import {
  computeFeatureCollectionBounds,
  sanitizeMonsoonFootprintCollection,
} from "../src/utils/geometry.ts";
import { syncMonsoonFootprintOnMap } from "../src/utils/monsoonMapSync.ts";
import {
  formatConfidenceTierLabel,
  formatDatePrecisionLabel,
  formatMonsoonDateBounds,
  formatSourceReliabilityLabel,
  formatVerificationBadge,
  isSafeExternalUrl,
  isSelectionResultCurrent,
} from "../src/utils/monsoonFormat.ts";

function jsonResponse(body: unknown, status = 200, statusText = "OK"): Response {
  return new Response(JSON.stringify(body), {
    status,
    statusText,
    headers: { "Content-Type": "application/json" },
  });
}

test("fetchMonsoonTimeline handles valid items and empty database arrays", async () => {
  const sampleItem = {
    id: 1,
    reference_code: "MM-PUNE-2019-001",
    date_precision: "EXACT_DATE",
    date_label: "25 Sep 2019",
    title: "Ambil Odha Flash Flood",
    location_label: "Katraj & Sahakarnagar, PMC",
    hazard_type: "PLUVIAL",
    authority_code: "PMC",
    event_year: 2019,
    verification_status: "VERIFIED",
    evidence_class: "HISTORICAL_DOCUMENTED",
    has_verified_footprint: true,
    provenance_summary: "1 verified official source · Verified footprint",
  };

  let requestedUrl = "";
  const client = createMonsoonClient({
    baseUrl: "http://127.0.0.1:8000/",
    fetchImpl: async (input) => {
      requestedUrl = String(input);
      return jsonResponse([sampleItem]);
    },
  });

  const items = await client.fetchMonsoonTimeline();
  assert.equal(requestedUrl, "http://127.0.0.1:8000/api/v1/monsoon/timeline");
  assert.equal(items.length, 1);
  assert.equal(items[0].reference_code, "MM-PUNE-2019-001");

  const emptyClient = createMonsoonClient({
    fetchImpl: async () => jsonResponse([]),
  });
  const emptyItems = await emptyClient.fetchMonsoonTimeline();
  assert.deepEqual(emptyItems, []);
});

test("fetchMonsoonTimeline surfaces HTTP detail and rejects malformed shapes", async () => {
  const errorClient = createMonsoonClient({
    fetchImpl: async () =>
      jsonResponse({ detail: "Database temporarily unavailable" }, 503, "Service Unavailable"),
  });

  await assert.rejects(
    () => errorClient.fetchMonsoonTimeline(),
    (err: unknown) =>
      err instanceof MonsoonApiError &&
      err.status === 503 &&
      err.message.includes("Database temporarily unavailable")
  );

  const malformedClient = createMonsoonClient({
    fetchImpl: async () => jsonResponse({ items: [] }),
  });

  await assert.rejects(
    () => malformedClient.fetchMonsoonTimeline(),
    (err: unknown) =>
      err instanceof MonsoonApiError && err.message.includes("expected an array")
  );
});

test("fetchMonsoonEventDetail encodes reference codes, validates shapes, and supports AbortController", async () => {
  let calledUrl = "";
  const detailPayload = {
    id: 4,
    reference_code: "MM/PUNE 2024",
    title: "Mutha Bank Inundation",
    summary: "Documented overflow along Ekta Nagari.",
    description: null,
    hazard_type: "RIVERINE",
    severity: "HIGH",
    country_code: "IN",
    state_name: "Maharashtra",
    city_name: "Pune",
    authority_code: "PMC",
    primary_ward_name: "Sinhagad Road",
    affected_wards: ["Sinhagad Road"],
    locality_text: "Ekta Nagari",
    centroid_lat: 18.48,
    centroid_lon: 73.83,
    date_precision: "UNKNOWN",
    start_date: null,
    end_date: null,
    event_year: null,
    monsoon_year: 2024,
    date_label: "Date unknown",
    occurred_at_utc: null,
    evidence_class: "HISTORICAL_DOCUMENTED",
    verification_status: "PENDING_VERIFICATION",
    superseded_by_event_id: null,
    sources: [],
    footprints: [],
    footprint_count: 0,
    has_verified_footprint: false,
    linked_complaints_count: 2,
    provenance_summary: "Pending verification",
    created_at: "2026-01-01T00:00:00Z",
    updated_at: "2026-01-01T00:00:00Z",
  };

  const client = createMonsoonClient({
    fetchImpl: async (input) => {
      calledUrl = String(input);
      return jsonResponse(detailPayload);
    },
  });

  const detail = await client.fetchMonsoonEventDetail("MM/PUNE 2024");
  assert.equal(calledUrl, "/api/v1/monsoon/events/MM%2FPUNE%202024");
  assert.equal(detail.date_precision, "UNKNOWN");

  const controller = new AbortController();
  const abortClient = createMonsoonClient({
    fetchImpl: async (_input, init) => {
      return new Promise<Response>((_resolve, reject) => {
        init?.signal?.addEventListener("abort", () => {
          reject(new DOMException("Aborted", "AbortError"));
        });
      });
    },
  });

  const pending = abortClient.fetchMonsoonEventDetail("MM-1", {
    signal: controller.signal,
  });
  controller.abort();

  await assert.rejects(
    () => pending,
    (err: unknown) => err instanceof MonsoonApiError && err.isAbort === true
  );
});

test("fetchMonsoonEventFootprints validates RFC 7946 FeatureCollection responses", async () => {
  const validFc = {
    type: "FeatureCollection",
    features: [
      {
        type: "Feature",
        id: "FP-1",
        geometry: {
          type: "Polygon",
          coordinates: [
            [
              [73.82, 18.48],
              [73.84, 18.48],
              [73.84, 18.5],
              [73.82, 18.5],
              [73.82, 18.48],
            ],
          ],
        },
        properties: {
          footprint_code: "FP-1",
          title: "Ekta Nagari Bank",
          mapping_method: "OFFICIAL_SURVEY",
          evidence_class: "HISTORICAL_DOCUMENTED",
          confidence_tier: "MODERATE",
          verification_status: "VERIFIED",
          spatial_accuracy_desc: "Ward-level survey polygon",
          area_km2: 1.85,
          observation_start_date: "2024-07-25",
          observation_end_date: "2024-07-25",
        },
      },
    ],
  };

  const client = createMonsoonClient({
    fetchImpl: async () => jsonResponse(validFc),
  });
  const fc = await client.fetchMonsoonEventFootprints("MM-PUNE-2024-001");
  assert.equal(fc.features.length, 1);

  const badClient = createMonsoonClient({
    fetchImpl: async () => jsonResponse({ type: "Feature" }),
  });
  await assert.rejects(
    () => badClient.fetchMonsoonEventFootprints("MM-PUNE-2024-001"),
    (err: unknown) => err instanceof MonsoonApiError
  );
});

test("isSelectionResultCurrent suppresses stale or aborted event responses", () => {
  assert.equal(isSelectionResultCurrent(1, 1, false), true);
  assert.equal(isSelectionResultCurrent(2, 1, false), false);
  assert.equal(isSelectionResultCurrent(2, 2, true), false);
});

test("computeFeatureCollectionBounds computes combined bounds and rejects empty/invalid footprints", () => {
  assert.equal(computeFeatureCollectionBounds(null), null);
  assert.equal(
    computeFeatureCollectionBounds({ type: "FeatureCollection", features: [] }),
    null
  );

  const mixedCollection = {
    type: "FeatureCollection" as const,
    features: [
      {
        type: "Feature" as const,
        geometry: {
          type: "Polygon" as const,
          coordinates: [
            [
              [73.81, 18.48],
              [73.83, 18.48],
              [73.83, 18.5],
              [73.81, 18.5],
              [73.81, 18.48],
            ],
          ],
        },
        properties: {},
      },
      {
        type: "Feature" as const,
        geometry: {
          type: "MultiPolygon" as const,
          coordinates: [
            [
              [
                [73.79, 18.61],
                [73.86, 18.61],
                [73.86, 18.64],
                [73.79, 18.64],
                [73.79, 18.61],
              ],
            ],
          ],
        },
        properties: {},
      },
    ],
  };

  assert.deepEqual(computeFeatureCollectionBounds(mixedCollection), [
    [73.79, 18.48],
    [73.86, 18.64],
  ]);

  const dirtyCollection = {
    type: "FeatureCollection" as const,
    features: [
      {
        type: "Feature" as const,
        geometry: {
          type: "Polygon" as const,
          coordinates: [[[Number.NaN, 18.5], [73.8, 18.5], [73.8, 18.6], [Number.NaN, 18.5]]],
        },
        properties: {},
      },
      mixedCollection.features[0],
    ],
  };

  const sanitized = sanitizeMonsoonFootprintCollection(dirtyCollection);
  assert.equal(sanitized.features.length, 1);
  assert.deepEqual(computeFeatureCollectionBounds(sanitized), [
    [73.81, 18.48],
    [73.83, 18.5],
  ]);
});

test("Monsoon formatting and URL safety helpers enforce provenance separation and safe links", () => {
  assert.equal(
    isSafeExternalUrl("https://pmc.gov.in/flood-report.pdf"),
    "https://pmc.gov.in/flood-report.pdf"
  );
  assert.equal(isSafeExternalUrl("http://example.org/doc"), "http://example.org/doc");
  assert.equal(isSafeExternalUrl("javascript:alert(1)"), null);
  assert.equal(isSafeExternalUrl("data:text/html,<script>"), null);
  assert.equal(isSafeExternalUrl("/relative/path"), null);
  assert.equal(isSafeExternalUrl(null), null);

  assert.equal(formatDatePrecisionLabel("UNKNOWN"), "Unknown Date");
  assert.equal(
    formatMonsoonDateBounds("UNKNOWN", "Date unknown", null, null),
    "Date unknown"
  );
  assert.equal(
    formatMonsoonDateBounds("DATE_RANGE", "Jul–Aug 2024", "2024-07-25", "2024-08-04"),
    "2024-07-25 to 2024-08-04"
  );

  assert.equal(formatVerificationBadge("APPROXIMATE_REFERENCE").label, "Approximate Reference");
  assert.equal(formatConfidenceTierLabel("HIGH"), "High Analytical Confidence");
  assert.equal(formatSourceReliabilityLabel("PRIMARY_OFFICIAL"), "Primary Official Record");
});

test("syncMonsoonFootprintOnMap replaces overlays, preserves viewport when empty, and resets on clear", () => {
  let currentData: unknown = null;
  const fitCalls: Array<{ bounds: [[number, number], [number, number]]; options: unknown }> = [];

  const fakeMap = {
    getSource(id: string) {
      if (id !== "monsoon-footprint") return undefined;
      return {
        setData(fc: unknown) {
          currentData = fc;
        },
      };
    },
    fitBounds(bounds: [[number, number], [number, number]], options?: Record<string, unknown>) {
      fitCalls.push({ bounds, options });
    },
  };

  const alphaFootprints = {
    type: "FeatureCollection" as const,
    features: [
      {
        type: "Feature" as const,
        id: "TEST-FP-A",
        geometry: {
          type: "Polygon" as const,
          coordinates: [
            [
              [73.81, 18.48],
              [73.84, 18.48],
              [73.84, 18.51],
              [73.81, 18.51],
              [73.81, 18.48],
            ],
          ],
        },
        properties: {
          footprint_code: "TEST-FP-A",
          title: "[TEST FIXTURE] Alpha Polygon",
          mapping_method: "OFFICIAL_SURVEY" as const,
          evidence_class: "HISTORICAL_DOCUMENTED" as const,
          confidence_tier: "MODERATE" as const,
          verification_status: "VERIFIED" as const,
          spatial_accuracy_desc: null,
          area_km2: 2.1,
          observation_start_date: null,
          observation_end_date: null,
        },
      },
    ],
  };

  const betaFootprints = {
    type: "FeatureCollection" as const,
    features: [
      {
        ...alphaFootprints.features[0],
        id: "TEST-FP-B",
        geometry: {
          type: "Polygon" as const,
          coordinates: [
            [
              [73.75, 18.60],
              [73.79, 18.60],
              [73.79, 18.64],
              [73.75, 18.64],
              [73.75, 18.60],
            ],
          ],
        },
      },
    ],
  };

  // 1. Select Event A -> renders Alpha Polygon and fits bounds once
  const r1 = syncMonsoonFootprintOnMap({
    map: fakeMap,
    selectedEventRef: "TEST-EVT-A",
    monsoonFootprints: alphaFootprints,
    lastFittedKey: null,
  });
  assert.equal(r1.didFitBounds, true);
  assert.equal(r1.renderedCount, 1);
  assert.equal(fitCalls.length, 1);
  assert.deepEqual(fitCalls[0].bounds, [
    [73.81, 18.48],
    [73.84, 18.51],
  ]);

  // 2. Unrelated re-render with same event + count does not refit bounds
  const r2 = syncMonsoonFootprintOnMap({
    map: fakeMap,
    selectedEventRef: "TEST-EVT-A",
    monsoonFootprints: alphaFootprints,
    lastFittedKey: r1.nextFittedKey,
  });
  assert.equal(r2.didFitBounds, false);
  assert.equal(fitCalls.length, 1);

  // 3. Switch to Event B -> replaces Alpha with Beta and fits bounds to Beta
  const r3 = syncMonsoonFootprintOnMap({
    map: fakeMap,
    selectedEventRef: "TEST-EVT-B",
    monsoonFootprints: betaFootprints,
    lastFittedKey: r2.nextFittedKey,
  });
  assert.equal(r3.didFitBounds, true);
  assert.equal(fitCalls.length, 2);
  assert.deepEqual(fitCalls[1].bounds, [
    [73.75, 18.60],
    [73.79, 18.64],
  ]);
  assert.equal((currentData as { features: Array<{ id: string }> }).features[0].id, "TEST-FP-B");

  // 4. Switch to Event C with 0 footprints -> clears overlay and does NOT move viewport
  const r4 = syncMonsoonFootprintOnMap({
    map: fakeMap,
    selectedEventRef: "TEST-EVT-C",
    monsoonFootprints: { type: "FeatureCollection", features: [] },
    lastFittedKey: r3.nextFittedKey,
  });
  assert.equal(r4.didFitBounds, false);
  assert.equal(r4.renderedCount, 0);
  assert.equal(fitCalls.length, 2);
  assert.equal((currentData as { features: unknown[] }).features.length, 0);

  // 5. Clear selection -> clears overlay and resets fitted key
  const r5 = syncMonsoonFootprintOnMap({
    map: fakeMap,
    selectedEventRef: null,
    monsoonFootprints: null,
    lastFittedKey: r4.nextFittedKey,
  });
  assert.equal(r5.nextFittedKey, null);
  assert.equal(r5.didFitBounds, false);
  assert.equal((currentData as { features: unknown[] }).features.length, 0);
});
