// Browser-independent contract tests, using Node's built-in test runner.
import assert from "node:assert/strict";
import test from "node:test";
import { analyzeFile, parseAnalysis } from "../lib/analysis.ts";

const payload = {
  analysis_id: "a".repeat(32), media_type: "image",
  annotated_url: `/api/results/${"a".repeat(32)}/annotated.png`,
  total_points: 2, grade: "A", defect_count: 1,
  defect_breakdown_by_class: {stain: {count: 1, points: 2}},
  detections: [{class_name: "stain", confidence: 0.9, xyxy: [1, 2, 10, 20], penalty_points: 2, frame_index: null, time_seconds: null}],
  provisional: true, policy: "demo-v1", model_sha256: "b".repeat(64),
  frames_processed: 1, counting_basis: "image observations", warnings: ["Provisional"],
};
test("accepts the actual Pydantic response shape", () => assert.equal(parseAnalysis(payload).grade, "A"));
test("rejects invalid data and external result URLs", () => {
  for (const bad of [null, {}, {...payload, grade: "PASS"}, {...payload, provisional: false},
    {...payload, annotated_url: "https://untrusted.example/image.png"},
    {...payload, detections: [{...payload.detections[0], confidence: NaN}]}]) {
    assert.throws(() => parseAnalysis(bad));
  }
});
test("guards analyzeFile against plain-text and empty non-JSON error responses", async () => {
  const originalFetch = globalThis.fetch;
  const sample = new File([new Uint8Array([1, 2, 3])], "sample.png", {type: "image/png"});
  try {
    globalThis.fetch = async () => new Response("Internal Server Error", {status: 500, headers: {"content-type": "text/plain"}});
    await assert.rejects(
      () => analyzeFile(sample, new AbortController().signal),
      {message: "Analysis failed (500)."},
    );

    globalThis.fetch = async () => new Response("", {status: 502});
    await assert.rejects(
      () => analyzeFile(sample, new AbortController().signal),
      {message: "Analysis failed (502)."},
    );

    globalThis.fetch = async () => new Response(
      JSON.stringify({detail: "Internal analysis error (request_id=0123456789abcdef0123456789abcdef)"}),
      {status: 500, headers: {"content-type": "application/json"}},
    );
    await assert.rejects(
      () => analyzeFile(sample, new AbortController().signal),
      {message: "Internal analysis error (request_id=0123456789abcdef0123456789abcdef)"},
    );

    globalThis.fetch = async () => new Response(JSON.stringify(payload), {status: 200, headers: {"content-type": "application/json"}});
    const parsed = await analyzeFile(sample, new AbortController().signal);
    assert.equal(parsed.grade, "A");
  } finally {
    globalThis.fetch = originalFetch;
  }
});
