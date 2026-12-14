// Typed runtime-checked API client, ASTM D5430-13 single & roll-batch recalculation helpers, and RBAC utilities.

export const API_BASE = (
  process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000"
).replace(/\/+$/, "");

export type Grade = "A" | "B" | "C" | "D";
export type GradingPreset = "standard" | "export_strict";
export type UserRole = "operator" | "manager" | "maintenance";
export type FactoryShift = "Shift A" | "Shift B" | "Shift C";
export type LoomId = "LOOM-01" | "LOOM-02" | "LOOM-03";
export type ViewMode = "boxes" | "heatmap" | "preprocessed" | "original";

export const FACTORY_SHIFTS: ReadonlyArray<FactoryShift> = [
  "Shift A",
  "Shift B",
  "Shift C",
];
export const LOOM_IDS: ReadonlyArray<LoomId> = [
  "LOOM-01",
  "LOOM-02",
  "LOOM-03",
];
export const MANAGER_REQUIRED_TOOLTIP = "Manager role required";
export const ROLE_STORAGE_KEY = "fabrix_qa_role";
export const AUTH_STORAGE_KEY = "fabrix_qa_auth";

export interface AuthUser {
  id: number;
  employee_id: string;
  full_name: string;
  email: string;
  role: UserRole;
  shift: FactoryShift;
  created_at: string;
}

export interface AuthSession {
  access_token: string;
  token_type: "bearer";
  user: AuthUser;
}

export class AuthUnauthorizedError extends Error {
  constructor(message = "Session expired or invalid. Please sign in again.") {
    super(message);
    this.name = "AuthUnauthorizedError";
  }
}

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
  machine_id: string;
  shift: FactoryShift;
  inspected_by: string;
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
  calibration_source?: "assumed_demo" | "manual_override" | "ruler_calibrated";
  calibration_verified?: boolean;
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

const DEFAULT_FABRIC_WIDTH_INCHES = 60.0;
const DEFAULT_FRAME_PX = 640;
// Assumed demo calibration: 640 px covering an assumed 60-inch roll width (~10.6667 px/in).
const DEFAULT_PIXELS_PER_INCH = Number(
  (DEFAULT_FRAME_PX / DEFAULT_FABRIC_WIDTH_INCHES).toFixed(4),
);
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
  if (raw === "manager") return "manager";
  if (raw === "maintenance") return "maintenance";
  return "operator";
}

export function normalizeLoomId(raw: unknown): LoomId {
  if (raw === "LOOM-02") return "LOOM-02";
  if (raw === "LOOM-03") return "LOOM-03";
  return "LOOM-01";
}

export function normalizeShift(raw: unknown): FactoryShift {
  if (raw === "Shift B") return "Shift B";
  if (raw === "Shift C") return "Shift C";
  return "Shift A";
}

export interface PasswordStrengthResult {
  level: 0 | 1 | 2 | 3;
  label: "Empty" | "Weak" | "Fair" | "Strong";
}

export function evaluatePasswordStrength(
  password: string,
): PasswordStrengthResult {
  if (!password) {
    return { level: 0, label: "Empty" };
  }
  const hasLower = /[a-z]/.test(password);
  const hasUpper = /[A-Z]/.test(password);
  const hasDigit = /\d/.test(password);
  const hasSymbol = /[^A-Za-z0-9]/.test(password);
  const classes = [hasLower, hasUpper, hasDigit, hasSymbol].filter(
    Boolean,
  ).length;

  if (password.length < 8 || classes <= 1) {
    return { level: 1, label: "Weak" };
  }
  if (
    (password.length >= 10 && classes >= 3) ||
    (password.length >= 8 && classes === 4)
  ) {
    return { level: 3, label: "Strong" };
  }
  return { level: 2, label: "Fair" };
}

export function formatRoleLabel(role: UserRole): string {
  if (role === "manager") return "Manager";
  if (role === "maintenance") return "Maintenance";
  return "Operator";
}

export function defaultRouteForRole(role: UserRole): string {
  return role === "maintenance" ? "/maintenance" : "/";
}

export function canAccessRoute(role: UserRole, pathname: string): boolean {
  if (
    pathname === "/" ||
    pathname.startsWith("/history") ||
    pathname.startsWith("/analytics")
  ) {
    return role === "operator" || role === "manager";
  }
  if (pathname.startsWith("/maintenance")) {
    return role === "maintenance" || role === "manager";
  }
  return true;
}

export function parseAuthResponse(value: unknown): AuthSession {
  if (
    !record(value) ||
    typeof value.access_token !== "string" ||
    value.access_token.trim().length < 12 ||
    !record(value.user) ||
    !number(value.user.id) ||
    typeof value.user.full_name !== "string" ||
    value.user.full_name.trim().length === 0 ||
    typeof value.user.email !== "string" ||
    value.user.email.trim().length === 0 ||
    typeof value.user.role !== "string" ||
    !["operator", "manager", "maintenance"].includes(value.user.role)
  ) {
    throw new Error("Unexpected authentication payload returned by backend.");
  }
  const normalizedUserRole = normalizeRole(value.user.role);
  const fallbackEmpId =
    normalizedUserRole === "manager"
      ? "MGR-01"
      : normalizedUserRole === "maintenance"
        ? "MNT-04"
        : "OP-101";
  return {
    access_token: value.access_token,
    token_type: "bearer",
    user: {
      id: value.user.id,
      employee_id:
        typeof value.user.employee_id === "string" &&
        value.user.employee_id.trim().length > 0
          ? value.user.employee_id.trim().toUpperCase()
          : fallbackEmpId,
      full_name: value.user.full_name,
      email: value.user.email,
      role: normalizedUserRole,
      shift: normalizeShift(value.user.shift),
      created_at:
        typeof value.user.created_at === "string"
          ? value.user.created_at
          : new Date().toISOString(),
    },
  };
}

export function parseStoredAuthJson(rawJson: string | null): AuthSession | null {
  if (!rawJson) return null;
  try {
    const decoded: unknown = JSON.parse(rawJson);
    return parseAuthResponse(decoded);
  } catch {
    return null;
  }
}

export function readStoredAuthSession(): AuthSession | null {
  if (typeof window === "undefined") return null;
  try {
    const raw =
      window.localStorage.getItem(AUTH_STORAGE_KEY) ??
      window.sessionStorage.getItem(AUTH_STORAGE_KEY);
    return parseStoredAuthJson(raw);
  } catch {
    return null;
  }
}

export function readStoredAuthToken(): string | null {
  return readStoredAuthSession()?.access_token ?? null;
}

export function buildRoleHeaders(
  role: UserRole,
  extra?: Record<string, string>,
  explicitToken?: string | null,
): Record<string, string> {
  const token =
    explicitToken !== undefined ? explicitToken : readStoredAuthToken();
  const headers: Record<string, string> = {
    ...extra,
    "X-User-Role": role,
  };
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }
  return headers;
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
  // Area-based Clean Yield % = ((Inspected Area - Defective Area) / Inspected Area) * 100
  const frameAreasPx: number[] = [];
  for (let frameIdx = 0; frameIdx < safeFrames; frameIdx += 1) {
    const framePx = resolveFramePixels(
      frameIdx,
      options.frameDimensions,
      refWidthPx,
      refHeightPx,
    );
    frameAreasPx.push(Math.max(1, framePx.width * framePx.height));
  }
  const defectiveAreaByFrame = new Map<number, number>();
  for (const item of activeDetections) {
    const rawIdx = item.detection.frame_index ?? 0;
    const fIdx = rawIdx >= 0 && rawIdx < safeFrames ? rawIdx : 0;
    const [x1, y1, x2, y2] = item.detection.xyxy;
    const boxArea = Math.max(0, (x2 - x1) * (y2 - y1));
    defectiveAreaByFrame.set(
      fIdx,
      (defectiveAreaByFrame.get(fIdx) ?? 0) + boxArea,
    );
  }
  const totalInspectedPx = frameAreasPx.reduce((sum, a) => sum + a, 0);
  const totalDefectivePx = frameAreasPx.reduce(
    (sum, area, idx) =>
      sum + Math.min(area, defectiveAreaByFrame.get(idx) ?? 0),
    0,
  );
  const cleanRatio = Math.max(
    0,
    Math.min(1, (totalInspectedPx - totalDefectivePx) / totalInspectedPx),
  );
  const cleanYieldPercent = Number((cleanRatio * 100.0).toFixed(2));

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
  calibrationVerified = false,
): string {
  const yieldText = Number.isInteger(cleanYieldPercent)
    ? String(cleanYieldPercent)
    : cleanYieldPercent.toFixed(1);
  const frameTag =
    totalFrames > 1 ? ` · ${cleanFramesCount}/${totalFrames} clean frames` : "";
  const calTag = calibrationVerified ? "Area-Based" : "Provisional · Assumed Cal.";
  return `${yieldText}% Clean Yield (${calTag}${frameTag})`;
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
    machine_id:
      typeof value.machine_id === "string" && value.machine_id.trim().length > 0
        ? value.machine_id
        : "LOOM-01",
    shift: normalizeShift(value.shift),
    inspected_by:
      typeof value.inspected_by === "string" &&
      value.inspected_by.trim().length > 0
        ? value.inspected_by
        : "Shift Operator",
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
    calibration_source:
      value.calibration_source === "ruler_calibrated" ||
      value.calibration_source === "manual_override"
        ? value.calibration_source
        : "assumed_demo",
    calibration_verified: Boolean(value.calibration_verified),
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
  machineId?: string;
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
  const machineId = opts.machineId ?? "LOOM-01";

  const form = new FormData();
  form.append("file", file);
  form.append("grading_preset", preset);
  form.append("machine_id", machineId);

  const query = new URLSearchParams({
    grading_preset: preset,
    machine_id: machineId,
  });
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
  const machineId = opts.machineId ?? "LOOM-01";

  const form = new FormData();
  files.forEach((file) => {
    form.append("files", file);
  });
  form.append("grading_preset", preset);
  form.append("machine_id", machineId);

  const query = new URLSearchParams({
    grading_preset: preset,
    machine_id: machineId,
  });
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
  analysisId?: string;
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
      analysis_id: input.analysisId ?? null,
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

export type ThemeMode = "light" | "dark";
export const THEME_STORAGE_KEY = "fabrix_qa_theme";

export function normalizeTheme(raw: unknown): ThemeMode {
  return raw === "dark" ? "dark" : "light";
}

// --- Module 7 JWT Authentication, Public Certificate Verification & Machine Health APIs ---

export async function loginUserApi(
  input: {
    identifier: string;
    password: string;
    shift?: FactoryShift;
    remember_shift?: boolean;
  },
  signal?: AbortSignal,
): Promise<AuthSession> {
  const response = await fetch(`${API_BASE}/auth/login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      identifier: input.identifier.trim(),
      password: input.password,
      shift: input.shift ?? "Shift A",
      remember_shift: input.remember_shift ?? true,
    }),
    signal,
  });
  const payload: unknown = await response.json().catch(() => null);
  if (!response.ok) {
    throw new Error(
      record(payload) && typeof payload.detail === "string"
        ? payload.detail
        : `Sign-in failed (${response.status}).`,
    );
  }
  return parseAuthResponse(payload);
}

export async function signupUserApi(
  input: {
    full_name: string;
    employee_id: string;
    email: string;
    password: string;
    role: UserRole;
    shift: FactoryShift;
  },
  signal?: AbortSignal,
): Promise<AuthSession> {
  const response = await fetch(`${API_BASE}/auth/signup`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      full_name: input.full_name.trim(),
      employee_id: input.employee_id.trim().toUpperCase(),
      email: input.email.trim().toLowerCase(),
      password: input.password,
      role: input.role,
      shift: input.shift,
    }),
    signal,
  });
  const payload: unknown = await response.json().catch(() => null);
  if (!response.ok) {
    const detailMsg =
      record(payload) && typeof payload.detail === "string"
        ? payload.detail
        : record(payload) && Array.isArray(payload.detail)
          ? payload.detail
              .map((err) =>
                record(err) && typeof err.msg === "string" ? err.msg : "",
              )
              .filter(Boolean)
              .join(" ")
          : "";
    throw new Error(detailMsg || `Account registration failed (${response.status}).`);
  }
  return parseAuthResponse(payload);
}

export async function fetchCurrentUserApi(
  token: string,
  signal?: AbortSignal,
): Promise<AuthSession> {
  const response = await fetch(`${API_BASE}/auth/me`, {
    method: "GET",
    headers: {
      Authorization: `Bearer ${token}`,
    },
    cache: "no-store",
    signal,
  });
  const payload: unknown = await response.json().catch(() => null);
  if (response.status === 401) {
    throw new AuthUnauthorizedError(
      record(payload) && typeof payload.detail === "string"
        ? payload.detail
        : "Session expired or invalid. Please sign in again.",
    );
  }
  if (!response.ok) {
    throw new Error(
      record(payload) && typeof payload.detail === "string"
        ? payload.detail
        : `Session verification failed (${response.status}).`,
    );
  }
  return parseAuthResponse(payload);
}

export type MachineIssueType =
  | "Track Alignment Drift"
  | "Repeated Hole Pattern"
  | "Oil Contamination"
  | "Grade-C Threshold Exceeded";
export type MachineSeverity = "Warning" | "Critical";
export type MachineReportStatus = "Open" | "Resolved";
export type LoomHealthStatus = "Healthy" | "Warning" | "Critical";

export interface MachineReportItem {
  id: number;
  report_code: string;
  machine_id: string;
  roll_code: string;
  issue_type: string;
  severity: MachineSeverity;
  defect_count: number;
  x_track_percent: number | null;
  status: MachineReportStatus;
  resolved_by: string | null;
  resolution_note: string | null;
  resolved_at: string | null;
  created_at: string;
}

export interface LoomHealthCard {
  machine_id: string;
  status: LoomHealthStatus;
  open_reports_count: number;
  total_rolls_inspected: number;
  average_clean_yield_percent: number;
  recurring_track_warning: boolean;
  latest_x_track_percent: number | null;
}

export interface MachineHealthSummary {
  active_looms_monitored: number;
  open_maintenance_alerts: number;
  most_frequent_fault: string;
  most_frequent_fault_count: number;
  resolved_issues_count: number;
  looms: LoomHealthCard[];
}

export function parseMachineReportItem(
  item: unknown,
  idx = 0,
): MachineReportItem {
  if (
    !record(item) ||
    !number(item.id) ||
    typeof item.machine_id !== "string" ||
    typeof item.roll_code !== "string" ||
    typeof item.issue_type !== "string" ||
    typeof item.severity !== "string" ||
    !["Warning", "Critical"].includes(item.severity) ||
    typeof item.status !== "string" ||
    !["Open", "Resolved"].includes(item.status) ||
    typeof item.created_at !== "string"
  ) {
    throw new Error(`Invalid machine defect report at index ${idx}.`);
  }
  return {
    id: item.id,
    report_code:
      typeof item.report_code === "string"
        ? item.report_code
        : `MNT-${String(item.id).padStart(3, "0")}`,
    machine_id: item.machine_id,
    roll_code: item.roll_code,
    issue_type: item.issue_type,
    severity: item.severity as MachineSeverity,
    defect_count: number(item.defect_count) ? item.defect_count : 1,
    x_track_percent: number(item.x_track_percent) ? item.x_track_percent : null,
    status: item.status as MachineReportStatus,
    resolved_by: typeof item.resolved_by === "string" ? item.resolved_by : null,
    resolution_note:
      typeof item.resolution_note === "string" ? item.resolution_note : null,
    resolved_at: typeof item.resolved_at === "string" ? item.resolved_at : null,
    created_at: item.created_at,
  };
}

export function parseMachineReportsList(value: unknown): MachineReportItem[] {
  if (!Array.isArray(value)) {
    throw new Error("Unexpected machine defect reports payload from backend.");
  }
  return value.map((item, idx) => parseMachineReportItem(item, idx));
}

export function parseMachineHealthSummary(
  value: unknown,
): MachineHealthSummary {
  if (
    !record(value) ||
    !number(value.active_looms_monitored) ||
    !number(value.open_maintenance_alerts) ||
    typeof value.most_frequent_fault !== "string" ||
    !number(value.resolved_issues_count) ||
    !Array.isArray(value.looms)
  ) {
    throw new Error("Unexpected machine health summary payload from backend.");
  }
  const looms: LoomHealthCard[] = value.looms.map((loom, idx) => {
    if (
      !record(loom) ||
      typeof loom.machine_id !== "string" ||
      typeof loom.status !== "string" ||
      !["Healthy", "Warning", "Critical"].includes(loom.status) ||
      !number(loom.total_rolls_inspected) ||
      !number(loom.average_clean_yield_percent)
    ) {
      throw new Error(`Invalid loom health card at index ${idx}.`);
    }
    return {
      machine_id: loom.machine_id,
      status: loom.status as LoomHealthStatus,
      open_reports_count: number(loom.open_reports_count)
        ? loom.open_reports_count
        : 0,
      total_rolls_inspected: loom.total_rolls_inspected,
      average_clean_yield_percent: loom.average_clean_yield_percent,
      recurring_track_warning: Boolean(loom.recurring_track_warning),
      latest_x_track_percent: number(loom.latest_x_track_percent)
        ? loom.latest_x_track_percent
        : null,
    };
  });

  return {
    active_looms_monitored: value.active_looms_monitored,
    open_maintenance_alerts: value.open_maintenance_alerts,
    most_frequent_fault: value.most_frequent_fault,
    most_frequent_fault_count: number(value.most_frequent_fault_count)
      ? value.most_frequent_fault_count
      : 0,
    resolved_issues_count: value.resolved_issues_count,
    looms,
  };
}

export async function fetchMachineHealthSummary(
  role: UserRole = "maintenance",
  signal?: AbortSignal,
): Promise<MachineHealthSummary> {
  const response = await fetch(`${API_BASE}/machines/summary`, {
    method: "GET",
    headers: buildRoleHeaders(role),
    cache: "no-store",
    signal,
  });
  const payload: unknown = await response.json().catch(() => null);
  if (!response.ok) {
    throw new Error(
      record(payload) && typeof payload.detail === "string"
        ? payload.detail
        : `Could not load machine health summary (${response.status}).`,
    );
  }
  return parseMachineHealthSummary(payload);
}

export async function fetchMachineReports(
  options: {
    machineId?: string;
    status?: "ALL" | "Open" | "Resolved";
    role?: UserRole;
    signal?: AbortSignal;
  } = {},
): Promise<MachineReportItem[]> {
  const role = options.role ?? "maintenance";
  const query = new URLSearchParams();
  if (options.machineId && options.machineId !== "ALL") {
    query.set("machine_id", options.machineId);
  }
  if (options.status && options.status !== "ALL") {
    query.set("status", options.status);
  }
  const qs = query.toString();
  const response = await fetch(
    `${API_BASE}/machines/reports${qs ? `?${qs}` : ""}`,
    {
      method: "GET",
      headers: buildRoleHeaders(role),
      cache: "no-store",
      signal: options.signal,
    },
  );
  const payload: unknown = await response.json().catch(() => null);
  if (!response.ok) {
    throw new Error(
      record(payload) && typeof payload.detail === "string"
        ? payload.detail
        : `Could not load machine defect reports (${response.status}).`,
    );
  }
  return parseMachineReportsList(payload);
}

export async function resolveMachineReportApi(
  reportId: number,
  resolutionNote: string,
  role: UserRole = "maintenance",
  signal?: AbortSignal,
): Promise<MachineReportItem> {
  const response = await fetch(
    `${API_BASE}/machines/reports/${encodeURIComponent(String(reportId))}/resolve`,
    {
      method: "PATCH",
      headers: buildRoleHeaders(role, { "Content-Type": "application/json" }),
      body: JSON.stringify({ resolution_note: resolutionNote.trim() }),
      signal,
    },
  );
  const payload: unknown = await response.json().catch(() => null);
  if (!response.ok) {
    throw new Error(
      record(payload) && typeof payload.detail === "string"
        ? payload.detail
        : `Could not mark machine report resolved (${response.status}).`,
    );
  }
  return parseMachineReportItem(payload);
}

// --- Roll History & Industrial Yield Analytics APIs ---
// Note: PDF certificates and automated PDF reports are deferred to FYP 2.

export interface RollHistoryItem {
  analysis_id: string;
  roll_id: string;
  timestamp: string;
  media_type: "image" | "video";
  preset: GradingPreset;
  total_points: number;
  points_per_100_sq_yds: number;
  grade: Grade;
  clean_yield_percent: number;
  frames_processed: number;
  defect_count: number;
  defect_breakdown_by_class: Record<string, { count: number; points: number }>;
  annotated_url: string;
  warnings: string[];
  machine_id: string;
  shift: string;
  inspected_by: string;
  fabric_width_inches: number;
  inspected_length_inches: number;
  pixels_per_inch: number;
  track_alignment_warning: boolean;
  aligned_track_x: number | null;
  baseline_similarity_score: number | null;
  weave_deviation_flag: boolean;
}

export interface RollHistoryDetail extends RollHistoryItem {
  detections: Detection[];
}

export interface HistorySummaryCounts {
  total_rolls: number;
  grade_a_count: number;
  grade_b_count: number;
  grade_c_count: number;
  average_yield_percent: number;
}

export interface RollHistoryListResponse {
  items: RollHistoryItem[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
  summary: HistorySummaryCounts;
}

export interface GradeDistributionItem {
  grade: Grade;
  count: number;
  percentage: number;
}

export interface DefectClassAnalyticsItem {
  class_name: string;
  count: number;
  points: number;
  percentage: number;
}

export interface YieldTrendPoint {
  analysis_id: string;
  roll_id: string;
  timestamp: string;
  grade: Grade;
  clean_yield_percent: number;
  points_per_100_sq_yds: number;
  defect_count: number;
  total_points: number;
  machine_id: string;
}

export interface AnalyticsResponse {
  total_rolls_inspected: number;
  average_yield_percent: number;
  pass_rate_percent: number;
  total_sq_yds_inspected: number;
  total_frames_inspected: number;
  total_defects_detected: number;
  top_recurring_defect: string | null;
  top_recurring_defect_count: number;
  grade_distribution: GradeDistributionItem[];
  defect_breakdown: DefectClassAnalyticsItem[];
  yield_trend: YieldTrendPoint[];
  recurring_defect_alerts: string[];
}

export async function fetchRollHistory(
  options: {
    grade?: "ALL" | Grade;
    search?: string;
    sort?: "newest" | "oldest";
    page?: number;
    pageSize?: number;
    role?: UserRole;
    signal?: AbortSignal;
  } = {},
): Promise<RollHistoryListResponse> {
  const role = options.role ?? "operator";
  const query = new URLSearchParams();
  if (options.grade && options.grade !== "ALL") {
    query.set("grade", options.grade);
  }
  if (options.search && options.search.trim()) {
    query.set("search", options.search.trim());
  }
  if (options.sort) {
    query.set("sort", options.sort);
  }
  if (options.page) {
    query.set("page", String(options.page));
  }
  if (options.pageSize) {
    query.set("page_size", String(options.pageSize));
  }
  const qs = query.toString();
  const response = await fetch(`${API_BASE}/api/history${qs ? `?${qs}` : ""}`, {
    method: "GET",
    headers: buildRoleHeaders(role),
    cache: "no-store",
    signal: options.signal,
  });
  const payload: unknown = await response.json().catch(() => null);
  if (!response.ok || !record(payload)) {
    throw new Error(
      record(payload) && typeof payload.detail === "string"
        ? payload.detail
        : `Could not load roll history (${response.status}).`,
    );
  }
  return payload as unknown as RollHistoryListResponse;
}

export async function fetchRollHistoryDetail(
  analysisId: string,
  role: UserRole = "operator",
  signal?: AbortSignal,
): Promise<RollHistoryDetail> {
  const response = await fetch(
    `${API_BASE}/api/history/${encodeURIComponent(analysisId)}`,
    {
      method: "GET",
      headers: buildRoleHeaders(role),
      cache: "no-store",
      signal,
    },
  );
  const payload: unknown = await response.json().catch(() => null);
  if (!response.ok || !record(payload)) {
    throw new Error(
      record(payload) && typeof payload.detail === "string"
        ? payload.detail
        : `Could not load roll inspection detail (${response.status}).`,
    );
  }
  return payload as unknown as RollHistoryDetail;
}

export async function fetchYieldAnalytics(
  role: UserRole = "operator",
  signal?: AbortSignal,
): Promise<AnalyticsResponse> {
  const response = await fetch(`${API_BASE}/api/analytics`, {
    method: "GET",
    headers: buildRoleHeaders(role),
    cache: "no-store",
    signal,
  });
  const payload: unknown = await response.json().catch(() => null);
  if (!response.ok || !record(payload)) {
    throw new Error(
      record(payload) && typeof payload.detail === "string"
        ? payload.detail
        : `Could not load yield analytics (${response.status}).`,
    );
  }
  return payload as unknown as AnalyticsResponse;
}
