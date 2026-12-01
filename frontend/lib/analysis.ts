// Typed runtime-checked contract for the real FastAPI local-demo endpoint.

export const API_BASE = (process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000").replace(/\/+$/, "");
export type Grade = "A" | "B" | "C" | "D";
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
const record = (v: unknown): v is Record<string, unknown> => typeof v === "object" && v !== null && !Array.isArray(v);
const number = (v: unknown): v is number => typeof v === "number" && Number.isFinite(v);

export function parseAnalysis(value: unknown): Analysis {
  if (!record(value) || typeof value.analysis_id !== "string" ||
    !/^[0-9a-f]{32}$/.test(value.analysis_id) ||
    typeof value.media_type !== "string" || !["image", "video"].includes(value.media_type) ||
    typeof value.annotated_url !== "string" ||
    !new RegExp(`^/api/results/${value.analysis_id}/annotated\\.(png|webm)$`).test(value.annotated_url) ||
    typeof value.grade !== "string" || !["A", "B", "C", "D"].includes(value.grade) ||
    !number(value.total_points) || !number(value.defect_count) ||
    !number(value.frames_processed) || typeof value.model_sha256 !== "string" ||
    typeof value.counting_basis !== "string" || value.provisional !== true || value.policy !== "demo-v1" ||
    !Array.isArray(value.warnings) || !value.warnings.every((w) => typeof w === "string") ||
    !record(value.defect_breakdown_by_class) ||
    !Object.values(value.defect_breakdown_by_class).every((b) => record(b) && number(b.count) && number(b.points)) ||
    !Array.isArray(value.detections) || !value.detections.every((d: unknown) =>
      record(d) && typeof d.class_name === "string" && number(d.confidence) && d.confidence >= 0 && d.confidence <= 1 &&
      number(d.penalty_points) && Array.isArray(d.xyxy) && d.xyxy.length === 4 && d.xyxy.every(number) &&
      (d.frame_index === null || number(d.frame_index)) && (d.time_seconds === null || number(d.time_seconds)))) {
    throw new Error("The backend returned an unexpected response. Check that both services use the same version.");
  }
  return value as unknown as Analysis;
}

export async function analyzeFile(file: File, signal: AbortSignal): Promise<Analysis> {
  const form = new FormData();
  form.append("file", file);
  const response = await fetch(`${API_BASE}/api/analyze`, { method: "POST", body: form, signal });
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
      record(payload) && typeof payload.detail === "string" && payload.detail.trim().length > 0
        ? payload.detail
        : `Analysis failed (${response.status}).`;
    throw new Error(detail);
  }
  if (payload === null) {
    throw new Error("The backend returned an unexpected response. Check that both services use the same version.");
  }
  return parseAnalysis(payload);
}
