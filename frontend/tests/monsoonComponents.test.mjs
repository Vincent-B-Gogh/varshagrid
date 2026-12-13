import assert from "node:assert/strict";
import path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";
import React from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { createServer } from "vite";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const FRONTEND_ROOT = path.resolve(__dirname, "..");

const TEST_FIXTURE_EVENTS = [
  {
    id: 9001,
    reference_code: "TEST-FIXTURE-ALPHA",
    date_precision: "EXACT_DATE",
    date_label: "25 Sep 2019",
    title: "[TEST FIXTURE] Synthetic Monsoon Event Alpha",
    location_label: "Synthetic Ward Corridor (Test Fixture)",
    hazard_type: "PLUVIAL",
    authority_code: "PMC",
    event_year: 2019,
    verification_status: "VERIFIED",
    evidence_class: "HISTORICAL_DOCUMENTED",
    has_verified_footprint: true,
    provenance_summary: "Synthetic test fixture with 1 official citation & footprint",
  },
  {
    id: 9002,
    reference_code: "TEST-FIXTURE-BETA",
    date_precision: "UNKNOWN",
    date_label: "Date unknown",
    title: "[TEST FIXTURE] Synthetic Unknown-Date Event Beta",
    location_label: "PCMC Synthetic Sector (Test Fixture)",
    hazard_type: "RIVERINE",
    authority_code: "PCMC",
    event_year: null,
    verification_status: "PENDING_VERIFICATION",
    evidence_class: "HISTORICAL_DOCUMENTED",
    has_verified_footprint: false,
    provenance_summary: "Synthetic test fixture without spatial footprint",
  },
];

const TEST_FIXTURE_DETAIL_ALPHA = {
  id: 9001,
  reference_code: "TEST-FIXTURE-ALPHA",
  title: "[TEST FIXTURE] Synthetic Monsoon Event Alpha",
  summary: "Temporary synthetic event fixture for UI verification only.",
  description: "Not a real Pune historical event.",
  hazard_type: "PLUVIAL",
  severity: "HIGH",
  country_code: "IN",
  state_name: "Maharashtra",
  city_name: "Pune",
  authority_code: "PMC",
  primary_ward_name: "Kasba - Vishrambagwada",
  affected_wards: ["Kasba - Vishrambagwada"],
  locality_text: "Synthetic locality",
  centroid_lat: 18.51,
  centroid_lon: 73.85,
  date_precision: "EXACT_DATE",
  start_date: "2019-09-25",
  end_date: "2019-09-25",
  event_year: 2019,
  monsoon_year: 2019,
  date_label: "25 Sep 2019",
  occurred_at_utc: null,
  evidence_class: "HISTORICAL_DOCUMENTED",
  verification_status: "VERIFIED",
  superseded_by_event_id: null,
  sources: [
    {
      source_code: "TEST-SRC-1",
      title: "[TEST FIXTURE] Official Situation Bulletin",
      publisher: "Synthetic Test Archive",
      source_type: "GOV_REPORT",
      url: "https://example.org/test-fixture-bulletin",
      document_ref: "FIX-2019-01",
      publication_date: "2019-09-26",
      publication_date_precision: "EXACT_DATE",
      reliability_tier: "PRIMARY_OFFICIAL",
      access_restriction: "COPYRIGHT_CITATION_ONLY",
      copyright_note: "Test fixture citation attribution only.",
      citation_role: "PRIMARY_BASIS",
      page_or_section: "Section 2",
      evidence_description: "Synthetic documentary evidence entry.",
      link_verification_status: "VERIFIED",
    },
    {
      source_code: "TEST-SRC-UNSAFE",
      title: "[TEST FIXTURE] Unsafe Link Test",
      publisher: "Synthetic Test Archive",
      source_type: "NEWS",
      url: "javascript:alert(1)",
      document_ref: null,
      publication_date: null,
      publication_date_precision: "UNKNOWN",
      reliability_tier: "UNASSESSED",
      access_restriction: "PUBLIC",
      copyright_note: null,
      citation_role: "SUPPORTING",
      page_or_section: null,
      evidence_description: null,
      link_verification_status: "PROPOSED",
    },
  ],
  footprints: [
    {
      footprint_code: "TEST-FP-A",
      title: "[TEST FIXTURE] Alpha Polygon",
      mapping_method: "OFFICIAL_SURVEY",
      evidence_class: "HISTORICAL_DOCUMENTED",
      confidence_tier: "MODERATE",
      verification_status: "VERIFIED",
      spatial_accuracy_desc: "Synthetic polygon fixture",
      source_crs_text: "EPSG:4326",
      geometry_type: "Polygon",
      area_km2: 1.85,
      observation_start_date: "2019-09-25",
      observation_end_date: "2019-09-25",
    },
  ],
  footprint_count: 1,
  has_verified_footprint: true,
  linked_complaints_count: 3,
  provenance_summary: "Synthetic test fixture with 1 official citation & footprint",
  created_at: "2026-01-01T00:00:00Z",
  updated_at: "2026-01-01T00:00:00Z",
};

const TEST_FIXTURE_DETAIL_BETA = {
  ...TEST_FIXTURE_DETAIL_ALPHA,
  id: 9002,
  reference_code: "TEST-FIXTURE-BETA",
  title: "[TEST FIXTURE] Synthetic Unknown-Date Event Beta",
  hazard_type: "RIVERINE",
  authority_code: "PCMC",
  date_precision: "UNKNOWN",
  start_date: null,
  end_date: null,
  event_year: null,
  monsoon_year: null,
  date_label: "Date unknown",
  verification_status: "PENDING_VERIFICATION",
  sources: [],
  footprints: [],
  footprint_count: 0,
  has_verified_footprint: false,
  linked_complaints_count: 0,
  provenance_summary: "Synthetic test fixture without spatial footprint",
};

test("React Monsoon Memory components render empty, error, baseline, and populated fixture states accurately", async () => {
  const vite = await createServer({
    root: FRONTEND_ROOT,
    server: { middlewareMode: true, watch: null },
    appType: "custom",
    optimizeDeps: { noDiscovery: true },
  });

  try {
    const { TimelineBar } = await vite.ssrLoadModule("/src/components/panels/TimelineBar.tsx");
    const { MonsoonEventPanel } = await vite.ssrLoadModule("/src/components/panels/MonsoonEventPanel.tsx");
    const { MonsoonMemoryView } = await vite.ssrLoadModule("/src/components/panels/MonsoonMemoryView.tsx");
    const { KpiStrip } = await vite.ssrLoadModule("/src/components/panels/KpiStrip.tsx");
    const { FeatureInspector } = await vite.ssrLoadModule("/src/components/panels/FeatureInspector.tsx");
    const { PlannedModuleView } = await vite.ssrLoadModule("/src/components/layout/PlannedModuleView.tsx");
    const { NAV_DESTINATIONS } = await vite.ssrLoadModule("/src/config/navigation.ts");

    // 1. Empty state + Baseline separation
    const emptyTimelineHtml = renderToStaticMarkup(
      React.createElement(TimelineBar, {
        items: [],
        loading: false,
        error: null,
        selectedEventRef: null,
        onSelectEvent: () => {},
        onRetry: () => {},
      })
    );
    assert.match(emptyTimelineHtml, /Current Baseline/);
    assert.match(emptyTimelineHtml, /aria-pressed="true"/);
    assert.match(
      emptyTimelineHtml,
      /No documented Pune flood events are currently available in Monsoon Memory\./
    );
    assert.doesNotMatch(emptyTimelineHtml, /Maiduguri|FloodLens/);

    const emptyKpiHtml = renderToStaticMarkup(
      React.createElement(KpiStrip, {
        jurisdiction: "PMC",
        pmcWardCount: 15,
        pcmcWardCount: 66,
        riverCount: 12,
        roadCount: 40,
        facilityCount: 80,
        riverineFeatureCount: 0,
        pluvialFeatureCount: 0,
        osmLoading: false,
        osmError: null,
        civiceyeOnline: true,
        civiceyeTotalCount: 0,
        monsoonEventCount: 0,
        monsoonVerifiedFootprintCount: 0,
        monsoonLoading: false,
        monsoonError: null,
      })
    );
    assert.match(emptyKpiHtml, /0 Documented/);
    assert.match(emptyKpiHtml, /No Pune historical events stored/);

    // 2. Recoverable API failure state
    const errorTimelineHtml = renderToStaticMarkup(
      React.createElement(TimelineBar, {
        items: [],
        loading: false,
        error: "HTTP 500 (Internal Server Error)",
        selectedEventRef: null,
        onSelectEvent: () => {},
        onRetry: () => {},
      })
    );
    assert.match(errorTimelineHtml, /role="alert"/);
    assert.match(errorTimelineHtml, /Unable to load Monsoon Memory timeline/);
    assert.match(errorTimelineHtml, /Retry/);

    // 3. Populated timeline with synthetic fixtures (including UNKNOWN date)
    const populatedTimelineHtml = renderToStaticMarkup(
      React.createElement(TimelineBar, {
        items: TEST_FIXTURE_EVENTS,
        loading: false,
        error: null,
        selectedEventRef: "TEST-FIXTURE-ALPHA",
        onSelectEvent: () => {},
        onRetry: () => {},
      })
    );
    assert.match(populatedTimelineHtml, /\[TEST FIXTURE\] Synthetic Monsoon Event Alpha/);
    assert.match(populatedTimelineHtml, /Date Unknown/);
    assert.match(populatedTimelineHtml, /Verified Footprint/);
    assert.match(populatedTimelineHtml, /No Verified Footprint/);

    // 4. Event Inspector with populated Alpha fixture (links, provenance separation, clear button)
    const alphaPanelHtml = renderToStaticMarkup(
      React.createElement(MonsoonEventPanel, {
        selectedEventRef: "TEST-FIXTURE-ALPHA",
        eventDetail: TEST_FIXTURE_DETAIL_ALPHA,
        detailLoading: false,
        detailError: null,
        eventFootprints: {
          type: "FeatureCollection",
          features: [
            {
              type: "Feature",
              id: "TEST-FP-A",
              geometry: {
                type: "Polygon",
                coordinates: [[[73.81, 18.48], [73.84, 18.48], [73.84, 18.51], [73.81, 18.51], [73.81, 18.48]]],
              },
              properties: TEST_FIXTURE_DETAIL_ALPHA.footprints[0],
            },
          ],
        },
        footprintsLoading: false,
        footprintsError: null,
        onRetry: () => {},
        onClearEvent: () => {},
      })
    );
    assert.match(alphaPanelHtml, /Exact Calendar Date/);
    assert.match(alphaPanelHtml, /2019-09-25/);
    assert.match(alphaPanelHtml, /Primary Official Record/);
    assert.match(alphaPanelHtml, /Link: Verified/);
    assert.match(alphaPanelHtml, /Verification: Verified/);
    assert.match(alphaPanelHtml, /Moderate Analytical Confidence/);
    assert.match(alphaPanelHtml, /1\.85 km²/);
    assert.match(alphaPanelHtml, /https:\/\/example\.org\/test-fixture-bulletin/);
    assert.doesNotMatch(alphaPanelHtml, /javascript:/);
    assert.match(alphaPanelHtml, /Clear/);

    // 5. Event Inspector with Beta fixture (UNKNOWN date + 0 footprints)
    const betaPanelHtml = renderToStaticMarkup(
      React.createElement(MonsoonEventPanel, {
        selectedEventRef: "TEST-FIXTURE-BETA",
        eventDetail: TEST_FIXTURE_DETAIL_BETA,
        detailLoading: false,
        detailError: null,
        eventFootprints: { type: "FeatureCollection", features: [] },
        footprintsLoading: false,
        footprintsError: null,
        onRetry: () => {},
        onClearEvent: () => {},
      })
    );
    assert.match(betaPanelHtml, /Unknown Date/);
    assert.match(
      betaPanelHtml,
      /No geographic flood footprint is currently stored for this event\. Map viewport remains unchanged\./
    );

    // 6. FeatureInspector preserves existing tabs alongside new Event tab
    const inspectorHtml = renderToStaticMarkup(
      React.createElement(FeatureInspector, {
        feature: null,
        osmLastUpdated: null,
        osmError: null,
        open: true,
        onToggleOpen: () => {},
        activeTab: "event",
        onChangeTab: () => {},
        selectedEventRef: null,
        eventDetail: null,
        eventDetailLoading: false,
        eventDetailError: null,
        eventFootprints: null,
        footprintsLoading: false,
        footprintsError: null,
        onRetrySelectedEvent: () => {},
        onClearSelectedEvent: () => {},
        complaints: [],
        statusCounts: {
          SUBMITTED: 0,
          UNDER_REVIEW: 0,
          VERIFIED: 0,
          ASSIGNED: 0,
          IN_PROGRESS: 0,
          RESOLVED: 0,
          REJECTED: 0,
        },
        civiceyeOnline: true,
        civiceyeLoading: false,
        civiceyeError: null,
        selectedComplaintId: null,
        onSelectComplaint: () => {},
        onFocusComplaint: () => {},
        onOpenReportForm: () => {},
        onRefreshQueue: async () => {},
      })
    );
    assert.match(inspectorHtml, />Inspector</);
    assert.match(inspectorHtml, />Event</);
    assert.match(inspectorHtml, />CivicEye</);
    assert.match(inspectorHtml, />Sources</);

    // 7. Standalone Monsoon Memory view is active and does not falsely claim unimplemented
    const monsoonViewHtml = renderToStaticMarkup(
      React.createElement(MonsoonMemoryView, {
        onOpenInCommandCentre: () => {},
      })
    );
    assert.match(monsoonViewHtml, /ACTIVE MVP · PUNE READ API/);
    assert.match(monsoonViewHtml, /Geographic Footprint Availability/);
    assert.match(monsoonViewHtml, /Open Timeline in Command Centre/);
    assert.doesNotMatch(monsoonViewHtml, /PLANNED MODULE · NOT IMPLEMENTED/);

    // 8. Navigation destinations mark active vs planned accurately & PlannedModuleView handles FloodVision
    const statusById = Object.fromEntries(NAV_DESTINATIONS.map((d) => [d.id, d.status]));
    assert.deepEqual(statusById, {
      "command-centre": "active",
      floodvision: "planned",
      "monsoon-memory": "active",
      citypulse: "planned",
      "citizen-intelligence": "active",
      responseiq: "planned",
      "scenario-lab": "planned",
    });
    const floodVisionDest = NAV_DESTINATIONS.find((d) => d.id === "floodvision");
    const plannedHtml = renderToStaticMarkup(
      React.createElement(PlannedModuleView, {
        destination: floodVisionDest,
        onReturnToCommandCentre: () => {},
      })
    );
    assert.match(plannedHtml, /FloodVision/);
    assert.match(plannedHtml, /PLANNED MODULE · NOT IMPLEMENTED/);
  } finally {
    await vite.close();
  }
});
