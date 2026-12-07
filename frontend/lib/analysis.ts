// Typed runtime-checked API client, ASTM D5430-13 single & roll-batch recalculation helpers, and RBAC utilities.

export const API_BASE = (
  process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000"
).replace(/\/+$/, "");

export type Grade = "A" | "B" | "C" | "D";
export type GradingPreset = "standard" | "export_strict";
export type UserRole = "operator" | "manager";
export type ViewMode = "boxes" | "heatmap" | "preprocessed" | "original";

export const MANAGER_REQUIRED_TOOLTIP = "Manager role required";
export const ROLE_STORAGE_KEY = "fabrix_qa_role";

export interface Detection {
  class_name: string;
  confidence: number;
  xyxy: [number, number, number, number];
  penalty_points: number;
  frame_index: number | null;
  time_seconds: number | null;
  width_inches?: number;
  height_inches?: number;
  max_dimension_inches?: number;
  normalized_x_center?: number;
  normalized_y_center?: number;
  needs_review?: boolean;
  review_reason?: string | null;
}

export interface FrameGradeSummary {
  frame_index: number;
  frame_points: number;
  raw_frame_points: number;
  points_per_100_sq_yds: number;
  frame_grade: "A" | "B" | "C";
  defect_count: number;
}

export interface RollFrameResult {
  frame_index: number;
  analysis_id: string;
  filename: string;
  frame_grade: Grade;
  frame_points: number;
  raw_frame_points: number;
  points_per_100_sq_yds: number;
  detections: Detection[];
  preprocessed_image: string | null;
  heatmap_image: string | null;
  original_image: string | null;
  annotated_url: string;
  image_width: number | null;
  image_height: number | null;
  inspected_length_inches: number;
  baseline_configured: boolean;
  baseline_similarity_score: number | null;
  weave_deviation_flag: boolean;
  latency_ms: number;
}

export interface Analysis {
  roll_id?: string | null;
  analysis_id: string;
  media_type: "image" | "video";
  annotated_url: string;
  preprocessed_image: string | null;
  total_points: number;
  raw_total_points: number;
  capped_penalty_points: number;
  total_roll_penalty_points: number;
  points_per_100_sq_yds: number;
  grade: Grade;
  grading_standard: string;
  grading_preset: GradingPreset;
  pixels_per_inch: number;
  fabric_width_inches: number;
  inspected_length_inches: number;
  defect_count: number;
  needs_review_count: number;
  clean_yield_percent: number;
  clean_frames_count: number;
  total_frames: number;
  track_alignment_warning: boolean;
  track_alignment_message: string | null;
  aligned_track_x: number | null;
  aligned_defect_count: number;
  defect_breakdown_by_class: Record<string, { count: number; points: number }>;
  detections: Detection[];
  frames?: RollFrameResult[];
  frame_summaries?: FrameGradeSummary[];
  provisional: true;
  policy: "demo-v1";
  model_sha256: string;
  frames_processed: number;
  counting_basis: string;
  warnings: string[];
  image_width: number | null;
  image_height: number | null;
  baseline_configured: boolean;
  baseline_similarity_score: number | null;
  weave_deviation_flag: boolean;
  latency_ms: number;
  user_role: UserRole;
}

export interface RollAnalysis extends Analysis {
  roll_id: string;
  frames: RollFrameResult[];
  frame_summaries: FrameGradeSummary[];
}

export interface MediaDimensions {
  width: number;
  height: number;
}

export interface EnrichedDetection extends Detection {
  width_inches: number;
  height_inches: number;
  max_dimension_inches: number;
  normalized_x_center: number;
  normalized_y_center: number;
  needs_review: boolean;
  review_reason: string | null;
}

export interface IndexedDetection {
  index: number;
  detection: EnrichedDetection;
}

export interface BreakdownItem {
  className: string;
  label: string;
  count: number;
  points: number;
}

export interface RecalculatedAstmSummary {
  activeDetections: IndexedDetection[];
  dismissedDetections: IndexedDetection[];
  rawTotalPoints: number;
  cappedPenaltyPoints: number;
  totalRollPenaltyPoints: number;
  totalPoints: number;
  pointsPer100SqYds: number;
  grade: Grade;
  gradingPreset: GradingPreset;
  pixelsPerInch: number;
  fabricWidthInches: number;
  inspectedLengthInches: number;
  verdict: "Pass — Meets Standard" | "Review Needed";
  cleanYieldPercent: number;
  cleanFramesCount: number;
  totalFrames: number;
  frameSummaries: FrameGradeSummary[];
  perFrameBreakdownText: string;
  needsReviewCount: number;
  trackAlignmentWarning: boolean;
  trackAlignmentMessage: string | null;
  alignedTrackX: number | null;
  alignedDefectCount: number;
  isGradeEscalated: boolean;
  shouldShowEscalationToast: boolean;
  breakdownItems: BreakdownItem[];
  breakdownText: string;
}

export interface SpatialDefectPoint {
  index: number;
  frameIndex: number;
  className: string;
  label: string;
  confidence: number;
  penaltyPoints: number;
  needsReview: boolean;
  nx: number;
  ny: number;
  boxLeft: number;
  boxTop: number;
  boxWidth: number;
  boxHeight: number;
  severity: "high" | "medium" | "low";
}

export interface GoldenBaselineStatus {
  configured: boolean;
  baseline_id?: string | null;
  filename?: string | null;
  registered_at?: string | null;
  registered_by_role?: string | null;
  image_sha256?: string | null;
  width?: number | null;
  height?: number | null;
  laplacian_variance?: number | null;
  edge_density?: number | null;
  mean_intensity?: number | null;
  std_intensity?: number | null;
}

export interface RollQualityCertificate {
  certificate_id: string;
  roll_id: string;
  analysis_id: string | null;
  issued_at: string;
  standard: string;
  grading_preset: GradingPreset;
  calibration: Record<string, number>;
  points_per_100_sq_yds: number;
  total_roll_penalty_points?: number;
  capped_penalty_points: number;
  raw_penalty_points: number;
  final_grade: Grade;
  clean_yield_percent: number;
  clean_frames_count?: number;
  total_frames?: number;
  frame_summaries?: FrameGradeSummary[];
  defect_counts: Record<string, number>;
  active_defects: unknown[];
  dismissed_false_positives: unknown[];
  alignment_warning: {
    track_alignment_warning: boolean;
    message: string | null;
    aligned_track_x: number | null;
    aligned_defect_count: number;
  };
  baseline_comparison: {
    baseline_configured: boolean;
    baseline_similarity_score: number | null;
    weave_deviation_flag: boolean;
  };
  sign_off: {
    submitted_by_role: UserRole;
    operator_name: string | null;
    manager_name: string | null;
    operator_verified: boolean;
    manager_approved: boolean;
    signed_off_at: string;
    notes: string | null;
  };
}

export interface GradeBandItem {
  grade: "A" | "B" | "C";
  label: string;
}

export const PRESET_GRADE_BANDS: Record<
  GradingPreset,
  ReadonlyArray<GradeBandItem>
> = {
  standard: [
    { grade: "A", label: "A (0-20)" },
    { grade: "B", label: "B (21-40)" },
    { grade: "C", label: "C (40+)" },
  ],
  export_strict: [
    { grade: "A", label: "A (0-12)" },
    { grade: "B", label: "B (13-28)" },
    { grade: "C", label: "C (28+)" },
  ],
};

const DEFAULT_PIXELS_PER_INCH = 25.4;
const DEFAULT_FABRIC_WIDTH_INCHES = 60.0;
const DEFAULT_FRAME_PX = 640;
const MAX_POINTS_PER_FRAME = 4;
const LOW_CONFIDENCE_CEILING = 0.45;
const LOW_CONFIDENCE_MESSAGE =
  "Low confidence detection — verify before penalizing";
const TRACK_ALIGNMENT_TOLERANCE = 0.05;
const TRACK_ALIGNMENT_MESSAGE =
  "Repeated defect alignment detected along X-track — inspect loom/needle alignment";
const SIZE_EPS = 1e-9;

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

export function canPerformManagerAction(role: UserRole): boolean {
  return role === "manager";
}

export function normalizeRole(raw: unknown): UserRole {
  return raw === "manager" ? "manager" : "operator";
}

export function buildRoleHeaders(
  role: UserRole,
  extra?: Record<string, string>,
): Record<string, string> {
  return {
    ...extra,
    "X-User-Role": role,
  };
}

export function getGradeBandsForPreset(
  preset: GradingPreset,
): ReadonlyArray<GradeBandItem> {
  return PRESET_GRADE_BANDS[preset];
}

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

export function assignAstmDefectPoints(
  className: string,
  maxDimensionInches: number,
): number {
  if (className === "hole") {
    return maxDimensionInches <= 1.0 + SIZE_EPS ? 2 : 4;
  }
  if (maxDimensionInches <= 3.0 + SIZE_EPS) return 1;
  if (maxDimensionInches <= 6.0 + SIZE_EPS) return 2;
  if (maxDimensionInches <= 9.0 + SIZE_EPS) return 3;
  return 4;
}

export function mapAstmGrade(
  pointsPer100SqYds: number,
  preset: GradingPreset = "standard",
): "A" | "B" | "C" {
  const [aMax, bMax] = preset === "export_strict" ? [12.0, 28.0] : [20.0, 40.0];
  if (pointsPer100SqYds <= aMax + SIZE_EPS) return "A";
  if (pointsPer100SqYds <= bMax + SIZE_EPS) return "B";
  return "C";
}

export function verdictForGrade(
  grade: Grade,
): "Pass — Meets Standard" | "Review Needed" {
  return grade === "A" ? "Pass — Meets Standard" : "Review Needed";
}

export interface AstmRecalculateOptions {
  gradingPreset?: GradingPreset;
  pixelsPerInch?: number;
  fabricWidthInches?: number;
  inspectedLengthInches?: number | null;
  imageWidth?: number | null;
  imageHeight?: number | null;
  framesProcessed?: number;
  frameDimensions?: ReadonlyArray<MediaDimensions | null>;
  mediaType?: "image" | "video";
}

function resolveFramePixels(
  frameIndex: number,
  frameDimensions: ReadonlyArray<MediaDimensions | null> | undefined,
  fallbackWidth: number,
  fallbackHeight: number,
): MediaDimensions {
  const candidate =
    frameDimensions &&
    frameIndex >= 0 &&
    frameIndex < frameDimensions.length
      ? frameDimensions[frameIndex]
      : null;
  return {
    width:
      candidate && candidate.width >= 32 ? candidate.width : fallbackWidth,
    height:
      candidate && candidate.height >= 32 ? candidate.height : fallbackHeight,
  };
}

export function enrichSingleDetection(
  detection: Detection,
  pixelsPerInch: number,
  refWidthPx: number,
  refHeightPx: number,
): EnrichedDetection {
  const [x1, y1, x2, y2] = detection.xyxy;
  const widthIn =
    number(detection.width_inches) && pixelsPerInch === DEFAULT_PIXELS_PER_INCH
      ? detection.width_inches
      : Number(((x2 - x1) / pixelsPerInch).toFixed(4));
  const heightIn =
    number(detection.height_inches) && pixelsPerInch === DEFAULT_PIXELS_PER_INCH
      ? detection.height_inches
      : Number(((y2 - y1) / pixelsPerInch).toFixed(4));
  const maxDimIn = Math.max(widthIn, heightIn);
  const points = assignAstmDefectPoints(detection.class_name, maxDimIn);
  const needsReview =
    typeof detection.needs_review === "boolean"
      ? detection.needs_review
      : detection.confidence < LOW_CONFIDENCE_CEILING;
  const reviewReason = needsReview
    ? (detection.review_reason ?? LOW_CONFIDENCE_MESSAGE)
    : null;
  const cx = (x1 + x2) / 2;
  const cy = (y1 + y2) / 2;
  const normX = clamp(cx / Math.max(1, refWidthPx), 0, 1);
  const normY = clamp(cy / Math.max(1, refHeightPx), 0, 1);

  return {
    ...detection,
    penalty_points: points,
    width_inches: widthIn,
    height_inches: heightIn,
    max_dimension_inches: Number(maxDimIn.toFixed(4)),
    normalized_x_center: Number(normX.toFixed(4)),
    normalized_y_center: Number(normY.toFixed(4)),
    needs_review: needsReview,
    review_reason: reviewReason,
  };
}

export function detectTrackAlignment(
  activeDetections: readonly IndexedDetection[],
): {
  warning: boolean;
  message: string | null;
  alignedTrackX: number | null;
  alignedCount: number;
} {
  if (activeDetections.length < 2) {
    return {
      warning: false,
      message: null,
      alignedTrackX: null,
      alignedCount: 0,
    };
  }
  const xs = activeDetections.map((item) => item.detection.normalized_x_center);
  let bestCluster: number[] = [];
  const limit = TRACK_ALIGNMENT_TOLERANCE + SIZE_EPS;
  for (const anchor of xs) {
    const cluster = xs.filter((x) => Math.abs(x - anchor) <= limit);
    if (cluster.length >= 2 && cluster.length > bestCluster.length) {
      bestCluster = cluster;
    }
  }
  if (bestCluster.length === 0) {
    return {
      warning: false,
      message: null,
      alignedTrackX: null,
      alignedCount: 0,
    };
  }
  const meanX = Number(
    (bestCluster.reduce((acc, v) => acc + v, 0) / bestCluster.length).toFixed(4),
  );
  return {
    warning: true,
    message: TRACK_ALIGNMENT_MESSAGE,
    alignedTrackX: meanX,
    alignedCount: bestCluster.length,
  };
}

export function recalculateAstmInspection(
  detections: readonly Detection[],
  dismissedIndices: ReadonlySet<number>,
  options: AstmRecalculateOptions = {},
): RecalculatedAstmSummary {
  const gradingPreset = options.gradingPreset ?? "standard";
  const pixelsPerInch = options.pixelsPerInch ?? DEFAULT_PIXELS_PER_INCH;
  const fabricWidthInches =
    options.fabricWidthInches ?? DEFAULT_FABRIC_WIDTH_INCHES;
  const mediaType = options.mediaType ?? "image";

  const maxX2 = detections.reduce((m, d) => Math.max(m, d.xyxy[2]), 0);
  const maxY2 = detections.reduce((m, d) => Math.max(m, d.xyxy[3]), 0);
  const refWidthPx =
    options.imageWidth && options.imageWidth >= 32
      ? options.imageWidth
      : Math.max(DEFAULT_FRAME_PX, maxX2);
  const refHeightPx =
    options.imageHeight && options.imageHeight >= 32
      ? options.imageHeight
      : Math.max(DEFAULT_FRAME_PX, maxY2);

  const activeDetections: IndexedDetection[] = [];
  const dismissedDetections: IndexedDetection[] = [];
  const grouped = new Map<string, { count: number; points: number }>();
  const rawFramePoints = new Map<number, number>();
  const frameDefectCounts = new Map<number, number>();

  detections.forEach((raw, index) => {
    const frameKey = raw.frame_index ?? 0;
    const framePx = resolveFramePixels(
      frameKey,
      options.frameDimensions,
      refWidthPx,
      refHeightPx,
    );
    const enriched = enrichSingleDetection(
      raw,
      pixelsPerInch,
      framePx.width,
      framePx.height,
    );
    if (dismissedIndices.has(index)) {
      dismissedDetections.push({ index, detection: enriched });
      return;
    }
    activeDetections.push({ index, detection: enriched });

    const stats = grouped.get(enriched.class_name) ?? { count: 0, points: 0 };
    stats.count += 1;
    stats.points += enriched.penalty_points;
    grouped.set(enriched.class_name, stats);

    rawFramePoints.set(
      frameKey,
      (rawFramePoints.get(frameKey) ?? 0) + enriched.penalty_points,
    );
    frameDefectCounts.set(frameKey, (frameDefectCounts.get(frameKey) ?? 0) + 1);
  });

  const rawTotalPoints = activeDetections.reduce(
    (sum, item) => sum + item.detection.penalty_points,
    0,
  );

  const maxFrameIdx = detections.reduce(
    (m, d) => (d.frame_index !== null ? Math.max(m, d.frame_index + 1) : m),
    1,
  );
  const safeFrames = Math.max(
    1,
    options.framesProcessed ?? 1,
    options.frameDimensions?.length ?? 0,
    maxFrameIdx,
  );

  let perFrameLengthsIn: number[] = [];
  for (let frameIdx = 0; frameIdx < safeFrames; frameIdx += 1) {
    const framePx = resolveFramePixels(
      frameIdx,
      options.frameDimensions,
      refWidthPx,
      refHeightPx,
    );
    perFrameLengthsIn.push(framePx.height / pixelsPerInch);
  }

  const inspectedLengthInches =
    options.inspectedLengthInches && options.inspectedLengthInches > 0
      ? options.inspectedLengthInches
      : Number(
          perFrameLengthsIn.reduce((sum, len) => sum + len, 0).toFixed(4),
        );

  if (
    options.inspectedLengthInches &&
    options.inspectedLengthInches > 0 &&
    (!options.frameDimensions || options.frameDimensions.length === 0)
  ) {
    const evenLength = inspectedLengthInches / safeFrames;
    perFrameLengthsIn = Array.from({ length: safeFrames }, () => evenLength);
  }

  const frameSummaries: FrameGradeSummary[] = [];
  let cappedPenaltyPoints = 0;
  for (let frameIdx = 0; frameIdx < safeFrames; frameIdx += 1) {
    const rawPts = rawFramePoints.get(frameIdx) ?? 0;
    const cappedPts = Math.min(MAX_POINTS_PER_FRAME, rawPts);
    cappedPenaltyPoints += cappedPts;
    const frameLenIn = Math.max(1e-6, perFrameLengthsIn[frameIdx]);
    const frameNorm = Number(
      ((cappedPts * 3600.0) / (frameLenIn * fabricWidthInches)).toFixed(2),
    );
    const frameGrade = mapAstmGrade(frameNorm, gradingPreset);
    frameSummaries.push({
      frame_index: frameIdx,
      frame_points: cappedPts,
      raw_frame_points: rawPts,
      points_per_100_sq_yds: frameNorm,
      frame_grade: frameGrade,
      defect_count: frameDefectCounts.get(frameIdx) ?? 0,
    });
  }

  const pointsPer100SqYds = Number(
    (
      (cappedPenaltyPoints * 3600.0) /
      (inspectedLengthInches * fabricWidthInches)
    ).toFixed(2),
  );
  const grade = mapAstmGrade(pointsPer100SqYds, gradingPreset);
  const verdict = verdictForGrade(grade);

  const cleanFramesCount = frameSummaries.filter(
    (item) => item.defect_count === 0,
  ).length;
  const cleanYieldPercent =
    mediaType === "video" || safeFrames > 1
      ? Number(((cleanFramesCount / safeFrames) * 100.0).toFixed(2))
      : activeDetections.length === 0
        ? 100.0
        : 0.0;

  const needsReviewCount = activeDetections.filter(
    (item) => item.detection.needs_review,
  ).length;
  const alignment = detectTrackAlignment(activeDetections);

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

  const perFrameBreakdownText = frameSummaries
    .map((fs) =>
      fs.raw_frame_points > fs.frame_points
        ? `Frame ${fs.frame_index + 1}: ${fs.frame_points} pts (raw ${fs.raw_frame_points})`
        : `Frame ${fs.frame_index + 1}: ${fs.frame_points} pts`,
    )
    .join(" · ");

  const isGradeEscalated = grade === "C" || (grade as Grade) === "D";

  return {
    activeDetections,
    dismissedDetections,
    rawTotalPoints,
    cappedPenaltyPoints,
    totalRollPenaltyPoints: cappedPenaltyPoints,
    totalPoints: cappedPenaltyPoints,
    pointsPer100SqYds,
    grade,
    gradingPreset,
    pixelsPerInch,
    fabricWidthInches,
    inspectedLengthInches,
    verdict,
    cleanYieldPercent,
    cleanFramesCount,
    totalFrames: safeFrames,
    frameSummaries,
    perFrameBreakdownText,
    needsReviewCount,
    trackAlignmentWarning: alignment.warning,
    trackAlignmentMessage: alignment.message,
    alignedTrackX: alignment.alignedTrackX,
    alignedDefectCount: alignment.alignedCount,
    isGradeEscalated,
    shouldShowEscalationToast: isGradeEscalated || alignment.warning,
    breakdownItems,
    breakdownText,
  };
}

export function computeSpatialMapPoints(
  detections: readonly Detection[],
  dismissedIndices: ReadonlySet<number>,
  dimensions: MediaDimensions | null,
  pixelsPerInch = DEFAULT_PIXELS_PER_INCH,
  frameDimensions?: ReadonlyArray<MediaDimensions | null>,
): SpatialDefectPoint[] {
  const fallbackWidth = Math.max(
    DEFAULT_FRAME_PX,
    ...detections.map((d) => d.xyxy[2]),
  );
  const fallbackHeight = Math.max(
    DEFAULT_FRAME_PX,
    ...detections.map((d) => d.xyxy[3]),
  );
  const baseWidth =
    dimensions && dimensions.width >= 32 ? dimensions.width : fallbackWidth;
  const baseHeight =
    dimensions && dimensions.height >= 32 ? dimensions.height : fallbackHeight;

  const points: SpatialDefectPoint[] = [];
  detections.forEach((raw, index) => {
    if (dismissedIndices.has(index)) return;
    const frameIndex = raw.frame_index ?? 0;
    const framePx = resolveFramePixels(
      frameIndex,
      frameDimensions,
      baseWidth,
      baseHeight,
    );
    const enriched = enrichSingleDetection(
      raw,
      pixelsPerInch,
      framePx.width,
      framePx.height,
    );
    const [x1, y1, x2, y2] = enriched.xyxy;
    const severity: SpatialDefectPoint["severity"] =
      enriched.penalty_points >= 4
        ? "high"
        : enriched.penalty_points >= 2
          ? "medium"
          : "low";
    points.push({
      index,
      frameIndex,
      className: enriched.class_name,
      label: formatDefectLabel(enriched.class_name, 1),
      confidence: enriched.confidence,
      penaltyPoints: enriched.penalty_points,
      needsReview: enriched.needs_review,
      nx: clamp(enriched.normalized_x_center, 0.04, 0.96),
      ny: clamp(enriched.normalized_y_center, 0.04, 0.96),
      boxLeft: clamp(x1 / framePx.width, 0, 0.98),
      boxTop: clamp(y1 / framePx.height, 0, 0.98),
      boxWidth: clamp((x2 - x1) / framePx.width, 0.02, 1),
      boxHeight: clamp((y2 - y1) / framePx.height, 0.02, 1),
      severity,
    });
  });

  return points;
}

export function formatDensityAndYield(
  pointsPer100SqYds: number,
  cleanYieldPercent: number,
): string {
  const ptsText = Number.isInteger(pointsPer100SqYds)
    ? String(pointsPer100SqYds)
    : pointsPer100SqYds.toFixed(1);
  const yieldText = Number.isInteger(cleanYieldPercent)
    ? String(cleanYieldPercent)
    : cleanYieldPercent.toFixed(1);
  return `${ptsText} pts / 100 sq. yds · ${yieldText}% Yield`;
}

export function formatCleanYieldFrames(
  cleanYieldPercent: number,
  cleanFramesCount: number,
  totalFrames: number,
): string {
  const yieldText = Number.isInteger(cleanYieldPercent)
    ? String(cleanYieldPercent)
    : cleanYieldPercent.toFixed(1);
  return `${yieldText}% Clean Yield (${cleanFramesCount}/${totalFrames} Frames)`;
}

export function formatEdgeLatency(
  elapsedMs: number,
  framesProcessed: number,
): { perFrameMs: number; fpsLabel: string; badgeText: string } {
  const safeFrames = Math.max(1, framesProcessed);
  const perFrameMs = Math.max(
    1,
    Math.round(Math.max(1, elapsedMs) / safeFrames),
  );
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

export function formatFrameLatencyBadge(
  frameLatencyMs: number,
  activeFrameNumber: number,
  totalFrames: number,
): string {
  const safeMs = Math.max(1, Math.round(Math.max(1, frameLatencyMs)));
  const safeTotal = Math.max(1, totalFrames);
  const safeActive = clamp(activeFrameNumber, 1, safeTotal);
  return `Edge Latency: ${safeMs} ms · Frame ${safeActive} of ${safeTotal}`;
}

function isValidDetectionRecord(d: unknown): d is Detection {
  return (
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
    (d.time_seconds === null || number(d.time_seconds))
  );
}

function isTrustedMediaOrDataUrl(
  url: unknown,
  allowNull = true,
): url is string | null {
  if (url === null || url === undefined) return allowNull;
  if (typeof url !== "string") return false;
  return (
    /^data:image\/(png|jpeg|jpg|webp);base64,[A-Za-z0-9+/=]+$/.test(url) ||
    /^\/api\/results\/[0-9a-f]{32}\/annotated\.(png|webm)$/.test(url)
  );
}

export function parseAnalysis(value: unknown): Analysis {
  if (
    !record(value) ||
    typeof value.analysis_id !== "string" ||
    !/^[0-9a-f]{32}$/.test(value.analysis_id) ||
    typeof value.media_type !== "string" ||
    !["image", "video"].includes(value.media_type) ||
    typeof value.annotated_url !== "string" ||
    !/^\/api\/results\/[0-9a-f]{32}\/annotated\.(png|webm)$/.test(
      value.annotated_url,
    ) ||
    !isTrustedMediaOrDataUrl(value.preprocessed_image, true) ||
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
    !value.detections.every(isValidDetectionRecord)
  ) {
    throw new Error(
      "The backend returned an unexpected response. Check that both services use the same version.",
    );
  }

  const detections = value.detections as Detection[];
  const gradingPreset: GradingPreset =
    value.grading_preset === "export_strict" ? "export_strict" : "standard";
  const pixelsPerInch = number(value.pixels_per_inch)
    ? value.pixels_per_inch
    : DEFAULT_PIXELS_PER_INCH;
  const fabricWidthInches = number(value.fabric_width_inches)
    ? value.fabric_width_inches
    : DEFAULT_FABRIC_WIDTH_INCHES;
  const imageWidth = number(value.image_width) ? value.image_width : null;
  const imageHeight = number(value.image_height) ? value.image_height : null;

  const fallbackCalc = recalculateAstmInspection(detections, new Set(), {
    gradingPreset,
    pixelsPerInch,
    fabricWidthInches,
    inspectedLengthInches: number(value.inspected_length_inches)
      ? value.inspected_length_inches
      : null,
    imageWidth,
    imageHeight,
    framesProcessed: value.frames_processed,
    mediaType: value.media_type as "image" | "video",
  });

  const cappedPoints = number(value.capped_penalty_points)
    ? value.capped_penalty_points
    : value.total_points;

  return {
    roll_id: typeof value.roll_id === "string" ? value.roll_id : null,
    analysis_id: value.analysis_id,
    media_type: value.media_type as "image" | "video",
    annotated_url: value.annotated_url,
    preprocessed_image:
      typeof value.preprocessed_image === "string"
        ? value.preprocessed_image
        : null,
    total_points: value.total_points,
    raw_total_points: number(value.raw_total_points)
      ? value.raw_total_points
      : fallbackCalc.rawTotalPoints,
    capped_penalty_points: cappedPoints,
    total_roll_penalty_points: number(value.total_roll_penalty_points)
      ? value.total_roll_penalty_points
      : cappedPoints,
    points_per_100_sq_yds: number(value.points_per_100_sq_yds)
      ? value.points_per_100_sq_yds
      : fallbackCalc.pointsPer100SqYds,
    grade: value.grade as Grade,
    grading_standard:
      typeof value.grading_standard === "string"
        ? value.grading_standard
        : "ASTM D5430-13",
    grading_preset: gradingPreset,
    pixels_per_inch: pixelsPerInch,
    fabric_width_inches: fabricWidthInches,
    inspected_length_inches: number(value.inspected_length_inches)
      ? value.inspected_length_inches
      : fallbackCalc.inspectedLengthInches,
    defect_count: value.defect_count,
    needs_review_count: number(value.needs_review_count)
      ? value.needs_review_count
      : fallbackCalc.needsReviewCount,
    clean_yield_percent: number(value.clean_yield_percent)
      ? value.clean_yield_percent
      : fallbackCalc.cleanYieldPercent,
    clean_frames_count: number(value.clean_frames_count)
      ? value.clean_frames_count
      : fallbackCalc.cleanFramesCount,
    total_frames: number(value.total_frames)
      ? value.total_frames
      : fallbackCalc.totalFrames,
    track_alignment_warning:
      typeof value.track_alignment_warning === "boolean"
        ? value.track_alignment_warning
        : fallbackCalc.trackAlignmentWarning,
    track_alignment_message:
      typeof value.track_alignment_message === "string"
        ? value.track_alignment_message
        : fallbackCalc.trackAlignmentMessage,
    aligned_track_x: number(value.aligned_track_x)
      ? value.aligned_track_x
      : fallbackCalc.alignedTrackX,
    aligned_defect_count: number(value.aligned_defect_count)
      ? value.aligned_defect_count
      : fallbackCalc.alignedDefectCount,
    defect_breakdown_by_class: value.defect_breakdown_by_class as Record<
      string,
      { count: number; points: number }
    >,
    detections,
    frame_summaries: fallbackCalc.frameSummaries,
    provisional: true,
    policy: "demo-v1",
    model_sha256: value.model_sha256,
    frames_processed: value.frames_processed,
    counting_basis: value.counting_basis,
    warnings: value.warnings as string[],
    image_width: imageWidth,
    image_height: imageHeight,
    baseline_configured: Boolean(value.baseline_configured),
    baseline_similarity_score: number(value.baseline_similarity_score)
      ? value.baseline_similarity_score
      : null,
    weave_deviation_flag: Boolean(value.weave_deviation_flag),
    latency_ms: number(value.latency_ms) ? value.latency_ms : 0,
    user_role: normalizeRole(value.user_role),
  };
}

export function parseRollAnalysis(value: unknown): RollAnalysis {
  const base = parseAnalysis(value);
  if (
    !record(value) ||
    typeof value.roll_id !== "string" ||
    value.roll_id.length === 0 ||
    !Array.isArray(value.frames) ||
    value.frames.length === 0
  ) {
    throw new Error(
      "The backend returned an unexpected multi-frame roll response.",
    );
  }

  const rawFrames = value.frames;
  const frames: RollFrameResult[] = rawFrames.map((rawFrame, idx) => {
    if (
      !record(rawFrame) ||
      !number(rawFrame.frame_index) ||
      typeof rawFrame.analysis_id !== "string" ||
      !/^[0-9a-f]{32}$/.test(rawFrame.analysis_id) ||
      typeof rawFrame.filename !== "string" ||
      typeof rawFrame.frame_grade !== "string" ||
      !["A", "B", "C", "D"].includes(rawFrame.frame_grade) ||
      !number(rawFrame.frame_points) ||
      typeof rawFrame.annotated_url !== "string" ||
      !new RegExp(
        `^/api/results/${rawFrame.analysis_id}/annotated\\.png$`,
      ).test(rawFrame.annotated_url) ||
      !isTrustedMediaOrDataUrl(rawFrame.preprocessed_image, true) ||
      !isTrustedMediaOrDataUrl(rawFrame.heatmap_image, true) ||
      !isTrustedMediaOrDataUrl(rawFrame.original_image, true) ||
      !Array.isArray(rawFrame.detections) ||
      !rawFrame.detections.every(isValidDetectionRecord)
    ) {
      throw new Error(
        `Invalid roll frame payload at index ${idx}. Check backend compatibility.`,
      );
    }

    return {
      frame_index: rawFrame.frame_index,
      analysis_id: rawFrame.analysis_id,
      filename: rawFrame.filename,
      frame_grade: rawFrame.frame_grade as Grade,
      frame_points: rawFrame.frame_points,
      raw_frame_points: number(rawFrame.raw_frame_points)
        ? rawFrame.raw_frame_points
        : rawFrame.frame_points,
      points_per_100_sq_yds: number(rawFrame.points_per_100_sq_yds)
        ? rawFrame.points_per_100_sq_yds
        : 0,
      detections: rawFrame.detections as Detection[],
      preprocessed_image:
        typeof rawFrame.preprocessed_image === "string"
          ? rawFrame.preprocessed_image
          : null,
      heatmap_image:
        typeof rawFrame.heatmap_image === "string"
          ? rawFrame.heatmap_image
          : null,
      original_image:
        typeof rawFrame.original_image === "string"
          ? rawFrame.original_image
          : null,
      annotated_url: rawFrame.annotated_url,
      image_width: number(rawFrame.image_width) ? rawFrame.image_width : null,
      image_height: number(rawFrame.image_height)
        ? rawFrame.image_height
        : null,
      inspected_length_inches: number(rawFrame.inspected_length_inches)
        ? rawFrame.inspected_length_inches
        : base.inspected_length_inches / Math.max(1, rawFrames.length),
      baseline_configured: Boolean(rawFrame.baseline_configured),
      baseline_similarity_score: number(rawFrame.baseline_similarity_score)
        ? rawFrame.baseline_similarity_score
        : null,
      weave_deviation_flag: Boolean(rawFrame.weave_deviation_flag),
      latency_ms: number(rawFrame.latency_ms) ? rawFrame.latency_ms : 0,
    };
  });

  const frameDims = frames.map((f) =>
    f.image_width && f.image_height
      ? { width: f.image_width, height: f.image_height }
      : null,
  );
  const rollCalc = recalculateAstmInspection(base.detections, new Set(), {
    gradingPreset: base.grading_preset,
    pixelsPerInch: base.pixels_per_inch,
    fabricWidthInches: base.fabric_width_inches,
    inspectedLengthInches: base.inspected_length_inches,
    imageWidth: base.image_width,
    imageHeight: base.image_height,
    framesProcessed: frames.length,
    frameDimensions: frameDims,
    mediaType: "image",
  });

  return {
    ...base,
    roll_id: value.roll_id,
    frames,
    frame_summaries: rollCalc.frameSummaries,
    total_frames: frames.length,
    frames_processed: frames.length,
  };
}

export async function checkBackendHealth(
  role: UserRole = "operator",
  signal?: AbortSignal,
): Promise<boolean> {
  try {
    const response = await fetch(`${API_BASE}/health`, {
      method: "GET",
      headers: buildRoleHeaders(role),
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

export async function fetchGoldenBaseline(
  role: UserRole,
  signal?: AbortSignal,
): Promise<GoldenBaselineStatus> {
  const response = await fetch(`${API_BASE}/baseline/golden`, {
    method: "GET",
    headers: buildRoleHeaders(role),
    cache: "no-store",
    signal,
  });
  const payload: unknown = await response.json();
  if (!response.ok || !record(payload)) {
    return { configured: false };
  }
  return {
    configured: Boolean(payload.configured),
    baseline_id:
      typeof payload.baseline_id === "string" ? payload.baseline_id : null,
    filename: typeof payload.filename === "string" ? payload.filename : null,
    registered_at:
      typeof payload.registered_at === "string" ? payload.registered_at : null,
    registered_by_role:
      typeof payload.registered_by_role === "string"
        ? payload.registered_by_role
        : null,
    laplacian_variance: number(payload.laplacian_variance)
      ? payload.laplacian_variance
      : null,
    edge_density: number(payload.edge_density) ? payload.edge_density : null,
  };
}

export async function uploadGoldenBaseline(
  file: File,
  role: UserRole,
  signal?: AbortSignal,
): Promise<GoldenBaselineStatus> {
  const form = new FormData();
  form.append("file", file);
  const response = await fetch(`${API_BASE}/baseline/golden`, {
    method: "POST",
    headers: buildRoleHeaders(role),
    body: form,
    signal,
  });
  const payload: unknown = await response.json();
  if (!response.ok || !record(payload)) {
    throw new Error(
      record(payload) && typeof payload.detail === "string"
        ? payload.detail
        : `Golden baseline upload failed (${response.status}).`,
    );
  }
  return {
    configured: Boolean(payload.configured),
    baseline_id:
      typeof payload.baseline_id === "string" ? payload.baseline_id : null,
    filename: typeof payload.filename === "string" ? payload.filename : null,
    registered_at:
      typeof payload.registered_at === "string" ? payload.registered_at : null,
    registered_by_role:
      typeof payload.registered_by_role === "string"
        ? payload.registered_by_role
        : null,
    laplacian_variance: number(payload.laplacian_variance)
      ? payload.laplacian_variance
      : null,
    edge_density: number(payload.edge_density) ? payload.edge_density : null,
  };
}

export interface AnalyzeRequestOptions {
  signal: AbortSignal;
  role?: UserRole;
  gradingPreset?: GradingPreset;
}

export async function analyzeFile(
  file: File,
  optionsOrSignal: AnalyzeRequestOptions | AbortSignal,
): Promise<Analysis> {
  const opts: AnalyzeRequestOptions =
    optionsOrSignal instanceof AbortSignal
      ? { signal: optionsOrSignal }
      : optionsOrSignal;
  const role = opts.role ?? "operator";
  const preset = opts.gradingPreset ?? "standard";

  const form = new FormData();
  form.append("file", file);
  form.append("grading_preset", preset);

  const query = new URLSearchParams({ grading_preset: preset });
  const response = await fetch(`${API_BASE}/api/analyze?${query.toString()}`, {
    method: "POST",
    headers: buildRoleHeaders(role),
    body: form,
    signal: opts.signal,
  });
  const payload: unknown = await response.json();
  if (!response.ok) {
    throw new Error(
      record(payload) && typeof payload.detail === "string"
        ? payload.detail
        : `Analysis failed (${response.status}).`,
    );
  }
  return parseAnalysis(payload);
}

export async function analyzeRollFiles(
  files: readonly File[],
  optionsOrSignal: AnalyzeRequestOptions | AbortSignal,
): Promise<RollAnalysis> {
  const opts: AnalyzeRequestOptions =
    optionsOrSignal instanceof AbortSignal
      ? { signal: optionsOrSignal }
      : optionsOrSignal;
  const role = opts.role ?? "operator";
  const preset = opts.gradingPreset ?? "standard";

  const form = new FormData();
  files.forEach((file) => {
    form.append("files", file);
  });
  form.append("grading_preset", preset);

  const query = new URLSearchParams({ grading_preset: preset });
  const response = await fetch(`${API_BASE}/analyze-roll?${query.toString()}`, {
    method: "POST",
    headers: buildRoleHeaders(role),
    body: form,
    signal: opts.signal,
  });
  const payload: unknown = await response.json();
  if (!response.ok) {
    throw new Error(
      record(payload) && typeof payload.detail === "string"
        ? payload.detail
        : `Roll batch analysis failed (${response.status}).`,
    );
  }
  return parseRollAnalysis(payload);
}

export interface RecalculateApiInput {
  detections: Detection[];
  dismissedIndices: number[];
  gradingPreset: GradingPreset;
  pixelsPerInch: number;
  fabricWidthInches: number;
  inspectedLengthInches: number;
  imageWidth: number | null;
  imageHeight: number | null;
  framesProcessed: number;
  frameDimensions?: ReadonlyArray<MediaDimensions | null>;
  mediaType: "image" | "video";
}

export async function requestRecalculateGrade(
  input: RecalculateApiInput,
  role: UserRole,
  signal?: AbortSignal,
): Promise<Record<string, unknown>> {
  const frameDimsPayload =
    input.frameDimensions && input.frameDimensions.length > 0
      ? input.frameDimensions.map((d) =>
          d ? [d.width, d.height] : [null, null],
        )
      : null;

  const response = await fetch(`${API_BASE}/recalculate-grade`, {
    method: "POST",
    headers: buildRoleHeaders(role, { "Content-Type": "application/json" }),
    body: JSON.stringify({
      detections: input.detections.map((d) => ({
        class_name: d.class_name,
        confidence: d.confidence,
        xyxy: d.xyxy,
        frame_index: d.frame_index,
        time_seconds: d.time_seconds,
      })),
      dismissed_indices: input.dismissedIndices,
      grading_preset: input.gradingPreset,
      pixels_per_inch: input.pixelsPerInch,
      fabric_width_inches: input.fabricWidthInches,
      inspected_length_inches: input.inspectedLengthInches,
      image_width: input.imageWidth,
      image_height: input.imageHeight,
      frames_processed: input.framesProcessed,
      frame_dimensions: frameDimsPayload,
      media_type: input.mediaType,
    }),
    signal,
  });
  const payload: unknown = await response.json();
  if (!response.ok || !record(payload)) {
    throw new Error(
      record(payload) && typeof payload.detail === "string"
        ? payload.detail
        : `Grade recalculation failed (${response.status}).`,
    );
  }
  return payload;
}

export async function acknowledgeEscalationApi(
  input: {
    analysisId: string;
    rollId?: string | null;
    pointsPer100SqYds: number;
    actionTaken?: string;
  },
  role: UserRole,
  signal?: AbortSignal,
): Promise<void> {
  const response = await fetch(`${API_BASE}/alerts/acknowledge`, {
    method: "POST",
    headers: buildRoleHeaders(role, { "Content-Type": "application/json" }),
    body: JSON.stringify({
      analysis_id: input.analysisId,
      roll_id: input.rollId ?? undefined,
      grade: "C",
      points_per_100_sq_yds: input.pointsPer100SqYds,
      action_taken: input.actionTaken,
    }),
    signal,
  });
  if (!response.ok) {
    const payload: unknown = await response.json().catch(() => null);
    throw new Error(
      record(payload) && typeof payload.detail === "string"
        ? payload.detail
        : `Escalation acknowledgement failed (${response.status}).`,
    );
  }
}

export interface CertificateApiInput {
  analysisId: string;
  rollId?: string;
  detections: Detection[];
  dismissedIndices: number[];
  gradingPreset: GradingPreset;
  pixelsPerInch: number;
  fabricWidthInches: number;
  inspectedLengthInches: number;
  imageWidth: number | null;
  imageHeight: number | null;
  framesProcessed: number;
  frameDimensions?: ReadonlyArray<MediaDimensions | null>;
  mediaType: "image" | "video";
  baselineSimilarityScore: number | null;
  weaveDeviationFlag: boolean;
  operatorVerified: boolean;
  managerSignoff: boolean;
  notes?: string;
}

export async function requestRollCertificate(
  input: CertificateApiInput,
  role: UserRole,
  signal?: AbortSignal,
): Promise<RollQualityCertificate> {
  const frameDimsPayload =
    input.frameDimensions && input.frameDimensions.length > 0
      ? input.frameDimensions.map((d) =>
          d ? [d.width, d.height] : [null, null],
        )
      : null;

  const response = await fetch(`${API_BASE}/report/certificate`, {
    method: "POST",
    headers: buildRoleHeaders(role, { "Content-Type": "application/json" }),
    body: JSON.stringify({
      roll_id:
        input.rollId ?? `ROLL-${input.analysisId.slice(0, 8).toUpperCase()}`,
      analysis_id: input.analysisId,
      detections: input.detections.map((d) => ({
        class_name: d.class_name,
        confidence: d.confidence,
        xyxy: d.xyxy,
        frame_index: d.frame_index,
        time_seconds: d.time_seconds,
      })),
      dismissed_indices: input.dismissedIndices,
      grading_preset: input.gradingPreset,
      pixels_per_inch: input.pixelsPerInch,
      fabric_width_inches: input.fabricWidthInches,
      inspected_length_inches: input.inspectedLengthInches,
      image_width: input.imageWidth,
      image_height: input.imageHeight,
      frames_processed: input.framesProcessed,
      frame_dimensions: frameDimsPayload,
      media_type: input.mediaType,
      baseline_similarity_score: input.baselineSimilarityScore,
      weave_deviation_flag: input.weaveDeviationFlag,
      operator_verified: input.operatorVerified,
      manager_signoff: role === "manager" && input.managerSignoff,
      notes: input.notes ?? null,
    }),
    signal,
  });
  const payload: unknown = await response.json();
  if (
    !response.ok ||
    !record(payload) ||
    typeof payload.roll_id !== "string"
  ) {
    throw new Error(
      record(payload) && typeof payload.detail === "string"
        ? payload.detail
        : `Certificate export failed (${response.status}).`,
    );
  }
  return payload as unknown as RollQualityCertificate;
}
