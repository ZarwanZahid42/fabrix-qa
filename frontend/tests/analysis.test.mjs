// Browser-independent contract tests, using Node's built-in test runner.
import assert from "node:assert/strict";
import test from "node:test";
import { parseAnalysis } from "../lib/analysis.ts";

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
