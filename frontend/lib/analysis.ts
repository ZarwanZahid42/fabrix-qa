// Typed runtime-checked contract and live operator-review helpers for the FastAPI local-demo endpoint.

export const API_BASE = (
  process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000"
).replace(/\/+$/, "");

export type Grade = "A" | "B" | "C" | "D";
export type ViewMode = "boxes" | "heatmap" | "original";

export interface Detection {
  class_name: string;
  confidence: number;
  xyxy: [number, number, number, number];
  penalty_points: number;
  frame_index: number | null;
  time_seconds: number | null;
}

export interface Analysis {
  analysis_id: string;
  media_type: "image" | "video";
  annotated_url: string;
  total_points: number;
  grade: Grade;
  defect_count: number;
  defect_breakdown_by_class: Record<string, { count: number; points: number }>;
  detections: Detection[];
  provisional: true;
  policy: "demo-v1";
  model_sha256: string;
  frames_processed: number;
  counting_basis: string;
  warnings: string[];
}

export interface MediaDimensions {
  width: number;
  height: number;
}

export interface IndexedDetection {
  index: number;
  detection: Detection;
}

export interface BreakdownItem {
  className: string;
  label: string;
  count: number;
  points: number;
}

export interface RecalculatedSummary {
  activeDetections: IndexedDetection[];
  dismissedDetections: IndexedDetection[];
  totalPoints: number;
  grade: Grade;
  verdict: "Pass — Meets Standard" | "Review Needed";
  isEscalated: boolean;
  breakdownItems: BreakdownItem[];
  breakdownText: string;
}

export interface SpatialDefectPoint {
  index: number;
  className: string;
  label: string;
  confidence: number;
  penaltyPoints: number;
  nx: number;
  ny: number;
  boxLeft: number;
  boxTop: number;
  boxWidth: number;
  boxHeight: number;
  severity: "high" | "medium" | "low";
}

export const GRADE_BANDS: ReadonlyArray<{
  grade: Grade;
  range: string;
  label: string;
}> = [
  { grade: "A", range: "0-4", label: "A (0-4)" },
  { grade: "B", range: "5-9", label: "B (5-9)" },
  { grade: "C", range: "10-19", label: "C (10-19)" },
  { grade: "D", range: "20+", label: "D (20+)" },
];

const CLASS_LABELS: Record<string, { singular: string; plural: string }> = {
  hole: { singular: "Hole", plural: "Holes" },
  weave_error: { singular: "Weave Error", plural: "Weave Errors" },
  stain: { singular: "Stain", plural: "Stains" },
  foreign_object: { singular: "Foreign Object", plural: "Foreign Objects" },
  crease: { singular: "Crease", plural: "Creases" },
  edge_damage: { singular: "Edge Damage", plural: "Edge Damage" },
  pattern_break: { singular: "Pattern Break", plural: "Pattern Breaks" },
  aitex_unmapped: { singular: "AITEX Unmapped", plural: "AITEX Unmapped" },
  tilda_unmapped: { singular: "TILDA Unmapped", plural: "TILDA Unmapped" },
};

const record = (v: unknown): v is Record<string, unknown> =>
  typeof v === "object" && v !== null && !Array.isArray(v);
const number = (v: unknown): v is number =>
  typeof v === "number" && Number.isFinite(v);

const clamp = (value: number, min: number, max: number): number =>
  Math.min(max, Math.max(min, value));

export function formatDefectLabel(className: string, count = 1): string {
  const known = CLASS_LABELS[className];
  if (known) {
    return count === 1 ? known.singular : known.plural;
  }
  const base = className
    .split("_")
    .filter(Boolean)
    .map((part) => part.charAt(0).toUpperCase() + part.slice(1))
    .join(" ");
  return count === 1 ? base : `${base}s`;
}

export function gradeFromPoints(totalPoints: number): Grade {
  if (totalPoints <= 4) return "A";
  if (totalPoints <= 9) return "B";
  if (totalPoints <= 19) return "C";
  return "D";
}

export function verdictForGrade(
  grade: Grade,
): "Pass — Meets Standard" | "Review Needed" {
  return grade === "A" ? "Pass — Meets Standard" : "Review Needed";
}

export function recalculateInspection(
  detections: readonly Detection[],
  dismissedIndices: ReadonlySet<number>,
): RecalculatedSummary {
  const activeDetections: IndexedDetection[] = [];
  const dismissedDetections: IndexedDetection[] = [];
  const grouped = new Map<string, { count: number; points: number }>();

  detections.forEach((detection, index) => {
    if (dismissedIndices.has(index)) {
      dismissedDetections.push({ index, detection });
      return;
    }
    activeDetections.push({ index, detection });
    const current = grouped.get(detection.class_name) ?? { count: 0, points: 0 };
    current.count += 1;
    current.points += detection.penalty_points;
    grouped.set(detection.class_name, current);
  });

  const totalPoints = activeDetections.reduce(
    (sum, item) => sum + item.detection.penalty_points,
    0,
  );
  const grade = gradeFromPoints(totalPoints);
  const verdict = verdictForGrade(grade);

  const breakdownItems: BreakdownItem[] = Array.from(grouped.entries())
    .sort((a, b) => b[1].points - a[1].points)
    .map(([className, stats]) => ({
      className,
      label: formatDefectLabel(className, stats.count),
      count: stats.count,
      points: stats.points,
    }));

  const breakdownText =
    breakdownItems.length === 0
      ? "0 active defects (0 pts)"
      : breakdownItems
          .map((item) => `${item.count} ${item.label} (${item.points} pts)`)
          .join(" + ");

  return {
    activeDetections,
    dismissedDetections,
    totalPoints,
    grade,
    verdict,
    isEscalated: grade === "C" || grade === "D",
    breakdownItems,
    breakdownText,
  };
}

export function computeSpatialMapPoints(
  detections: readonly Detection[],
  dismissedIndices: ReadonlySet<number>,
  dimensions: MediaDimensions | null,
): SpatialDefectPoint[] {
  const fallbackWidth = Math.max(
    640,
    ...detections.map((d) => d.xyxy[2]),
  );
  const fallbackHeight = Math.max(
    640,
    ...detections.map((d) => d.xyxy[3]),
  );
  const width =
    dimensions && dimensions.width > 0 ? dimensions.width : fallbackWidth;
  const height =
    dimensions && dimensions.height > 0 ? dimensions.height : fallbackHeight;

  const points: SpatialDefectPoint[] = [];
  detections.forEach((detection, index) => {
    if (dismissedIndices.has(index)) return;
    const [x1, y1, x2, y2] = detection.xyxy;
    const cx = (x1 + x2) / 2;
    const cy = (y1 + y2) / 2;
    const severity: SpatialDefectPoint["severity"] =
      detection.penalty_points >= 4
        ? "high"
        : detection.penalty_points >= 2
          ? "medium"
          : "low";
    points.push({
      index,
      className: detection.class_name,
      label: formatDefectLabel(detection.class_name, 1),
      confidence: detection.confidence,
      penaltyPoints: detection.penalty_points,
      nx: clamp(cx / width, 0.04, 0.96),
      ny: clamp(cy / height, 0.04, 0.96),
      boxLeft: clamp(x1 / width, 0, 0.98),
      boxTop: clamp(y1 / height, 0, 0.98),
      boxWidth: clamp((x2 - x1) / width, 0.02, 1),
      boxHeight: clamp((y2 - y1) / height, 0.02, 1),
      severity,
    });
  });

  return points;
}

export function formatEdgeLatency(
  elapsedMs: number,
  framesProcessed: number,
): { perFrameMs: number; fpsLabel: string; badgeText: string } {
  const safeFrames = Math.max(1, framesProcessed);
  const perFrameMs = Math.max(1, Math.round(Math.max(1, elapsedMs) / safeFrames));
  const fps = 1000 / perFrameMs;
  const fpsLabel =
    fps >= 10
      ? String(Math.round(fps))
      : fps >= 1
        ? fps.toFixed(1).replace(/\.0$/, "")
        : fps.toFixed(2);
  return {
    perFrameMs,
    fpsLabel,
    badgeText: `Edge Latency: ${perFrameMs} ms · ~${fpsLabel} FPS`,
  };
}

export interface ExportSummaryInput {
  sampleName: string;
  dimensions: MediaDimensions | null;
  analysis: Analysis;
  recalculated: RecalculatedSummary;
  latencyMs: number;
  approved: boolean;
  approvedAt: string | null;
  exportedAt?: string;
}

export function buildExportSummary(input: ExportSummaryInput) {
  const latency = formatEdgeLatency(
    input.latencyMs,
    input.analysis.frames_processed,
  );
  return {
    exported_at: input.exportedAt ?? new Date().toISOString(),
    workspace: "FabriX-QA Fabric Intelligence Workspace",
    mode: "Local Demo Mode · Illustrative 4-point grading",
    sample: {
      filename: input.sampleName,
      media_type: input.analysis.media_type,
      dimensions: input.dimensions,
      frames_processed: input.analysis.frames_processed,
    },
    inspection_result: {
      grade: `Grade ${input.recalculated.grade}`,
      grade_code: input.recalculated.grade,
      verdict: input.recalculated.verdict,
      total_penalty_points: input.recalculated.totalPoints,
      points_breakdown: input.recalculated.breakdownText,
      operator_verified: input.approved,
      operator_verified_at: input.approvedAt,
    },
    active_defects: input.recalculated.activeDetections.map(
      ({ index, detection }) => ({
        observation_index: index,
        defect_type: formatDefectLabel(detection.class_name, 1),
        class_name: detection.class_name,
        confidence: detection.confidence,
        penalty_points: detection.penalty_points,
        xyxy: detection.xyxy,
        frame_index: detection.frame_index,
        time_seconds: detection.time_seconds,
      }),
    ),
    dismissed_false_positives: input.recalculated.dismissedDetections.map(
      ({ index, detection }) => ({
        observation_index: index,
        defect_type: formatDefectLabel(detection.class_name, 1),
        class_name: detection.class_name,
        confidence: detection.confidence,
        penalty_points: detection.penalty_points,
        xyxy: detection.xyxy,
        frame_index: detection.frame_index,
        time_seconds: detection.time_seconds,
      }),
    ),
    original_ai_baseline: {
      grade: input.analysis.grade,
      total_points: input.analysis.total_points,
      defect_count: input.analysis.defect_count,
    },
    provenance: {
      analysis_id: input.analysis.analysis_id,
      policy: input.analysis.policy,
      provisional: input.analysis.provisional,
      model: "YOLOv8n · Baseline v3",
      model_sha256: input.analysis.model_sha256,
      counting_basis: input.analysis.counting_basis,
      measured_request_ms: Math.round(input.latencyMs),
      per_frame_ms: latency.perFrameMs,
      approx_fps: latency.fpsLabel,
      warnings: input.analysis.warnings,
    },
  };
}

export function parseAnalysis(value: unknown): Analysis {
  if (
    !record(value) ||
    typeof value.analysis_id !== "string" ||
    !/^[0-9a-f]{32}$/.test(value.analysis_id) ||
    typeof value.media_type !== "string" ||
    !["image", "video"].includes(value.media_type) ||
    typeof value.annotated_url !== "string" ||
    !new RegExp(
      `^/api/results/${value.analysis_id}/annotated\\.(png|webm)$`,
    ).test(value.annotated_url) ||
    typeof value.grade !== "string" ||
    !["A", "B", "C", "D"].includes(value.grade) ||
    !number(value.total_points) ||
    !number(value.defect_count) ||
    !number(value.frames_processed) ||
    typeof value.model_sha256 !== "string" ||
    typeof value.counting_basis !== "string" ||
    value.provisional !== true ||
    value.policy !== "demo-v1" ||
    !Array.isArray(value.warnings) ||
    !value.warnings.every((w) => typeof w === "string") ||
    !record(value.defect_breakdown_by_class) ||
    !Object.values(value.defect_breakdown_by_class).every(
      (b) => record(b) && number(b.count) && number(b.points),
    ) ||
    !Array.isArray(value.detections) ||
    !value.detections.every(
      (d: unknown) =>
        record(d) &&
        typeof d.class_name === "string" &&
        number(d.confidence) &&
        d.confidence >= 0 &&
        d.confidence <= 1 &&
        number(d.penalty_points) &&
        Array.isArray(d.xyxy) &&
        d.xyxy.length === 4 &&
        d.xyxy.every(number) &&
        (d.frame_index === null || number(d.frame_index)) &&
        (d.time_seconds === null || number(d.time_seconds)),
    )
  ) {
    throw new Error(
      "The backend returned an unexpected response. Check that both services use the same version.",
    );
  }
  return value as unknown as Analysis;
}

export async function checkBackendHealth(
  signal?: AbortSignal,
): Promise<boolean> {
  try {
    const response = await fetch(`${API_BASE}/health`, {
      method: "GET",
      cache: "no-store",
      signal,
    });
    if (!response.ok) return false;
    const payload: unknown = await response.json();
    return record(payload) && payload.status === "ok";
  } catch {
    return false;
  }
}

export async function analyzeFile(
  file: File,
  signal: AbortSignal,
): Promise<Analysis> {
  const form = new FormData();
  form.append("file", file);
  const response = await fetch(`${API_BASE}/api/analyze`, {
    method: "POST",
    body: form,
    signal,
  });
  const text = await response.text();
  let payload: unknown = null;
  if (text) {
    try {
      payload = JSON.parse(text);
    } catch {
      payload = null;
    }
  }
  if (!response.ok) {
    const detail =
      record(payload) &&
      typeof payload.detail === "string" &&
      payload.detail.trim().length > 0
        ? payload.detail
        : `Analysis failed (${response.status}).`;
    throw new Error(detail);
  }
  if (payload === null) {
    throw new Error(
      "The backend returned an unexpected response. Check that both services use the same version.",
    );
  }
  return parseAnalysis(payload);
}
