// Browser-independent tests for ASTM D5430-13 single & roll-batch parsing, Preprocessed data URLs, presets, alignment, and RBAC state.
import assert from "node:assert/strict";
import test from "node:test";
import {
  MANAGER_REQUIRED_TOOLTIP,
  assignAstmDefectPoints,
  buildRoleHeaders,
  canAccessRoute,
  canPerformManagerAction,
  computeSpatialMapPoints,
  defaultRouteForRole,
  evaluatePasswordStrength,
  formatCleanYieldFrames,
  formatDensityAndYield,
  formatEdgeLatency,
  formatFrameLatencyBadge,
  formatRoleLabel,
  getGradeBandsForPreset,
  normalizeLoomId,
  normalizeRole,
  normalizeShift,
  normalizeTheme,
  parseAnalysis,
  parseAuthResponse,
  parseMachineHealthSummary,
  parseMachineReportsList,
  parseRollAnalysis,
  recalculateAstmInspection,
} from "../lib/analysis.ts";

const SAMPLE_DATA_URL =
  "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jRZkAAAAASUVORK5CYII=";

const enrichedPayload = {
  analysis_id: "a".repeat(32),
  media_type: "image",
  annotated_url: `/api/results/${"a".repeat(32)}/annotated.png`,
  preprocessed_image: SAMPLE_DATA_URL,
  total_points: 4,
  raw_total_points: 5,
  capped_penalty_points: 4,
  total_roll_penalty_points: 4,
  points_per_100_sq_yds: 16.0,
  grade: "A",
  grading_standard: "ASTM D5430-13",
  grading_preset: "standard",
  pixels_per_inch: 25.4,
  fabric_width_inches: 60.0,
  inspected_length_inches: 15.0,
  defect_count: 2,
  needs_review_count: 1,
  clean_yield_percent: 0.0,
  clean_frames_count: 0,
  total_frames: 1,
  track_alignment_warning: true,
  track_alignment_message:
    "Repeated defect alignment detected along X-track — inspect loom/needle alignment",
  aligned_track_x: 0.25,
  aligned_defect_count: 2,
  defect_breakdown_by_class: {
    hole: { count: 1, points: 4 },
    stain: { count: 1, points: 1 },
  },
  detections: [
    {
      class_name: "hole",
      confidence: 0.91,
      xyxy: [140, 40, 180, 80],
      penalty_points: 4,
      width_inches: 1.5748,
      height_inches: 1.5748,
      max_dimension_inches: 1.5748,
      normalized_x_center: 0.25,
      normalized_y_center: 0.0938,
      needs_review: false,
      review_reason: null,
      frame_index: null,
      time_seconds: null,
    },
    {
      class_name: "stain",
      confidence: 0.34,
      xyxy: [145, 220, 175, 250],
      penalty_points: 1,
      width_inches: 1.1811,
      height_inches: 1.1811,
      max_dimension_inches: 1.1811,
      normalized_x_center: 0.25,
      normalized_y_center: 0.3672,
      needs_review: true,
      review_reason: "Low confidence detection — verify before penalizing",
      frame_index: null,
      time_seconds: null,
    },
  ],
  provisional: true,
  policy: "demo-v1",
  model_sha256: "b".repeat(64),
  frames_processed: 1,
  counting_basis: "image observations",
  warnings: ["ASTM D5430-13"],
  image_width: 640,
  image_height: 381,
  baseline_configured: true,
  baseline_similarity_score: 96.4,
  weave_deviation_flag: false,
  latency_ms: 38.5,
  user_role: "manager",
};

test("parses enriched ASTM D5430-13 backend payload with preprocessed_image data URL", () => {
  const parsed = parseAnalysis(enrichedPayload);
  assert.equal(parsed.grade, "A");
  assert.equal(parsed.grading_standard, "ASTM D5430-13");
  assert.equal(parsed.preprocessed_image, SAMPLE_DATA_URL);
  assert.equal(parsed.points_per_100_sq_yds, 16.0);
  assert.equal(parsed.needs_review_count, 1);
  assert.equal(parsed.track_alignment_warning, true);
  assert.equal(parsed.baseline_similarity_score, 96.4);
  assert.equal(parsed.user_role, "manager");
});

test("rejects malformed responses and untrusted result or preprocessed URLs", () => {
  for (const bad of [
    null,
    {},
    { ...enrichedPayload, grade: "PASS" },
    { ...enrichedPayload, provisional: false },
    { ...enrichedPayload, annotated_url: "https://untrusted.example/image.png" },
    {
      ...enrichedPayload,
      preprocessed_image: "https://untrusted.example/preprocessed.png",
    },
    {
      ...enrichedPayload,
      detections: [{ ...enrichedPayload.detections[0], confidence: NaN }],
    },
  ]) {
    assert.throws(() => parseAnalysis(bad));
  }
});

test("applies ASTM D5430-13 defect sizing, hole rule, 4-point frame cap, and presets", () => {
  assert.equal(assignAstmDefectPoints("stain", 3.0), 1);
  assert.equal(assignAstmDefectPoints("stain", 5.5), 2);
  assert.equal(assignAstmDefectPoints("crease", 8.0), 3);
  assert.equal(assignAstmDefectPoints("edge_damage", 9.5), 4);
  assert.equal(assignAstmDefectPoints("hole", 1.0), 2);
  assert.equal(assignAstmDefectPoints("hole", 1.2), 4);

  const std = recalculateAstmInspection(
    enrichedPayload.detections,
    new Set(),
    {
      gradingPreset: "standard",
      inspectedLengthInches: 15.0,
      fabricWidthInches: 60.0,
      imageWidth: 640,
      imageHeight: 381,
    },
  );
  assert.equal(std.rawTotalPoints, 5);
  assert.equal(std.cappedPenaltyPoints, 4);
  assert.equal(std.pointsPer100SqYds, 16.0);
  assert.equal(std.grade, "A");
  assert.equal(std.needsReviewCount, 1);
  assert.equal(std.trackAlignmentWarning, true);
  assert.equal(std.shouldShowEscalationToast, true);

  const strict = recalculateAstmInspection(
    enrichedPayload.detections,
    new Set(),
    {
      gradingPreset: "export_strict",
      inspectedLengthInches: 15.0,
      fabricWidthInches: 60.0,
      imageWidth: 640,
      imageHeight: 381,
    },
  );
  assert.equal(strict.grade, "B");

  const afterDismiss = recalculateAstmInspection(
    enrichedPayload.detections,
    new Set([0]),
    {
      gradingPreset: "export_strict",
      inspectedLengthInches: 15.0,
      fabricWidthInches: 60.0,
      imageWidth: 640,
      imageHeight: 381,
    },
  );
  assert.equal(afterDismiss.cappedPenaltyPoints, 1);
  assert.equal(afterDismiss.pointsPer100SqYds, 4.0);
  assert.equal(afterDismiss.grade, "A");
  assert.equal(afterDismiss.trackAlignmentWarning, false);
  assert.equal(afterDismiss.shouldShowEscalationToast, false);
});

test("aggregates multi-image roll batch per-frame 4-point caps, clean yield, and cross-frame dismissal", () => {
  const f1Id = "1".repeat(32);
  const f2Id = "2".repeat(32);
  const f3Id = "3".repeat(32);
  const rollDetections = [
    {
      ...enrichedPayload.detections[0],
      xyxy: [140, 40, 180, 80],
      frame_index: 0,
    },
    {
      ...enrichedPayload.detections[0],
      xyxy: [420, 40, 460, 80],
      frame_index: 0,
    },
    {
      ...enrichedPayload.detections[0],
      xyxy: [142, 160, 182, 200],
      frame_index: 2,
    },
  ];

  const rollPayload = {
    ...enrichedPayload,
    roll_id: "ROLL-ABCD1234",
    analysis_id: "f".repeat(32),
    annotated_url: `/api/results/${f1Id}/annotated.png`,
    frames_processed: 3,
    total_frames: 3,
    clean_frames_count: 1,
    clean_yield_percent: 33.33,
    raw_total_points: 12,
    capped_penalty_points: 8,
    total_roll_penalty_points: 8,
    total_points: 8,
    inspected_length_inches: 45.0,
    points_per_100_sq_yds: 10.67,
    detections: rollDetections,
    frames: [
      {
        frame_index: 0,
        analysis_id: f1Id,
        filename: "frame_1.png",
        frame_grade: "A",
        frame_points: 4,
        raw_frame_points: 8,
        points_per_100_sq_yds: 16.0,
        detections: [rollDetections[0], rollDetections[1]],
        preprocessed_image: SAMPLE_DATA_URL,
        heatmap_image: SAMPLE_DATA_URL,
        original_image: SAMPLE_DATA_URL,
        annotated_url: `/api/results/${f1Id}/annotated.png`,
        image_width: 640,
        image_height: 381,
        inspected_length_inches: 15.0,
        baseline_configured: false,
        baseline_similarity_score: null,
        weave_deviation_flag: false,
        latency_ms: 21.4,
      },
      {
        frame_index: 1,
        analysis_id: f2Id,
        filename: "frame_2.png",
        frame_grade: "A",
        frame_points: 0,
        raw_frame_points: 0,
        points_per_100_sq_yds: 0.0,
        detections: [],
        preprocessed_image: SAMPLE_DATA_URL,
        heatmap_image: SAMPLE_DATA_URL,
        original_image: SAMPLE_DATA_URL,
        annotated_url: `/api/results/${f2Id}/annotated.png`,
        image_width: 640,
        image_height: 381,
        inspected_length_inches: 15.0,
        baseline_configured: false,
        baseline_similarity_score: null,
        weave_deviation_flag: false,
        latency_ms: 18.2,
      },
      {
        frame_index: 2,
        analysis_id: f3Id,
        filename: "frame_3.png",
        frame_grade: "A",
        frame_points: 4,
        raw_frame_points: 4,
        points_per_100_sq_yds: 16.0,
        detections: [rollDetections[2]],
        preprocessed_image: SAMPLE_DATA_URL,
        heatmap_image: SAMPLE_DATA_URL,
        original_image: SAMPLE_DATA_URL,
        annotated_url: `/api/results/${f3Id}/annotated.png`,
        image_width: 640,
        image_height: 381,
        inspected_length_inches: 15.0,
        baseline_configured: false,
        baseline_similarity_score: null,
        weave_deviation_flag: false,
        latency_ms: 19.7,
      },
    ],
  };

  const parsedRoll = parseRollAnalysis(rollPayload);
  assert.equal(parsedRoll.roll_id, "ROLL-ABCD1234");
  assert.equal(parsedRoll.frames.length, 3);
  assert.equal(parsedRoll.total_roll_penalty_points, 8);

  const dims = [
    { width: 640, height: 381 },
    { width: 640, height: 381 },
    { width: 640, height: 381 },
  ];
  const rollCalc = recalculateAstmInspection(
    parsedRoll.detections,
    new Set(),
    {
      gradingPreset: "export_strict",
      pixelsPerInch: 25.4,
      fabricWidthInches: 60.0,
      framesProcessed: 3,
      frameDimensions: dims,
      mediaType: "image",
    },
  );
  assert.equal(rollCalc.totalRollPenaltyPoints, 8);
  assert.equal(rollCalc.cleanFramesCount, 1);
  assert.equal(rollCalc.totalFrames, 3);
  assert.ok(rollCalc.cleanYieldPercent > 95);
  assert.equal(rollCalc.trackAlignmentWarning, true);
  // Under export_strict (A <= 12, B 13-28), 16.0 pts/100 sq yds on Frame 0 & 2 is Grade B, while roll 10.67 is Grade A
  assert.deepEqual(
    rollCalc.frameSummaries.map((f) => f.frame_grade),
    ["B", "A", "B"],
  );
  assert.equal(rollCalc.grade, "A");

  // Dismissing Frame 2's hole (index 2) turns Frame 2 into Grade A, lifts area-based Clean Yield, and clears cross-frame alignment
  const afterFrame3Dismiss = recalculateAstmInspection(
    parsedRoll.detections,
    new Set([2]),
    {
      gradingPreset: "export_strict",
      pixelsPerInch: 25.4,
      fabricWidthInches: 60.0,
      framesProcessed: 3,
      frameDimensions: dims,
      mediaType: "image",
    },
  );
  assert.equal(afterFrame3Dismiss.totalRollPenaltyPoints, 4);
  assert.equal(afterFrame3Dismiss.cleanFramesCount, 2);
  assert.ok(afterFrame3Dismiss.cleanYieldPercent > rollCalc.cleanYieldPercent);
  assert.equal(afterFrame3Dismiss.trackAlignmentWarning, false);
  assert.deepEqual(
    afterFrame3Dismiss.frameSummaries.map((f) => f.frame_grade),
    ["B", "A", "A"],
  );
});

test("returns dynamic preset grade bands and formats ASTM roll yield and per-frame latency", () => {
  assert.deepEqual(
    getGradeBandsForPreset("standard").map((b) => b.label),
    ["A (0-20)", "B (21-40)", "C (40+)"],
  );
  assert.deepEqual(
    getGradeBandsForPreset("export_strict").map((b) => b.label),
    ["A (0-12)", "B (13-28)", "C (28+)"],
  );
  assert.equal(
    formatDensityAndYield(44, 88),
    "44 pts / 100 sq. yds · 88% Yield",
  );
  assert.equal(
    formatCleanYieldFrames(98.4, 2, 3),
    "98.4% Clean Yield (Provisional · Assumed Cal. · 2/3 clean frames)",
  );
  assert.equal(
    formatCleanYieldFrames(98.4, 2, 3, true),
    "98.4% Clean Yield (Area-Based · 2/3 clean frames)",
  );
  assert.equal(
    formatEdgeLatency(42, 1).badgeText,
    "Edge Latency: 42 ms · ~24 FPS",
  );
  assert.equal(
    formatFrameLatencyBadge(21.4, 2, 3),
    "Edge Latency: 21 ms · Frame 2 of 3",
  );
});

test("enforces RBAC role helpers, headers, and multi-frame spatial map filtering", () => {
  assert.equal(normalizeRole(null), "operator");
  assert.equal(normalizeRole("manager"), "manager");
  assert.equal(canPerformManagerAction("operator"), false);
  assert.equal(canPerformManagerAction("manager"), true);
  assert.equal(MANAGER_REQUIRED_TOOLTIP, "Manager role required");
  assert.deepEqual(buildRoleHeaders("manager"), { "X-User-Role": "manager" });

  const pts = computeSpatialMapPoints(enrichedPayload.detections, new Set([0]), {
    width: 640,
    height: 381,
  });
  assert.equal(pts.length, 1);
  assert.equal(pts[0].needsReview, true);
  assert.equal(pts[0].frameIndex, 0);
});

test("normalizes theme persistence helper", () => {
  assert.equal(normalizeTheme("dark"), "dark");
  assert.equal(normalizeTheme("light"), "light");
  assert.equal(normalizeTheme(null), "light");
});

test("enforces Module 7 three-role JWT routing, auth parsing, loom IDs, and machine report contracts", () => {
  assert.equal(normalizeRole("maintenance"), "maintenance");
  assert.equal(formatRoleLabel("maintenance"), "Maintenance");
  assert.equal(defaultRouteForRole("operator"), "/");
  assert.equal(defaultRouteForRole("manager"), "/");
  assert.equal(defaultRouteForRole("maintenance"), "/maintenance");

  assert.equal(canAccessRoute("operator", "/"), true);
  assert.equal(canAccessRoute("operator", "/history"), true);
  assert.equal(canAccessRoute("operator", "/analytics"), true);
  assert.equal(canAccessRoute("operator", "/maintenance"), false);

  assert.equal(canAccessRoute("manager", "/history"), true);
  assert.equal(canAccessRoute("manager", "/analytics"), true);

  assert.equal(canAccessRoute("maintenance", "/"), false);
  assert.equal(canAccessRoute("maintenance", "/history"), false);
  assert.equal(canAccessRoute("maintenance", "/analytics"), false);
  assert.equal(canAccessRoute("maintenance", "/maintenance"), true);

  assert.equal(canAccessRoute("manager", "/"), true);
  assert.equal(canAccessRoute("manager", "/maintenance"), true);

  assert.equal(normalizeLoomId("LOOM-03"), "LOOM-03");
  assert.equal(normalizeLoomId("UNKNOWN"), "LOOM-01");

  assert.deepEqual(
    buildRoleHeaders("maintenance", { "Content-Type": "application/json" }, "jwt.token.value"),
    {
      "Content-Type": "application/json",
      "X-User-Role": "maintenance",
      Authorization: "Bearer jwt.token.value",
    },
  );

  const authSession = parseAuthResponse({
    access_token: "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.payload.sig",
    token_type: "bearer",
    user: {
      id: 3,
      full_name: "Bilal Ahmed",
      email: "maintenance@fabrix.com",
      role: "maintenance",
      created_at: "2026-12-07T10:00:00+00:00",
    },
  });
  assert.equal(authSession.user.role, "maintenance");
  assert.equal(authSession.user.full_name, "Bilal Ahmed");
  assert.throws(() => parseAuthResponse({ access_token: "short" }));

  const machineSummary = parseMachineHealthSummary({
    active_looms_monitored: 3,
    open_maintenance_alerts: 3,
    most_frequent_fault: "Track Alignment Drift",
    most_frequent_fault_count: 2,
    resolved_issues_count: 1,
    looms: [
      {
        machine_id: "LOOM-01",
        status: "Healthy",
        open_reports_count: 0,
        total_rolls_inspected: 2,
        average_clean_yield_percent: 93.75,
        recurring_track_warning: false,
        latest_x_track_percent: null,
      },
      {
        machine_id: "LOOM-03",
        status: "Critical",
        open_reports_count: 2,
        total_rolls_inspected: 2,
        average_clean_yield_percent: 72.9,
        recurring_track_warning: true,
        latest_x_track_percent: 34.0,
      },
    ],
  });
  assert.equal(machineSummary.active_looms_monitored, 3);
  assert.equal(machineSummary.looms[1].status, "Critical");
  assert.equal(machineSummary.looms[1].recurring_track_warning, true);

  const machineReports = parseMachineReportsList([
    {
      id: 2,
      report_code: "MNT-002",
      machine_id: "LOOM-02",
      roll_code: "ROLL-2026-003",
      issue_type: "Oil Contamination",
      severity: "Warning",
      defect_count: 2,
      x_track_percent: null,
      status: "Open",
      resolved_by: null,
      resolution_note: null,
      resolved_at: null,
      created_at: "2026-12-05T09:15:00+00:00",
    },
  ]);
  assert.equal(machineReports.length, 1);
  assert.equal(machineReports[0].report_code, "MNT-002");
  assert.equal(machineReports[0].status, "Open");

  assert.equal(normalizeShift("Shift B"), "Shift B");
  assert.equal(normalizeShift("Shift C"), "Shift C");
  assert.equal(normalizeShift("unknown"), "Shift A");

  assert.deepEqual(evaluatePasswordStrength(""), { level: 0, label: "Empty" });
  assert.deepEqual(evaluatePasswordStrength("short1"), { level: 1, label: "Weak" });
  assert.deepEqual(evaluatePasswordStrength("onlyletters"), {
    level: 1,
    label: "Weak",
  });
  assert.deepEqual(evaluatePasswordStrength("Fabrix12"), {
    level: 2,
    label: "Fair",
  });
  assert.deepEqual(evaluatePasswordStrength("Password123!"), {
    level: 3,
    label: "Strong",
  });

  const shiftSession = parseAuthResponse({
    access_token: "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.shift.sig",
    token_type: "bearer",
    user: {
      id: 1,
      employee_id: "op-101",
      full_name: "Ayesha Tariq",
      email: "operator@fabrix.com",
      role: "operator",
      shift: "Shift C",
      created_at: "2026-12-08T00:10:00+00:00",
    },
  });
  assert.equal(shiftSession.user.employee_id, "OP-101");
  assert.equal(shiftSession.user.shift, "Shift C");

});
