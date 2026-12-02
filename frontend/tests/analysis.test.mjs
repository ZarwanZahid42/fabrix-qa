// Browser-independent contract and operator recalculation tests using Node's built-in test runner.
import assert from "node:assert/strict";
import test from "node:test";
import {
  analyzeFile,
  buildExportSummary,
  computeSpatialMapPoints,
  formatEdgeLatency,
  gradeFromPoints,
  parseAnalysis,
  recalculateInspection,
} from "../lib/analysis.ts";

const payload = {
  analysis_id: "a".repeat(32),
  media_type: "image",
  annotated_url: `/api/results/${"a".repeat(32)}/annotated.png`,
  total_points: 2,
  grade: "A",
  defect_count: 1,
  defect_breakdown_by_class: { stain: { count: 1, points: 2 } },
  detections: [
    {
      class_name: "stain",
      confidence: 0.9,
      xyxy: [1, 2, 10, 20],
      penalty_points: 2,
      frame_index: null,
      time_seconds: null,
    },
  ],
  provisional: true,
  policy: "demo-v1",
  model_sha256: "b".repeat(64),
  frames_processed: 1,
  counting_basis: "image observations",
  warnings: ["Provisional"],
};

test("accepts the actual Pydantic response shape", () =>
  assert.equal(parseAnalysis(payload).grade, "A"));

test("rejects invalid data and external result URLs", () => {
  for (const bad of [
    null,
    {},
    { ...payload, grade: "PASS" },
    { ...payload, provisional: false },
    { ...payload, annotated_url: "https://untrusted.example/image.png" },
    {
      ...payload,
      detections: [{ ...payload.detections[0], confidence: NaN }],
    },
  ]) {
    assert.throws(() => parseAnalysis(bad));
  }
});
test("guards analyzeFile against plain-text and empty non-JSON error responses", async () => {
  const originalFetch = globalThis.fetch;
  const sample = new File([new Uint8Array([1, 2, 3])], "sample.png", {
    type: "image/png",
  });
  try {
    globalThis.fetch = async () =>
      new Response("Internal Server Error", {
        status: 500,
        headers: { "content-type": "text/plain" },
      });
    await assert.rejects(
      () => analyzeFile(sample, new AbortController().signal),
      { message: "Analysis failed (500)." },
    );

    globalThis.fetch = async () => new Response("", { status: 502 });
    await assert.rejects(
      () => analyzeFile(sample, new AbortController().signal),
      { message: "Analysis failed (502)." },
    );

    globalThis.fetch = async () =>
      new Response(
        JSON.stringify({
          detail:
            "Internal analysis error (request_id=0123456789abcdef0123456789abcdef)",
        }),
        { status: 500, headers: { "content-type": "application/json" } },
      );
    await assert.rejects(
      () => analyzeFile(sample, new AbortController().signal),
      {
        message:
          "Internal analysis error (request_id=0123456789abcdef0123456789abcdef)",
      },
    );

    globalThis.fetch = async () =>
      new Response(JSON.stringify(payload), {
        status: 200,
        headers: { "content-type": "application/json" },
      });
    const parsed = await analyzeFile(sample, new AbortController().signal);
    assert.equal(parsed.grade, "A");
  } finally {
    globalThis.fetch = originalFetch;
  }
});

test("recalculates points, grades, escalation and itemized breakdown when dismissing false positives", () => {
  const detections = [
    {
      class_name: "hole",
      confidence: 0.94,
      xyxy: [100, 100, 180, 180],
      penalty_points: 4,
      frame_index: null,
      time_seconds: null,
    },
    {
      class_name: "edge_damage",
      confidence: 0.62,
      xyxy: [10, 200, 60, 280],
      penalty_points: 4,
      frame_index: null,
      time_seconds: null,
    },
    {
      class_name: "stain",
      confidence: 0.88,
      xyxy: [300, 320, 360, 380],
      penalty_points: 2,
      frame_index: null,
      time_seconds: null,
    },
  ];

  // Initial: 4 + 4 + 2 = 10 pts -> Grade C (escalated)
  const initial = recalculateInspection(detections, new Set());
  assert.equal(initial.totalPoints, 10);
  assert.equal(initial.grade, "C");
  assert.equal(initial.isEscalated, true);
  assert.equal(initial.verdict, "Review Needed");
  assert.equal(
    initial.breakdownText,
    "1 Hole (4 pts) + 1 Edge Damage (4 pts) + 1 Stain (2 pts)",
  );

  // Dismiss false-positive edge_damage (index 1): 4 + 2 = 6 pts -> Grade B (not escalated)
  const afterOneDismissal = recalculateInspection(detections, new Set([1]));
  assert.equal(afterOneDismissal.totalPoints, 6);
  assert.equal(afterOneDismissal.grade, "B");
  assert.equal(afterOneDismissal.isEscalated, false);
  assert.equal(
    afterOneDismissal.breakdownText,
    "1 Hole (4 pts) + 1 Stain (2 pts)",
  );
  assert.equal(afterOneDismissal.dismissedDetections.length, 1);

  // Dismiss hole too (indices 0, 1): 2 pts -> Grade A (Pass — Meets Standard)
  const afterTwoDismissals = recalculateInspection(detections, new Set([0, 1]));
  assert.equal(afterTwoDismissals.totalPoints, 2);
  assert.equal(afterTwoDismissals.grade, "A");
  assert.equal(afterTwoDismissals.verdict, "Pass — Meets Standard");
});

test("matches demo-v1 grade boundaries exactly", () => {
  assert.equal(gradeFromPoints(0), "A");
  assert.equal(gradeFromPoints(4), "A");
  assert.equal(gradeFromPoints(5), "B");
  assert.equal(gradeFromPoints(9), "B");
  assert.equal(gradeFromPoints(10), "C");
  assert.equal(gradeFromPoints(19), "C");
  assert.equal(gradeFromPoints(20), "D");
});

test("computes normalized spatial map coordinates and filters dismissed detections", () => {
  const detections = [
    {
      class_name: "hole",
      confidence: 0.91,
      xyxy: [120, 220, 200, 300],
      penalty_points: 4,
      frame_index: null,
      time_seconds: null,
    },
    {
      class_name: "crease",
      confidence: 0.75,
      xyxy: [400, 100, 560, 140],
      penalty_points: 1,
      frame_index: null,
      time_seconds: null,
    },
  ];
  const points = computeSpatialMapPoints(detections, new Set([1]), {
    width: 640,
    height: 640,
  });
  assert.equal(points.length, 1);
  assert.equal(points[0].className, "hole");
  assert.equal(points[0].nx, 160 / 640);
  assert.equal(points[0].ny, 260 / 640);
  assert.equal(points[0].severity, "high");
});

test("formats edge latency and builds auditable export summary preserving original AI baseline", () => {
  const latency = formatEdgeLatency(42, 1);
  assert.equal(latency.badgeText, "Edge Latency: 42 ms · ~24 FPS");

  const parsed = parseAnalysis(payload);
  const recalculated = recalculateInspection(parsed.detections, new Set([0]));
  const summary = buildExportSummary({
    sampleName: "swatch_01.png",
    dimensions: { width: 640, height: 640 },
    analysis: parsed,
    recalculated,
    latencyMs: 42,
    approved: true,
    approvedAt: "2026-12-01T16:00:00.000Z",
    exportedAt: "2026-12-01T16:01:00.000Z",
  });
  assert.equal(summary.inspection_result.grade, "Grade A");
  assert.equal(summary.inspection_result.total_penalty_points, 0);
  assert.equal(summary.inspection_result.operator_verified, true);
  assert.equal(summary.active_defects.length, 0);
  assert.equal(summary.dismissed_false_positives.length, 1);
  assert.equal(summary.original_ai_baseline.total_points, 2);
});
