// Warm Linen & Terracotta single-page inspection workspace with live operator review.
"use client";

import {
  useCallback,
  useEffect,
  useId,
  useMemo,
  useRef,
  useState,
  type DragEvent,
  type KeyboardEvent as ReactKeyboardEvent,
} from "react";
import Link from "next/link";
import {
  API_BASE,
  GRADE_BANDS,
  analyzeFile,
  buildExportSummary,
  checkBackendHealth,
  computeSpatialMapPoints,
  formatDefectLabel,
  formatEdgeLatency,
  recalculateInspection,
  type Analysis,
  type MediaDimensions,
  type ViewMode,
} from "../lib/analysis";

type ThemeMode = "light" | "dark";

interface SessionCheckItem {
  id: string;
  checkNumber: number;
  file: File;
  fileName: string;
  fileSize: number;
  originalUrl: string;
  thumbnailUrl: string | null;
  dimensions: MediaDimensions | null;
  analysis: Analysis;
  latencyMs: number;
  dismissedIndices: number[];
  approved: boolean;
  approvedAt: string | null;
  alertAcknowledged: boolean;
}

const MAX_UPLOAD_BYTES = 25 * 1024 * 1024;
const PROGRESS_LABELS = [
  "1. Preprocessing frame",
  "2. YOLOv8n detection",
  "3. 4-point grade",
] as const;

function formatFileSize(bytes: number): string {
  return `${(bytes / (1024 * 1024)).toFixed(2)} MiB`;
}

function isImageFilename(file: File): boolean {
  return (
    file.type.startsWith("image/") || /\.(png|jpe?g)$/i.test(file.name)
  );
}

function createThumbnailDataUrl(
  source: CanvasImageSource,
  sourceWidth: number,
  sourceHeight: number,
): string | null {
  if (sourceWidth <= 0 || sourceHeight <= 0) return null;
  try {
    const maxEdge = 180;
    const scale = Math.min(1, maxEdge / Math.max(sourceWidth, sourceHeight));
    const width = Math.max(1, Math.round(sourceWidth * scale));
    const height = Math.max(1, Math.round(sourceHeight * scale));
    const canvas = document.createElement("canvas");
    canvas.width = width;
    canvas.height = height;
    const ctx = canvas.getContext("2d");
    if (!ctx) return null;
    ctx.drawImage(source, 0, 0, width, height);
    return canvas.toDataURL("image/jpeg", 0.84);
  } catch {
    return null;
  }
}

export default function HomePage() {
  const heatmapFilterId = useId().replace(/:/g, "");
  const fileInputRef = useRef<HTMLInputElement>(null);
  const inFlight = useRef(false);
  const objectUrlsRef = useRef<Set<string>>(new Set());
  const nextCheckNumberRef = useRef(1);

  // Theme & top-level UI state
  const [theme, setTheme] = useState<ThemeMode>("light");
  const [backendOnline, setBackendOnline] = useState<boolean>(false);
  const [showDemoBanner, setShowDemoBanner] = useState<boolean>(true);
  const [isDragging, setIsDragging] = useState<boolean>(false);

  // Active sample & inspection state
  const [file, setFile] = useState<File | null>(null);
  const [sampleName, setSampleName] = useState<string>("");
  const [sampleSize, setSampleSize] = useState<number>(0);
  const [originalUrl, setOriginalUrl] = useState<string>("");
  const [thumbnailUrl, setThumbnailUrl] = useState<string | null>(null);
  const [dimensions, setDimensions] = useState<MediaDimensions | null>(null);

  const [result, setResult] = useState<Analysis | null>(null);
  const [latencyMs, setLatencyMs] = useState<number>(0);
  const [dismissedIndices, setDismissedIndices] = useState<number[]>([]);
  const [approved, setApproved] = useState<boolean>(false);
  const [approvedAt, setApprovedAt] = useState<string | null>(null);
  const [alertAcknowledged, setAlertAcknowledged] = useState<boolean>(false);

  // View controls & progress state
  const [viewMode, setViewMode] = useState<ViewMode>("boxes");
  const [zoomed, setZoomed] = useState<boolean>(false);
  const [busy, setBusy] = useState<boolean>(false);
  const [analysisStage, setAnalysisStage] = useState<0 | 1 | 2 | 3>(0);
  const [failedStage, setFailedStage] = useState<number | null>(null);
  const [error, setError] = useState<string>("");
  const [mediaError, setMediaError] = useState<boolean>(false);
  const [showAllPills, setShowAllPills] = useState<boolean>(false);

  // Session history
  const [sessionChecks, setSessionChecks] = useState<SessionCheckItem[]>([]);
  const [activeSessionId, setActiveSessionId] = useState<string | null>(null);

  // Sync theme attribute to <html>
  useEffect(() => {
    document.documentElement.dataset.theme = theme;
  }, [theme]);

  // Cleanup session blob URLs only on page unmount
  useEffect(() => {
    const registry = objectUrlsRef.current;
    return () => {
      registry.forEach((url) => URL.revokeObjectURL(url));
      registry.clear();
    };
  }, []);

  // Poll FastAPI /health for live status pill
  useEffect(() => {
    let active = true;
    const poll = async () => {
      const ok = await checkBackendHealth();
      if (active) {
        setBackendOnline(ok);
      }
    };
    void poll();
    const timer = window.setInterval(() => {
      void poll();
    }, 15_000);
    return () => {
      active = false;
      window.clearInterval(timer);
    };
  }, []);

  // Keyboard shortcuts: 1 Boxes, 2 Heatmap, 3 Original, Z Zoom
  useEffect(() => {
    function handleKeyDown(event: globalThis.KeyboardEvent) {
      if (event.metaKey || event.ctrlKey || event.altKey) return;
      const target = event.target as HTMLElement | null;
      if (
        target &&
        (target.tagName === "INPUT" ||
          target.tagName === "TEXTAREA" ||
          target.tagName === "SELECT" ||
          target.isContentEditable)
      ) {
        return;
      }
      if (event.key === "1") {
        setViewMode("boxes");
      } else if (event.key === "2") {
        setViewMode("heatmap");
      } else if (event.key === "3") {
        setViewMode("original");
      } else if (event.key === "z" || event.key === "Z") {
        setZoomed((prev) => !prev);
      }
    }
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, []);

  const dismissedSet = useMemo(
    () => new Set<number>(dismissedIndices),
    [dismissedIndices],
  );

  const recalculated = useMemo(
    () => recalculateInspection(result?.detections ?? [], dismissedSet),
    [result, dismissedSet],
  );

  const spatialPoints = useMemo(
    () =>
      result
        ? computeSpatialMapPoints(result.detections, dismissedSet, dimensions)
        : [],
    [result, dismissedSet, dimensions],
  );

  const latencyInfo = useMemo(
    () => formatEdgeLatency(latencyMs, result?.frames_processed ?? 1),
    [latencyMs, result],
  );

  const showEscalationToast = Boolean(
    result && recalculated.isEscalated && !alertAcknowledged,
  );

  const syncSessionItem = useCallback(
    (
      sessionId: string | null,
      patch: Partial<
        Pick<
          SessionCheckItem,
          | "dismissedIndices"
          | "approved"
          | "approvedAt"
          | "alertAcknowledged"
          | "dimensions"
        >
      >,
    ) => {
      if (!sessionId) return;
      setSessionChecks((prev) =>
        prev.map((item) =>
          item.id === sessionId ? { ...item, ...patch } : item,
        ),
      );
    },
    [],
  );

  function toggleTheme() {
    setTheme((prev) => (prev === "light" ? "dark" : "light"));
  }

  function openFilePicker() {
    if (busy || inFlight.current) return;
    fileInputRef.current?.click();
  }

  function selectFile(next: File | null) {
    if (fileInputRef.current) fileInputRef.current.value = "";
    if (!next) return;
    setError("");
    setMediaError(false);
    setFailedStage(null);
    setShowAllPills(false);

    if (next.size > MAX_UPLOAD_BYTES) {
      setError("Choose a file smaller than 25 MiB.");
      return;
    }

    const blobUrl = URL.createObjectURL(next);
    objectUrlsRef.current.add(blobUrl);

    setFile(next);
    setSampleName(next.name);
    setSampleSize(next.size);
    setOriginalUrl(blobUrl);
    setThumbnailUrl(null);
    setDimensions(null);
    setResult(null);
    setActiveSessionId(null);
    setAnalysisStage(0);
    setDismissedIndices([]);
    setApproved(false);
    setApprovedAt(null);
    setAlertAcknowledged(false);

    if (isImageFilename(next)) {
      const probe = new window.Image();
      probe.onload = () => {
        const dims = {
          width: probe.naturalWidth,
          height: probe.naturalHeight,
        };
        setDimensions(dims);
        const thumb = createThumbnailDataUrl(
          probe,
          probe.naturalWidth,
          probe.naturalHeight,
        );
        if (thumb) setThumbnailUrl(thumb);
      };
      probe.onerror = () => {
        // Keep file selectable so backend validation errors remain testable.
      };
      probe.src = blobUrl;
    } else {
      const videoProbe = document.createElement("video");
      videoProbe.preload = "metadata";
      videoProbe.muted = true;
      videoProbe.playsInline = true;
      videoProbe.onloadedmetadata = () => {
        if (videoProbe.videoWidth > 0 && videoProbe.videoHeight > 0) {
          setDimensions({
            width: videoProbe.videoWidth,
            height: videoProbe.videoHeight,
          });
        }
        try {
          videoProbe.currentTime = Math.min(
            0.1,
            (videoProbe.duration || 0) / 2,
          );
        } catch {
          // Ignore seek errors on unusual containers.
        }
      };
      videoProbe.onloadeddata = () => {
        const thumb = createThumbnailDataUrl(
          videoProbe,
          videoProbe.videoWidth,
          videoProbe.videoHeight,
        );
        if (thumb) setThumbnailUrl(thumb);
      };
      videoProbe.src = blobUrl;
    }
  }

  function handleDrop(event: DragEvent<HTMLDivElement>) {
    event.preventDefault();
    setIsDragging(false);
    if (busy) return;
    const dropped = event.dataTransfer.files?.[0] ?? null;
    if (dropped) {
      selectFile(dropped);
    }
  }

  function handleDropzoneKeyDown(event: ReactKeyboardEvent<HTMLDivElement>) {
    if (event.key === "Enter" || event.key === " ") {
      event.preventDefault();
      openFilePicker();
    }
  }

  async function analyze() {
    if (!file || busy || inFlight.current) return;
    inFlight.current = true;
    setBusy(true);
    setError("");
    setResult(null);
    setMediaError(false);
    setFailedStage(null);
    setDismissedIndices([]);
    setApproved(false);
    setApprovedAt(null);
    setAlertAcknowledged(false);
    setShowAllPills(false);
    setAnalysisStage(1);

    let currentStage = 1;
    const stageTimer = window.setTimeout(() => {
      currentStage = 2;
      setAnalysisStage(2);
    }, 320);

    const controller = new AbortController();
    const timeout = window.setTimeout(() => controller.abort(), 150_000);
    const startedAt = performance.now();

    try {
      const analysis = await analyzeFile(file, controller.signal);
      const elapsed = Math.max(1, Math.round(performance.now() - startedAt));
      window.clearTimeout(stageTimer);
      setAnalysisStage(3);
      setBackendOnline(true);
      setLatencyMs(elapsed);
      setResult(analysis);
      setViewMode("boxes");

      const checkNumber = nextCheckNumberRef.current;
      nextCheckNumberRef.current += 1;

      const entry: SessionCheckItem = {
        id: analysis.analysis_id,
        checkNumber,
        file,
        fileName: file.name,
        fileSize: file.size,
        originalUrl,
        thumbnailUrl,
        dimensions,
        analysis,
        latencyMs: elapsed,
        dismissedIndices: [],
        approved: false,
        approvedAt: null,
        alertAcknowledged: false,
      };
      setSessionChecks((prev) => [...prev, entry]);
      setActiveSessionId(analysis.analysis_id);
    } catch (failure) {
      window.clearTimeout(stageTimer);
      setFailedStage(currentStage);
      if (failure instanceof TypeError) {
        setBackendOnline(false);
      }
      setError(
        failure instanceof Error && failure.name === "AbortError"
          ? "Request timed out. Try a shorter clip."
          : failure instanceof TypeError
            ? `Cannot reach the backend at ${API_BASE}. Start FastAPI and check CORS/configuration.`
            : failure instanceof Error
              ? failure.message
              : "Could not analyze this file.",
      );
    } finally {
      window.clearTimeout(stageTimer);
      window.clearTimeout(timeout);
      inFlight.current = false;
      setBusy(false);
    }
  }

  function dismissDetection(index: number) {
    if (!result) return;
    const nextDismissed = Array.from(new Set([...dismissedIndices, index]));
    const nextSummary = recalculateInspection(
      result.detections,
      new Set(nextDismissed),
    );
    const nextAck = nextSummary.isEscalated ? alertAcknowledged : false;

    setDismissedIndices(nextDismissed);
    setApproved(false);
    setApprovedAt(null);
    setAlertAcknowledged(nextAck);
    syncSessionItem(activeSessionId, {
      dismissedIndices: nextDismissed,
      approved: false,
      approvedAt: null,
      alertAcknowledged: nextAck,
    });
  }

  function undoDismissals() {
    if (!result) return;
    const restoredSummary = recalculateInspection(result.detections, new Set());
    const nextAck = restoredSummary.isEscalated ? false : alertAcknowledged;

    setDismissedIndices([]);
    setApproved(false);
    setApprovedAt(null);
    setAlertAcknowledged(nextAck);
    syncSessionItem(activeSessionId, {
      dismissedIndices: [],
      approved: false,
      approvedAt: null,
      alertAcknowledged: nextAck,
    });
  }

  function toggleApproveGrade() {
    if (!result) return;
    const nextApproved = !approved;
    const nextApprovedAt = nextApproved ? new Date().toISOString() : null;
    setApproved(nextApproved);
    setApprovedAt(nextApprovedAt);
    syncSessionItem(activeSessionId, {
      approved: nextApproved,
      approvedAt: nextApprovedAt,
    });
  }

  function acknowledgeAlert() {
    setAlertAcknowledged(true);
    syncSessionItem(activeSessionId, { alertAcknowledged: true });
  }

  function exportSummary() {
    if (!result) return;
    const payload = buildExportSummary({
      sampleName: sampleName || `sample-${result.analysis_id.slice(0, 8)}`,
      dimensions,
      analysis: result,
      recalculated,
      latencyMs,
      approved,
      approvedAt,
    });
    const blob = new Blob([JSON.stringify(payload, null, 2)], {
      type: "application/json",
    });
    const downloadUrl = URL.createObjectURL(blob);
    const anchor = document.createElement("a");
    anchor.href = downloadUrl;
    anchor.download = `fabrix-qa-summary-${result.analysis_id.slice(0, 8)}.json`;
    document.body.appendChild(anchor);
    anchor.click();
    anchor.remove();
    window.setTimeout(() => URL.revokeObjectURL(downloadUrl), 1000);
  }

  function restoreSessionCheck(item: SessionCheckItem) {
    if (busy) return;
    setError("");
    setMediaError(false);
    setFailedStage(null);
    setShowAllPills(false);

    setFile(item.file);
    setSampleName(item.fileName);
    setSampleSize(item.fileSize);
    setOriginalUrl(item.originalUrl);
    setThumbnailUrl(item.thumbnailUrl);
    setDimensions(item.dimensions);
    setResult(item.analysis);
    setLatencyMs(item.latencyMs);
    setDismissedIndices(item.dismissedIndices);
    setApproved(item.approved);
    setApprovedAt(item.approvedAt);
    setAlertAcknowledged(item.alertAcknowledged);
    setAnalysisStage(3);
    setActiveSessionId(item.id);
  }

  const annotatedMediaUrl = result ? `${API_BASE}${result.annotated_url}` : "";
  const cleanMediaUrl = originalUrl || annotatedMediaUrl;
  const activeStageSource =
    viewMode === "boxes" && (dismissedIndices.length === 0 || !originalUrl)
      ? annotatedMediaUrl
      : cleanMediaUrl;
  const renderCustomImageBoxes = Boolean(
    result &&
      result.media_type === "image" &&
      viewMode === "boxes" &&
      dismissedIndices.length > 0 &&
      originalUrl,
  );

  const visibleActiveDetections = showAllPills
    ? recalculated.activeDetections
    : recalculated.activeDetections.slice(0, 24);

  return (
    <main className="workspace-shell">
      {/* Top Header */}
      <header className="top-header">
        <Link className="brand-group" href="/" aria-label="FabriX-QA home">
          <span className="fx-logo" aria-hidden="true">
            Fx
          </span>
          <span className="brand-titles">
            <span className="brand-name">FabriX-QA</span>
            <span className="brand-subtitle">
              Fabric Intelligence Workspace
            </span>
          </span>
        </Link>

        <div className="header-controls">
          <span
            className={`status-pill ${backendOnline ? "is-online" : "is-offline"}`}
            role="status"
            aria-live="polite"
          >
            <span className="pulse-dot" aria-hidden="true" />
            {backendOnline ? "Backend Connected" : "Backend Offline"}
          </span>

          <span className="model-pill">YOLOv8n · Baseline v3</span>

          <button
            type="button"
            role="switch"
            aria-checked={theme === "dark"}
            aria-label="Toggle light and dark theme"
            className="theme-switch"
            onClick={toggleTheme}
            title={
              theme === "light" ? "Switch to dark mode" : "Switch to light mode"
            }
          >
            <span
              className={`theme-switch-option ${theme === "light" ? "is-active" : ""}`}
              aria-hidden="true"
            >
              <svg
                width="15"
                height="15"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth="2"
                strokeLinecap="round"
                strokeLinejoin="round"
              >
                <circle cx="12" cy="12" r="4" />
                <path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M6.34 17.66l-1.41 1.41M19.07 4.93l-1.41 1.41" />
              </svg>
            </span>
            <span
              className={`theme-switch-option ${theme === "dark" ? "is-active" : ""}`}
              aria-hidden="true"
            >
              <svg
                width="14"
                height="14"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth="2"
                strokeLinecap="round"
                strokeLinejoin="round"
              >
                <path d="M12 3a6 6 0 0 0 9 9 9 9 0 1 1-9-9Z" />
              </svg>
            </span>
          </button>
        </div>
      </header>

      {/* Compact Dismissible Demo Banner */}
      {showDemoBanner && (
        <div className="demo-pill-banner" role="note">
          <div className="demo-pill-content">
            <span className="demo-pill-dot" aria-hidden="true" />
            <span>
              <strong>Local Demo Mode</strong> · Illustrative 4-point grading
            </span>
          </div>
          <button
            type="button"
            className="banner-close-btn"
            onClick={() => setShowDemoBanner(false)}
            aria-label="Dismiss Local Demo Mode banner"
          >
            ×
          </button>
        </div>
      )}

      {/* Floating Grade-C / Grade-D Escalation Toast */}
      {showEscalationToast && result && (
        <aside className="escalation-toast" role="alert" aria-live="assertive">
          <span className="toast-icon" aria-hidden="true">
            !
          </span>
          <div className="toast-body">
            <p className="toast-title">
              Grade C Threshold Crossed · Manager Alert Triggered
            </p>
            <p className="toast-meta tabular">
              Active result: Grade {recalculated.grade} (
              {recalculated.totalPoints} pts) · Operator escalation active
            </p>
            <div className="toast-actions">
              <button
                type="button"
                className="toast-ack-btn"
                onClick={acknowledgeAlert}
              >
                Acknowledge
              </button>
            </div>
          </div>
          <button
            type="button"
            className="toast-close-btn"
            onClick={acknowledgeAlert}
            aria-label="Close escalation alert"
          >
            ×
          </button>
        </aside>
      )}

      {/* Sections 01 & 02 */}
      <div className="inspection-grid">
        {/* 01 Choose a sample */}
        <section className="card-panel" aria-labelledby="upload-title">
          <div className="card-header">
            <div className="section-heading-group">
              <span className="step-badge">01</span>
              <h2 id="upload-title">Choose a sample</h2>
            </div>
          </div>

          <div className="upload-body">
            <input
              ref={fileInputRef}
              className="sr-file-input"
              type="file"
              accept=".png,.jpg,.jpeg,.mp4,.avi,.mov,.webm"
              disabled={busy}
              onChange={(event) => {
                const chosen = event.currentTarget.files?.[0] ?? null;
                event.currentTarget.value = "";
                selectFile(chosen);
              }}
              aria-label="Choose fabric image or video"
            />

            <div
              role="button"
              tabIndex={busy ? -1 : 0}
              aria-label="Drop fabric sample or browse computer"
              className={`dropzone ${isDragging ? "is-dragging" : ""} ${busy ? "is-disabled" : ""}`}
              onClick={openFilePicker}
              onKeyDown={handleDropzoneKeyDown}
              onDragOver={(event) => {
                event.preventDefault();
                if (!busy) setIsDragging(true);
              }}
              onDragLeave={() => setIsDragging(false)}
              onDrop={handleDrop}
            >
              {sampleName ? (
                <div className="dropzone-preview-wrap">
                  <div className="dropzone-thumb-frame">
                    {thumbnailUrl ? (
                      // Local blob/canvas preview cannot use Next static image optimization.
                      // eslint-disable-next-line @next/next/no-img-element
                      <img
                        src={thumbnailUrl}
                        alt={`Selected sample preview for ${sampleName}`}
                      />
                    ) : file && isImageFilename(file) && originalUrl ? (
                      // eslint-disable-next-line @next/next/no-img-element
                      <img
                        src={originalUrl}
                        alt={`Selected sample preview for ${sampleName}`}
                      />
                    ) : originalUrl ? (
                      <video
                        src={originalUrl}
                        muted
                        playsInline
                        preload="metadata"
                        aria-label={`Selected video preview for ${sampleName}`}
                      />
                    ) : (
                      <span className="dropzone-hint">Sample ready</span>
                    )}
                  </div>

                  <div className="dropzone-file-meta tabular">
                    <span className="dropzone-filename" title={sampleName}>
                      {sampleName}
                    </span>
                    <span aria-hidden="true">·</span>
                    <span>
                      {dimensions
                        ? `${dimensions.width}×${dimensions.height}`
                        : formatFileSize(sampleSize)}
                    </span>
                    <button
                      type="button"
                      className="change-sample-link"
                      disabled={busy}
                      onClick={(event) => {
                        event.stopPropagation();
                        openFilePicker();
                      }}
                    >
                      Change
                    </button>
                  </div>
                </div>
              ) : (
                <>
                  <span className="dropzone-icon" aria-hidden="true">
                    <svg
                      width="20"
                      height="20"
                      viewBox="0 0 24 24"
                      fill="none"
                      stroke="currentColor"
                      strokeWidth="2"
                      strokeLinecap="round"
                      strokeLinejoin="round"
                    >
                      <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" />
                      <polyline points="17 8 12 3 7 8" />
                      <line x1="12" y1="3" x2="12" y2="15" />
                    </svg>
                  </span>
                  <span className="dropzone-title">
                    Select fabric image or video
                  </span>
                  <span className="dropzone-hint">
                    Drop a swatch here or browse · PNG, JPEG, MP4, AVI, MOV,
                    WebM
                  </span>
                </>
              )}
            </div>

            <button
              type="button"
              className="analyze-cta"
              disabled={!file || busy}
              onClick={analyze}
            >
              {busy ? (
                <>
                  <span className="spinner-ring" aria-hidden="true" />
                  <span>Analyzing sample…</span>
                </>
              ) : (
                <span>Analyze sample</span>
              )}
            </button>

            <ol
              className="progress-checklist"
              aria-label="Inspection pipeline steps"
            >
              {PROGRESS_LABELS.map((label, idx) => {
                const stepNum = idx + 1;
                const isDone =
                  analysisStage === 3 ||
                  (analysisStage > stepNum && failedStage !== stepNum);
                const isActive = busy && analysisStage === stepNum;
                const isError = !busy && failedStage === stepNum;
                const stateClass = isError
                  ? "is-error"
                  : isDone
                    ? "is-done"
                    : isActive
                      ? "is-active"
                      : "";
                return (
                  <li key={label} className={`progress-step ${stateClass}`}>
                    <span className="step-indicator" aria-hidden="true">
                      {isError ? (
                        "!"
                      ) : isDone ? (
                        "✓"
                      ) : isActive ? (
                        <span className="spinner-ring-dark" />
                      ) : (
                        stepNum
                      )}
                    </span>
                    <span>{label}</span>
                  </li>
                );
              })}
            </ol>

            {error && (
              <div className="error-callout" role="alert">
                {error}
              </div>
            )}

            <p className="upload-limits-note">
              Up to 25 MiB · Images ≤16 MP · Video ≤30s / 300 frames at 25%
              YOLOv8n confidence threshold.
            </p>
          </div>
        </section>

        {/* 02 Detection evidence */}
        <section className="card-panel" aria-labelledby="evidence-title">
          <div className="card-header">
            <div className="section-heading-group">
              <span className="step-badge">02</span>
              <h2 id="evidence-title">Detection evidence</h2>
            </div>

            <div className="evidence-toolbar">
              <div
                className="mode-pill-group"
                role="group"
                aria-label="Evidence display mode"
              >
                {(
                  [
                    ["boxes", "Boxes"],
                    ["heatmap", "Heatmap"],
                    ["original", "Original"],
                  ] as const
                ).map(([mode, label]) => (
                  <button
                    key={mode}
                    type="button"
                    className={`mode-pill ${viewMode === mode ? "is-active" : ""}`}
                    aria-pressed={viewMode === mode}
                    onClick={() => setViewMode(mode)}
                  >
                    {label}
                  </button>
                ))}
              </div>

              <button
                type="button"
                className={`zoom-pill ${zoomed ? "is-active" : ""}`}
                aria-pressed={zoomed}
                onClick={() => setZoomed((prev) => !prev)}
              >
                Zoom 1.5x
              </button>
            </div>
          </div>

          <div className="evidence-body">
            <div className="evidence-viewport" aria-busy={busy}>
              {result ? (
                <>
                  <div
                    className={`media-canvas-frame ${zoomed ? "is-zoomed" : ""}`}
                  >
                    {result.media_type === "image" ? (
                      // Dynamic backend/blob inspection media is rendered unoptimized at native coordinates.
                      // eslint-disable-next-line @next/next/no-img-element
                      <img
                        src={activeStageSource}
                        alt="Inspected fabric sample"
                        onLoad={(event) => {
                          if (!dimensions) {
                            const nextDims = {
                              width: event.currentTarget.naturalWidth,
                              height: event.currentTarget.naturalHeight,
                            };
                            setDimensions(nextDims);
                            syncSessionItem(activeSessionId, {
                              dimensions: nextDims,
                            });
                          }
                        }}
                        onError={() => setMediaError(true)}
                      />
                    ) : (
                      <video
                        key={`${viewMode}-${activeStageSource}`}
                        src={activeStageSource}
                        controls
                        preload="metadata"
                        aria-label="Inspected fabric video"
                        onLoadedMetadata={(event) => {
                          if (
                            !dimensions &&
                            event.currentTarget.videoWidth > 0 &&
                            event.currentTarget.videoHeight > 0
                          ) {
                            const nextDims = {
                              width: event.currentTarget.videoWidth,
                              height: event.currentTarget.videoHeight,
                            };
                            setDimensions(nextDims);
                            syncSessionItem(activeSessionId, {
                              dimensions: nextDims,
                            });
                          }
                        }}
                        onError={() => setMediaError(true)}
                      />
                    )}

                    {/* Dynamic active-only box overlay when operator dismisses false positives on an image */}
                    {renderCustomImageBoxes && (
                      <svg
                        className="overlay-svg"
                        viewBox="0 0 100 100"
                        preserveAspectRatio="none"
                        aria-hidden="true"
                      >
                        {spatialPoints.map((pt) => {
                          const stroke =
                            pt.severity === "high"
                              ? "#C04A3A"
                              : pt.severity === "medium"
                                ? "#D97757"
                                : "#3A7D63";
                          return (
                            <g key={pt.index}>
                              <rect
                                x={pt.boxLeft * 100}
                                y={pt.boxTop * 100}
                                width={pt.boxWidth * 100}
                                height={pt.boxHeight * 100}
                                fill="rgba(217, 119, 87, 0.08)"
                                stroke={stroke}
                                strokeWidth="0.6"
                                vectorEffect="non-scaling-stroke"
                              />
                            </g>
                          );
                        })}
                      </svg>
                    )}

                    {/* Spatial thermal density overlay for Heatmap view mode */}
                    {viewMode === "heatmap" && (
                      <svg
                        className="overlay-svg"
                        viewBox="0 0 100 100"
                        preserveAspectRatio="none"
                        aria-label="Defect spatial density heatmap overlay"
                      >
                        <defs>
                          <filter
                            id={`blur-${heatmapFilterId}`}
                            x="-30%"
                            y="-30%"
                            width="160%"
                            height="160%"
                          >
                            <feGaussianBlur stdDeviation="3.2" />
                          </filter>
                          <radialGradient id={`hot-${heatmapFilterId}`}>
                            <stop
                              offset="0%"
                              stopColor="#C04A3A"
                              stopOpacity="0.78"
                            />
                            <stop
                              offset="48%"
                              stopColor="#D97757"
                              stopOpacity="0.46"
                            />
                            <stop
                              offset="80%"
                              stopColor="#F5B942"
                              stopOpacity="0.2"
                            />
                            <stop
                              offset="100%"
                              stopColor="#F5B942"
                              stopOpacity="0"
                            />
                          </radialGradient>
                        </defs>
                        <g filter={`url(#blur-${heatmapFilterId})`}>
                          {spatialPoints.map((pt) => {
                            const rx = Math.max(8, pt.boxWidth * 75);
                            const ry = Math.max(8, pt.boxHeight * 75);
                            return (
                              <ellipse
                                key={pt.index}
                                cx={pt.nx * 100}
                                cy={pt.ny * 100}
                                rx={rx}
                                ry={ry}
                                fill={`url(#hot-${heatmapFilterId})`}
                              />
                            );
                          })}
                        </g>
                        {spatialPoints.map((pt) => (
                          <circle
                            key={`ring-${pt.index}`}
                            cx={pt.nx * 100}
                            cy={pt.ny * 100}
                            r="1.4"
                            fill="#FFFFFF"
                            stroke="#C04A3A"
                            strokeWidth="0.45"
                          />
                        ))}
                      </svg>
                    )}
                  </div>

                  <div
                    className="latency-overlay-badge tabular"
                    title="Measured local round-trip duration per processed frame"
                  >
                    {latencyInfo.badgeText}
                  </div>
                </>
              ) : (
                <div className="empty-stage">
                  <div className="swatch-placeholder" aria-hidden="true">
                    <svg
                      width="28"
                      height="28"
                      viewBox="0 0 24 24"
                      fill="none"
                      stroke="currentColor"
                      strokeWidth="1.75"
                      strokeLinecap="round"
                      strokeLinejoin="round"
                    >
                      <rect x="3" y="3" width="18" height="18" rx="3" />
                      <path d="M3 9h18M3 15h18M9 3v18M15 3v18" />
                    </svg>
                  </div>
                  <h3>
                    {busy
                      ? "Inspecting fabric weave…"
                      : "Ready for fabric inspection"}
                  </h3>
                  <p>
                    {busy
                      ? "Running YOLOv8n detection and computing provisional 4-point grading."
                      : "Upload a fabric image or clip on the left to inspect bounding boxes, spatial heatmaps, and the original weave."}
                  </p>
                </div>
              )}
            </div>

            {mediaError && (
              <div
                className="error-callout"
                style={{ margin: "12px 20px 0" }}
                role="alert"
              >
                The annotated media could not be rendered inline.{" "}
                {annotatedMediaUrl && (
                  <a
                    href={annotatedMediaUrl}
                    target="_blank"
                    rel="noreferrer"
                  >
                    Open annotated file directly ↗
                  </a>
                )}
              </div>
            )}

            {/* Interactive Dismissible Defect Pills + Safety Undo */}
            <div className="defect-pills-tray" aria-live="polite">
              {!result ? (
                <span className="pills-placeholder-copy">
                  Detected defect pills will appear here so operators can
                  dismiss false positives live.
                </span>
              ) : recalculated.activeDetections.length === 0 ? (
                <span className="clean-pass-pill">
                  ✓ 0 active defects · Clean pass candidate
                </span>
              ) : (
                <>
                  {visibleActiveDetections.map(({ index, detection }) => {
                    const label = formatDefectLabel(detection.class_name, 1);
                    const confidencePct = Math.round(
                      detection.confidence * 100,
                    );
                    const severity =
                      detection.penalty_points >= 4
                        ? "high"
                        : detection.penalty_points >= 2
                          ? "medium"
                          : "low";
                    return (
                      <span
                        key={index}
                        className={`defect-pill severity-${severity} tabular`}
                      >
                        <span>
                          {label} · {confidencePct}% ·{" "}
                          {detection.penalty_points} pts
                        </span>
                        <button
                          type="button"
                          className="pill-dismiss-btn"
                          onClick={() => dismissDetection(index)}
                          aria-label={`Dismiss false positive ${label} (${confidencePct}%)`}
                          title="Dismiss false positive"
                        >
                          ×
                        </button>
                      </span>
                    );
                  })}

                  {recalculated.activeDetections.length > 24 && (
                    <button
                      type="button"
                      className="undo-link-btn tabular"
                      onClick={() => setShowAllPills((prev) => !prev)}
                    >
                      {showAllPills
                        ? "Show fewer"
                        : `+${recalculated.activeDetections.length - 24} more`}
                    </button>
                  )}
                </>
              )}

              {result && recalculated.dismissedDetections.length > 0 && (
                <span className="dismissed-safety-note tabular">
                  <span>
                    {recalculated.dismissedDetections.length} false positive
                    {recalculated.dismissedDetections.length === 1 ? "" : "s"}{" "}
                    dismissed ·
                  </span>
                  <button
                    type="button"
                    className="undo-link-btn"
                    onClick={undoDismissals}
                  >
                    Undo
                  </button>
                </span>
              )}
            </div>
          </div>
        </section>
      </div>

      {/* Section 03 Inspection summary */}
      <section className="card-panel" aria-labelledby="results-title">
        <div className="card-header">
          <div className="section-heading-group">
            <span className="step-badge">03</span>
            <h2 id="results-title">Inspection summary</h2>
          </div>

          <div className="summary-actions">
            <button
              type="button"
              className={`action-btn ${approved ? "is-verified" : ""}`}
              disabled={!result}
              aria-pressed={approved}
              onClick={toggleApproveGrade}
            >
              {approved ? "Verified by Operator ✓" : "Approve Grade"}
            </button>
            <button
              type="button"
              className="action-btn"
              disabled={!result}
              onClick={exportSummary}
            >
              Export Summary
            </button>
          </div>
        </div>

        <div className="summary-cards-grid">
          {/* Card 1: DEMO GRADE */}
          <div className="metric-card">
            <span className="metric-label">DEMO GRADE</span>
            <span
              className={`grade-pill-large tabular grade-${result ? recalculated.grade : "empty"}`}
            >
              {result ? `Grade ${recalculated.grade}` : "—"}
            </span>
            <div>
              <p className="metric-verdict">
                {result ? recalculated.verdict : "Waiting for sample"}
              </p>
              <p className="metric-subcopy">
                {approved
                  ? "Verified by Operator ✓"
                  : result
                    ? `Illustrative ${result.policy} policy`
                    : "Provisional local demo"}
              </p>
            </div>
          </div>

          {/* Card 2: PENALTY POINTS */}
          <div className="metric-card">
            <span className="metric-label">PENALTY POINTS</span>
            <strong className="points-value tabular">
              {result ? `${recalculated.totalPoints} pts` : "—"}
            </strong>
            <p className="metric-subcopy tabular">
              {result
                ? recalculated.breakdownText
                : "Itemized defect point total appears after analysis"}
            </p>
          </div>

          {/* Card 3: SPATIAL DEFECT MAP */}
          <div className="metric-card">
            <span className="metric-label">SPATIAL DEFECT MAP</span>
            <div className="spatial-map-box">
              <svg
                className="spatial-map-svg"
                viewBox="0 0 160 92"
                role="img"
                aria-label={`2D fabric swatch defect map with ${spatialPoints.length} active defect markers`}
              >
                {/* Swatch grid lines */}
                <line
                  x1="40"
                  y1="0"
                  x2="40"
                  y2="92"
                  stroke="currentColor"
                  strokeOpacity="0.09"
                />
                <line
                  x1="80"
                  y1="0"
                  x2="80"
                  y2="92"
                  stroke="currentColor"
                  strokeOpacity="0.09"
                />
                <line
                  x1="120"
                  y1="0"
                  x2="120"
                  y2="92"
                  stroke="currentColor"
                  strokeOpacity="0.09"
                />
                <line
                  x1="0"
                  y1="30.6"
                  x2="160"
                  y2="30.6"
                  stroke="currentColor"
                  strokeOpacity="0.09"
                />
                <line
                  x1="0"
                  y1="61.3"
                  x2="160"
                  y2="61.3"
                  stroke="currentColor"
                  strokeOpacity="0.09"
                />

                {spatialPoints.map((pt) => {
                  const fill =
                    pt.severity === "high"
                      ? "#C04A3A"
                      : pt.severity === "medium"
                        ? "#D97757"
                        : "#A66E14";
                  return (
                    <g key={pt.index}>
                      <circle
                        cx={pt.nx * 160}
                        cy={pt.ny * 92}
                        r="5.2"
                        fill={fill}
                        stroke="#FFFFFF"
                        strokeWidth="1.5"
                      >
                        <title>
                          {`${pt.label} · (${Math.round(pt.nx * 100)}%, ${Math.round(pt.ny * 100)}%) · ${Math.round(pt.confidence * 100)}%`}
                        </title>
                      </circle>
                    </g>
                  );
                })}
              </svg>
            </div>
            <p className="metric-subcopy tabular">
              {result
                ? `${spatialPoints.length} active marker${spatialPoints.length === 1 ? "" : "s"} plotted on normalized swatch`
                : "Normalized (x, y) defect coordinates"}
            </p>
          </div>

          {/* Card 4: ILLUSTRATIVE GRADE BANDS */}
          <div className="metric-card">
            <span className="metric-label">ILLUSTRATIVE GRADE BANDS</span>
            <div className="grade-bands-list tabular">
              {GRADE_BANDS.map((band) => {
                const isActive =
                  Boolean(result) && recalculated.grade === band.grade;
                return (
                  <div
                    key={band.grade}
                    className={`grade-band-chip ${isActive ? `is-active-${band.grade}` : ""}`}
                    aria-current={isActive ? "true" : undefined}
                  >
                    {band.label}
                  </div>
                );
              })}
            </div>
            <p className="metric-subcopy">
              Weave/crease 1 · Stain/foreign/pattern 2 · Hole/edge 4 pts
            </p>
          </div>
        </div>

        {result && (
          <details className="provenance-drawer">
            <summary>
              Model provenance &amp; demo cautions ({result.counting_basis} ·{" "}
              {result.frames_processed} frame
              {result.frames_processed === 1 ? "" : "s"})
            </summary>
            <div className="provenance-drawer-body">
              <ul className="cautions-list">
                {result.warnings.map((warning) => (
                  <li key={warning}>{warning}</li>
                ))}
              </ul>
              <p className="provenance-mono">
                Analysis {result.analysis_id} · Model SHA-256{" "}
                {result.model_sha256}
              </p>
            </div>
          </details>
        )}
      </section>

      {/* Bottom Session History Strip */}
      <section className="session-strip" aria-label="Recent session checks">
        <div className="session-strip-header">
          <span className="session-strip-title">Recent Session Checks</span>
          <span className="pills-placeholder-copy tabular">
            {sessionChecks.length}{" "}
            {sessionChecks.length === 1 ? "sample" : "samples"} in session
          </span>
        </div>

        {sessionChecks.length === 0 ? (
          <p className="session-empty-copy">
            Analyzed swatches from this session appear here as clickable cards
            (#01, #02…) for instant comparison and recall.
          </p>
        ) : (
          <div className="session-cards-row">
            {sessionChecks.map((item) => {
              const itemSummary = recalculateInspection(
                item.analysis.detections,
                new Set(item.dismissedIndices),
              );
              const badgeNumber = `#${String(item.checkNumber).padStart(2, "0")}`;
              const previewSrc =
                item.thumbnailUrl ||
                (isImageFilename(item.file) ? item.originalUrl : "") ||
                (item.analysis.media_type === "image"
                  ? `${API_BASE}${item.analysis.annotated_url}`
                  : "");
              return (
                <button
                  key={item.id}
                  type="button"
                  className={`session-mini-card ${activeSessionId === item.id ? "is-selected" : ""}`}
                  onClick={() => restoreSessionCheck(item)}
                  aria-label={`Restore check ${badgeNumber}, Grade ${itemSummary.grade}, ${item.fileName}`}
                >
                  <span className="session-mini-thumb" aria-hidden="true">
                    {previewSrc ? (
                      // eslint-disable-next-line @next/next/no-img-element
                      <img src={previewSrc} alt="" />
                    ) : (
                      <span>CLIP</span>
                    )}
                  </span>
                  <span className="session-mini-meta">
                    <span
                      className={`session-grade-badge tabular grade-${itemSummary.grade}`}
                    >
                      {badgeNumber} Grade {itemSummary.grade}
                    </span>
                    <span className="session-mini-name">{item.fileName}</span>
                  </span>
                </button>
              );
            })}
          </div>
        )}
      </section>

      {/* Minimal Footer with Keyboard Shortcuts */}
      <footer className="workspace-footer">
        <span>FabriX-QA · Evidence first, human review always</span>
        <div className="shortcut-hints" aria-label="Keyboard shortcuts">
          <span>
            <kbd>1</kbd> Boxes
          </span>
          <span aria-hidden="true">·</span>
          <span>
            <kbd>2</kbd> Heatmap
          </span>
          <span aria-hidden="true">·</span>
          <span>
            <kbd>3</kbd> Original
          </span>
          <span aria-hidden="true">·</span>
          <span>
            <kbd>Z</kbd> Zoom
          </span>
        </div>
      </footer>
    </main>
  );
}
