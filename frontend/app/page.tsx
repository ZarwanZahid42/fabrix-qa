// Warm Linen & Terracotta single-page ASTM D5430-13 Inspect workspace backed by persistent WorkspaceProvider across tabs.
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
import { WorkspaceHeader } from "../components/WorkspaceHeader";
import {
  useWorkspace,
  type SelectedFrameItem,
  type SessionCheckItem,
} from "../components/WorkspaceProvider";
import { useAuth } from "../lib/auth";
import {
  API_BASE,
  LOOM_IDS,
  acknowledgeEscalationApi,
  analyzeFile,
  analyzeRollFiles,
  computeSpatialMapPoints,
  decideRollStatusApi,
  formatCleanYieldFrames,
  formatDefectLabel,
  formatDensityAndYield,
  formatEdgeLatency,
  formatFrameLatencyBadge,
  getGradeBandsForPreset,
  recalculateAstmInspection,
  requestRecalculateGrade,
  type Analysis,
  type ApprovalStatus,
  type GradingPreset,
  type MediaDimensions,
} from "../lib/analysis";

const MAX_UPLOAD_BYTES = 25 * 1024 * 1024;
const MAX_ROLL_FRAMES = 24;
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

function isVideoFilename(file: File): boolean {
  return (
    file.type.startsWith("video/") || /\.(mp4|avi|mov|webm)$/i.test(file.name)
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
  const addMoreInputRef = useRef<HTMLInputElement>(null);
  const { shift } = useAuth();

  const {
    setBackendOnline,
    showDemoBanner,
    setShowDemoBanner,
    machineId,
    setMachineId,
    gradingPreset,
    setGradingPreset,
    selectedFrames,
    setSelectedFrames,
    activeFrameIndex,
    setActiveFrameIndex,
    result,
    setResult,
    latencyMs,
    setLatencyMs,
    dismissedIndices,
    setDismissedIndices,
    approvalStatus,
    setApprovalStatus,
    toastClosed,
    setToastClosed,
    viewMode,
    setViewMode,
    zoomed,
    setZoomed,
    analysisStage,
    setAnalysisStage,
    failedStage,
    setFailedStage,
    error,
    setError,
    mediaError,
    setMediaError,
    showAllPills,
    setShowAllPills,
    sessionChecks,
    setSessionChecks,
    activeSessionId,
    setActiveSessionId,
    objectUrlsRef,
    nextCheckNumberRef,
    localFrameSeqRef,
  } = useWorkspace();

  const [isDragging, setIsDragging] = useState<boolean>(false);
  const [acknowledgingAlert, setAcknowledgingAlert] = useState<boolean>(false);
  const [decisionLoading, setDecisionLoading] = useState<boolean>(false);
  const [showExitConfirm, setShowExitConfirm] = useState<boolean>(false);
  const [busy, setBusy] = useState<boolean>(false);
  const activeAnalyzeControllerRef = useRef<AbortController | null>(null);

  // Keyboard shortcuts: 1 Boxes, 2 Heatmap, 3 Preprocessed, 4 Original, Z Zoom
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
        setViewMode("preprocessed");
      } else if (event.key === "4") {
        setViewMode("original");
      } else if (event.key === "z" || event.key === "Z") {
        setZoomed((prev) => !prev);
      }
    }
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [setViewMode, setZoomed]);

  const dismissedSet = useMemo(
    () => new Set<number>(dismissedIndices),
    [dismissedIndices],
  );

  const safeFrameIndex = useMemo(() => {
    const total = Math.max(
      1,
      result?.frames?.length ?? selectedFrames.length,
    );
    return Math.min(Math.max(0, activeFrameIndex), total - 1);
  }, [activeFrameIndex, result, selectedFrames.length]);

  const activeSelectedFrame = selectedFrames[safeFrameIndex] ?? null;
  const activeResultFrame = result?.frames?.[safeFrameIndex] ?? null;

  const frameDimensionsList = useMemo<Array<MediaDimensions | null>>(() => {
    const count = result?.frames?.length ?? selectedFrames.length;
    if (count <= 0) return [];
    const list: Array<MediaDimensions | null> = [];
    for (let idx = 0; idx < count; idx += 1) {
      const localDims = selectedFrames[idx]?.dimensions ?? null;
      const remoteFrame = result?.frames?.[idx];
      if (localDims) {
        list.push(localDims);
      } else if (
        remoteFrame &&
        remoteFrame.image_width &&
        remoteFrame.image_height
      ) {
        list.push({
          width: remoteFrame.image_width,
          height: remoteFrame.image_height,
        });
      } else if (
        idx === 0 &&
        result?.image_width &&
        result?.image_height
      ) {
        list.push({ width: result.image_width, height: result.image_height });
      } else {
        list.push(null);
      }
    }
    return list;
  }, [result, selectedFrames]);

  const primaryWidth =
    frameDimensionsList[0]?.width ?? result?.image_width ?? null;
  const primaryHeight =
    frameDimensionsList[0]?.height ?? result?.image_height ?? null;

  const recalculated = useMemo(
    () =>
      recalculateAstmInspection(result?.detections ?? [], dismissedSet, {
        gradingPreset,
        pixelsPerInch: result?.pixels_per_inch,
        fabricWidthInches: result?.fabric_width_inches,
        inspectedLengthInches: result?.inspected_length_inches,
        imageWidth: primaryWidth,
        imageHeight: primaryHeight,
        framesProcessed:
          result?.frames?.length ?? result?.frames_processed ?? 1,
        frameDimensions:
          result?.media_type === "video" ? undefined : frameDimensionsList,
        mediaType: result?.media_type ?? "image",
      }),
    [
      result,
      dismissedSet,
      gradingPreset,
      primaryWidth,
      primaryHeight,
      frameDimensionsList,
    ],
  );

  const allRollSpatialPoints = useMemo(
    () =>
      result
        ? computeSpatialMapPoints(
            result.detections,
            dismissedSet,
            primaryWidth && primaryHeight
              ? { width: primaryWidth, height: primaryHeight }
              : activeSelectedFrame?.dimensions ?? null,
            result.pixels_per_inch,
            result.media_type === "video" ? undefined : frameDimensionsList,
          )
        : [],
    [
      result,
      dismissedSet,
      primaryWidth,
      primaryHeight,
      activeSelectedFrame,
      frameDimensionsList,
    ],
  );

  const activeFrameSpatialPoints = useMemo(() => {
    if (!result) return [];
    if (result.media_type === "video") return allRollSpatialPoints;
    return allRollSpatialPoints.filter(
      (pt) => pt.frameIndex === safeFrameIndex,
    );
  }, [result, allRollSpatialPoints, safeFrameIndex]);

  const activeFrameDetections = useMemo(() => {
    if (!result) return [];
    if (result.media_type === "video" || (result.frames?.length ?? 1) <= 1) {
      return recalculated.activeDetections;
    }
    return recalculated.activeDetections.filter(
      ({ detection }) => (detection.frame_index ?? 0) === safeFrameIndex,
    );
  }, [result, recalculated.activeDetections, safeFrameIndex]);

  const activeFrameHasDismissed = useMemo(() => {
    if (!result) return false;
    if (result.media_type === "video" || (result.frames?.length ?? 1) <= 1) {
      return recalculated.dismissedDetections.length > 0;
    }
    return recalculated.dismissedDetections.some(
      ({ detection }) => (detection.frame_index ?? 0) === safeFrameIndex,
    );
  }, [result, recalculated.dismissedDetections, safeFrameIndex]);

  const latencyInfo = useMemo(
    () => formatEdgeLatency(latencyMs, result?.frames_processed ?? 1),
    [latencyMs, result],
  );

  const stageLatencyBadgeText = useMemo(() => {
    const totalFrames = Math.max(
      1,
      result?.frames?.length ?? result?.frames_processed ?? 1,
    );
    const frameNumber =
      result?.media_type === "video" ? totalFrames : safeFrameIndex + 1;
    const perFrameMs =
      activeResultFrame && activeResultFrame.latency_ms > 0
        ? activeResultFrame.latency_ms
        : result && result.latency_ms > 0
          ? result.latency_ms / totalFrames
          : latencyInfo.perFrameMs;
    return formatFrameLatencyBadge(perFrameMs, frameNumber, totalFrames);
  }, [result, activeResultFrame, safeFrameIndex, latencyInfo.perFrameMs]);

  const activeGradeBands = useMemo(
    () => getGradeBandsForPreset(gradingPreset),
    [gradingPreset],
  );

  const showEscalationToast = Boolean(
    result && recalculated.shouldShowEscalationToast && !toastClosed,
  );

  const syncSessionItem = useCallback(
    (
      sessionId: string | null,
      patch: Partial<
        Pick<
          SessionCheckItem,
          | "dismissedIndices"
          | "gradingPreset"
          | "approvalStatus"
          | "toastClosed"
          | "frames"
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
    [setSessionChecks],
  );

  const syncBackendRecalculation = useCallback(
    (nextDismissed: number[], nextPreset: GradingPreset) => {
      if (!result) return;
      void requestRecalculateGrade(
        {
          analysisId: result.analysis_id,
          detections: result.detections,
          dismissedIndices: nextDismissed,
          gradingPreset: nextPreset,
          pixelsPerInch: result.pixels_per_inch,
          fabricWidthInches: result.fabric_width_inches,
          inspectedLengthInches: result.inspected_length_inches,
          imageWidth: primaryWidth,
          imageHeight: primaryHeight,
          framesProcessed:
            result.frames?.length ?? result.frames_processed ?? 1,
          frameDimensions:
            result.media_type === "video" ? undefined : frameDimensionsList,
          mediaType: result.media_type,
        },
      ).catch(() => {
        // Local synchronized ASTM engine already updated state immediately.
      });
    },
    [result, primaryWidth, primaryHeight, frameDimensionsList],
  );

  function openFilePicker() {
    if (busy) return;
    fileInputRef.current?.click();
  }

  function openAddMorePicker() {
    if (busy) return;
    addMoreInputRef.current?.click();
  }

  function probeFrameMedia(item: SelectedFrameItem) {
    if (isImageFilename(item.file)) {
      const probe = new window.Image();
      probe.onload = () => {
        const dims = {
          width: probe.naturalWidth,
          height: probe.naturalHeight,
        };
        const thumb = createThumbnailDataUrl(
          probe,
          probe.naturalWidth,
          probe.naturalHeight,
        );
        setSelectedFrames((prev) =>
          prev.map((entry) =>
            entry.localId === item.localId
              ? {
                  ...entry,
                  dimensions: dims,
                  thumbnailUrl: thumb ?? entry.thumbnailUrl,
                }
              : entry,
          ),
        );
      };
      probe.onerror = () => {
        // Keep file selectable so backend validation errors remain testable.
      };
      probe.src = item.originalUrl;
    } else {
      const videoProbe = document.createElement("video");
      videoProbe.preload = "metadata";
      videoProbe.muted = true;
      videoProbe.playsInline = true;
      videoProbe.onloadedmetadata = () => {
        if (videoProbe.videoWidth > 0 && videoProbe.videoHeight > 0) {
          const dims = {
            width: videoProbe.videoWidth,
            height: videoProbe.videoHeight,
          };
          setSelectedFrames((prev) =>
            prev.map((entry) =>
              entry.localId === item.localId
                ? { ...entry, dimensions: dims }
                : entry,
            ),
          );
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
        if (thumb) {
          setSelectedFrames((prev) =>
            prev.map((entry) =>
              entry.localId === item.localId
                ? { ...entry, thumbnailUrl: thumb }
                : entry,
            ),
          );
        }
      };
      videoProbe.src = item.originalUrl;
    }
  }

  function ingestFiles(fileList: FileList | File[] | null, append: boolean) {
    if (!fileList || fileList.length === 0) return;
    const incoming = Array.from(fileList);

    setError("");
    setMediaError(false);
    setFailedStage(null);
    setShowAllPills(false);

    const oversized = incoming.find((f) => f.size > MAX_UPLOAD_BYTES);
    if (oversized) {
      setError(`"${oversized.name}" exceeds the 25 MiB per-file limit.`);
      return;
    }

    const hasVideo = incoming.some((f) => isVideoFilename(f));
    if (hasVideo && (append || incoming.length > 1)) {
      setError(
        "Multi-frame roll batch upload accepts PNG/JPEG images. Upload video clips one at a time.",
      );
      return;
    }

    const existingForMerge =
      append &&
      selectedFrames.length > 0 &&
      selectedFrames.every((f) => isImageFilename(f.file))
        ? selectedFrames
        : [];

    if (existingForMerge.length + incoming.length > MAX_ROLL_FRAMES) {
      setError(`Roll batch supports up to ${MAX_ROLL_FRAMES} images per roll.`);
      return;
    }

    const createdItems: SelectedFrameItem[] = incoming.map((f) => {
      const blobUrl = URL.createObjectURL(f);
      objectUrlsRef.current.add(blobUrl);
      const localId = `frame-${localFrameSeqRef.current}`;
      localFrameSeqRef.current += 1;
      return {
        localId,
        file: f,
        fileName: f.name,
        fileSize: f.size,
        originalUrl: blobUrl,
        thumbnailUrl: null,
        dimensions: null,
      };
    });

    const nextFrames = [...existingForMerge, ...createdItems];
    setSelectedFrames(nextFrames);
    setActiveFrameIndex(existingForMerge.length);
    setResult(null);
    setActiveSessionId(null);
    setAnalysisStage(0);
    setDismissedIndices([]);
    setApprovalStatus("pending");
    setToastClosed(false);

    createdItems.forEach((item) => probeFrameMedia(item));
  }

  function handleDrop(event: DragEvent<HTMLDivElement>) {
    event.preventDefault();
    setIsDragging(false);
    if (busy) return;
    if (event.dataTransfer.files && event.dataTransfer.files.length > 0) {
      ingestFiles(event.dataTransfer.files, false);
    }
  }

  function handleDropzoneKeyDown(event: ReactKeyboardEvent<HTMLDivElement>) {
    if (event.key === "Enter" || event.key === " ") {
      event.preventDefault();
      openFilePicker();
    }
  }

  function handlePresetChange(nextPreset: GradingPreset) {
    setGradingPreset(nextPreset);
    if (result) {
      const nextCalc = recalculateAstmInspection(
        result.detections,
        dismissedSet,
        {
          gradingPreset: nextPreset,
          pixelsPerInch: result.pixels_per_inch,
          fabricWidthInches: result.fabric_width_inches,
          inspectedLengthInches: result.inspected_length_inches,
          imageWidth: primaryWidth,
          imageHeight: primaryHeight,
          framesProcessed:
            result.frames?.length ?? result.frames_processed ?? 1,
          frameDimensions:
            result.media_type === "video" ? undefined : frameDimensionsList,
          mediaType: result.media_type,
        },
      );
      const resetToast = nextCalc.shouldShowEscalationToast ? false : toastClosed;
      const nextStatus: ApprovalStatus =
        nextCalc.grade === "A"
          ? "approved"
          : approvalStatus === "approved"
            ? "pending"
            : approvalStatus;
      setApprovalStatus(nextStatus);
      setToastClosed(resetToast);
      syncSessionItem(activeSessionId, {
        gradingPreset: nextPreset,
        approvalStatus: nextStatus,
        toastClosed: resetToast,
      });
      syncBackendRecalculation(dismissedIndices, nextPreset);
    }
  }

  function removeBatchFrame(localId: string) {
    if (busy) return;
    const removedIdx = selectedFrames.findIndex((f) => f.localId === localId);
    if (removedIdx === -1) return;
    const removedItem = selectedFrames[removedIdx];
    const nextFrames = selectedFrames.filter((f) => f.localId !== localId);

    const stillReferencedInSession = sessionChecks.some((check) =>
      check.frames.some((f) => f.localId === localId),
    );
    if (!stillReferencedInSession) {
      if (removedItem.originalUrl.startsWith("blob:")) {
        URL.revokeObjectURL(removedItem.originalUrl);
        objectUrlsRef.current.delete(removedItem.originalUrl);
      }
      if (
        removedItem.thumbnailUrl &&
        removedItem.thumbnailUrl.startsWith("blob:")
      ) {
        URL.revokeObjectURL(removedItem.thumbnailUrl);
        objectUrlsRef.current.delete(removedItem.thumbnailUrl);
      }
    }

    setSelectedFrames(nextFrames);
    if (nextFrames.length === 0) {
      setActiveFrameIndex(0);
    } else if (activeFrameIndex >= nextFrames.length) {
      setActiveFrameIndex(nextFrames.length - 1);
    } else if (removedIdx < activeFrameIndex) {
      setActiveFrameIndex(Math.max(0, activeFrameIndex - 1));
    }

    if (result) {
      setResult(null);
      setAnalysisStage(0);
      setDismissedIndices([]);
      setApprovalStatus("pending");
      setToastClosed(false);
      setActiveSessionId(null);
    }
    setError("");
    setMediaError(false);
    setFailedStage(null);
  }

  function executeExitInspection() {
    if (activeAnalyzeControllerRef.current) {
      activeAnalyzeControllerRef.current.abort();
      activeAnalyzeControllerRef.current = null;
    }
    setBusy(false);
    setShowExitConfirm(false);
    setSelectedFrames([]);
    setActiveFrameIndex(0);
    setResult(null);
    setLatencyMs(0);
    setDismissedIndices([]);
    setApprovalStatus("pending");
    setToastClosed(false);
    setAnalysisStage(0);
    setFailedStage(null);
    setError("");
    setMediaError(false);
    setShowAllPills(false);
    setActiveSessionId(null);
  }

  function requestExitInspection() {
    if (!busy && !result && selectedFrames.length === 0) return;
    setShowExitConfirm(true);
  }

  async function analyze() {
    if (selectedFrames.length === 0 || busy) return;
    setBusy(true);
    setError("");
    setResult(null);
    setMediaError(false);
    setFailedStage(null);
    setDismissedIndices([]);
    setApprovalStatus("pending");
    setToastClosed(false);
    setShowAllPills(false);
    setAnalysisStage(1);

    let currentStage = 1;
    const stageTimer = window.setTimeout(() => {
      currentStage = 2;
      setAnalysisStage(2);
    }, 320);

    const controller = new AbortController();
    activeAnalyzeControllerRef.current = controller;
    const timeout = window.setTimeout(() => controller.abort(), 180_000);
    const startedAt = performance.now();

    try {
      const isMultiImageRoll =
        selectedFrames.length > 1 &&
        selectedFrames.every((item) => isImageFilename(item.file));

      const analysis: Analysis = isMultiImageRoll
        ? await analyzeRollFiles(
            selectedFrames.map((item) => item.file),
            {
              signal: controller.signal,
              gradingPreset,
              machineId,
            },
          )
        : await analyzeFile(selectedFrames[0].file, {
            signal: controller.signal,
            gradingPreset,
            machineId,
          });

      const elapsed = Math.max(1, Math.round(performance.now() - startedAt));
      window.clearTimeout(stageTimer);
      setAnalysisStage(3);
      setBackendOnline(true);
      setLatencyMs(elapsed);
      setResult(analysis);
      setActiveFrameIndex(0);
      if (viewMode === "preprocessed" && !analysis.preprocessed_image) {
        setViewMode("boxes");
      }

      const checkNumber = nextCheckNumberRef.current;
      nextCheckNumberRef.current += 1;

      const labelName =
        selectedFrames.length > 1
          ? `${analysis.roll_id ?? "Roll"} (${selectedFrames.length} Frames)`
          : selectedFrames[0].fileName;

      const initialStatus: ApprovalStatus =
        analysis.approval_status ??
        (analysis.grade === "A" ? "approved" : "pending");
      setApprovalStatus(initialStatus);

      const entry: SessionCheckItem = {
        id: analysis.analysis_id,
        checkNumber,
        frames: selectedFrames,
        labelName,
        machineId,
        analysis,
        gradingPreset,
        latencyMs: elapsed,
        dismissedIndices: [],
        approvalStatus: initialStatus,
        toastClosed: false,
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
          ? "Request timed out. Try fewer frames or a shorter clip."
          : failure instanceof TypeError
            ? `Cannot reach the backend at ${API_BASE}. Start FastAPI and check CORS/configuration.`
            : failure instanceof Error
              ? failure.message
              : "Could not analyze the selected fabric sample.",
      );
    } finally {
      window.clearTimeout(timeout);
      setBusy(false);
    }
  }

  function dismissDetection(index: number) {
    if (!result) return;
    const nextDismissed = Array.from(new Set([...dismissedIndices, index]));
    const nextCalc = recalculateAstmInspection(
      result.detections,
      new Set(nextDismissed),
      {
        gradingPreset,
        pixelsPerInch: result.pixels_per_inch,
        fabricWidthInches: result.fabric_width_inches,
        inspectedLengthInches: result.inspected_length_inches,
        imageWidth: primaryWidth,
        imageHeight: primaryHeight,
        framesProcessed:
          result.frames?.length ?? result.frames_processed ?? 1,
        frameDimensions:
          result.media_type === "video" ? undefined : frameDimensionsList,
        mediaType: result.media_type,
      },
    );
    const nextToastClosed = nextCalc.shouldShowEscalationToast
      ? toastClosed
      : false;
    const nextStatus: ApprovalStatus =
      nextCalc.grade === "A"
        ? "approved"
        : approvalStatus === "approved"
          ? "pending"
          : approvalStatus;

    setDismissedIndices(nextDismissed);
    setApprovalStatus(nextStatus);
    setToastClosed(nextToastClosed);
    syncSessionItem(activeSessionId, {
      dismissedIndices: nextDismissed,
      approvalStatus: nextStatus,
      toastClosed: nextToastClosed,
    });
    syncBackendRecalculation(nextDismissed, gradingPreset);
  }

  function undoDismissals() {
    if (!result) return;
    const restoredCalc = recalculateAstmInspection(
      result.detections,
      new Set(),
      {
        gradingPreset,
        pixelsPerInch: result.pixels_per_inch,
        fabricWidthInches: result.fabric_width_inches,
        inspectedLengthInches: result.inspected_length_inches,
        imageWidth: primaryWidth,
        imageHeight: primaryHeight,
        framesProcessed:
          result.frames?.length ?? result.frames_processed ?? 1,
        frameDimensions:
          result.media_type === "video" ? undefined : frameDimensionsList,
        mediaType: result.media_type,
      },
    );
    const nextToastClosed = restoredCalc.shouldShowEscalationToast
      ? false
      : toastClosed;
    const nextStatus: ApprovalStatus =
      restoredCalc.grade === "A"
        ? "approved"
        : approvalStatus === "approved"
          ? "pending"
          : approvalStatus;

    setDismissedIndices([]);
    setApprovalStatus(nextStatus);
    setToastClosed(nextToastClosed);
    syncSessionItem(activeSessionId, {
      dismissedIndices: [],
      approvalStatus: nextStatus,
      toastClosed: nextToastClosed,
    });
    syncBackendRecalculation([], gradingPreset);
  }

  async function handleRollDecision(decision: "approved" | "declined") {
    if (!result || decisionLoading) return;
    setDecisionLoading(true);
    setError("");
    try {
      const updated = await decideRollStatusApi(result.analysis_id, decision);
      const nextStatus: ApprovalStatus =
        updated.approval_status ?? decision;
      setApprovalStatus(nextStatus);
      setResult((prev) =>
        prev ? { ...prev, approval_status: nextStatus } : prev,
      );
      syncSessionItem(activeSessionId, {
        approvalStatus: nextStatus,
      });
    } catch (failure) {
      setError(
        failure instanceof Error
          ? failure.message
          : "Could not save roll decision.",
      );
    } finally {
      setDecisionLoading(false);
    }
  }

  async function handleAcknowledgeEscalation() {
    if (!result || acknowledgingAlert) return;
    setAcknowledgingAlert(true);
    try {
      await acknowledgeEscalationApi({
        analysisId: result.analysis_id,
        rollId: result.roll_id,
        pointsPer100SqYds: recalculated.pointsPer100SqYds,
        actionTaken:
          recalculated.isGradeEscalated && recalculated.trackAlignmentWarning
            ? "Acknowledged Grade-C threshold and repeated track alignment warning"
            : recalculated.trackAlignmentWarning
              ? "Acknowledged repeated X-track alignment warning"
              : "Acknowledged Grade-C threshold escalation",
      });
      setToastClosed(true);
      syncSessionItem(activeSessionId, { toastClosed: true });
    } catch (failure) {
      setError(
        failure instanceof Error
          ? failure.message
          : "Could not acknowledge escalation.",
      );
    } finally {
      setAcknowledgingAlert(false);
    }
  }

  function closeToastLocally() {
    setToastClosed(true);
    syncSessionItem(activeSessionId, { toastClosed: true });
  }

  function restoreSessionCheck(item: SessionCheckItem) {
    if (busy) return;
    setError("");
    setMediaError(false);
    setFailedStage(null);
    setShowAllPills(false);

    setSelectedFrames(item.frames);
    setActiveFrameIndex(0);
    setMachineId(item.machineId);
    setResult(item.analysis);
    setGradingPreset(item.gradingPreset);
    setLatencyMs(item.latencyMs);
    setDismissedIndices(item.dismissedIndices);
    setApprovalStatus(item.approvalStatus);
    setToastClosed(item.toastClosed);
    setAnalysisStage(3);
    setActiveSessionId(item.id);
  }

  const frameAnnotatedUrl = result
    ? activeResultFrame
      ? `${API_BASE}${activeResultFrame.annotated_url}`
      : `${API_BASE}${result.annotated_url}`
    : "";
  const frameOriginalUrl =
    activeSelectedFrame?.originalUrl ||
    activeResultFrame?.original_image ||
    frameAnnotatedUrl;
  const framePreprocessedUrl =
    activeResultFrame?.preprocessed_image ||
    result?.preprocessed_image ||
    frameOriginalUrl;

  const activeStageSource =
    viewMode === "preprocessed"
      ? framePreprocessedUrl
      : viewMode === "boxes" &&
          (!activeFrameHasDismissed || !frameOriginalUrl)
        ? frameAnnotatedUrl
        : frameOriginalUrl;

  const renderAsStaticImage = Boolean(
    result &&
      (result.media_type === "image" ||
        (viewMode === "preprocessed" && Boolean(framePreprocessedUrl))),
  );

  const renderCustomImageBoxes = Boolean(
    result &&
      result.media_type === "image" &&
      viewMode === "boxes" &&
      activeFrameHasDismissed &&
      frameOriginalUrl,
  );

  const visibleActiveDetections = showAllPills
    ? activeFrameDetections
    : activeFrameDetections.slice(0, 24);

  const toastHeadline =
    recalculated.isGradeEscalated && recalculated.trackAlignmentWarning
      ? "Grade C Threshold Crossed · Repeated Track Alignment Warning"
      : recalculated.trackAlignmentWarning
        ? "Repeated Track Alignment Warning"
        : "Grade C Threshold Crossed";

  const hasImageBatchSelected =
    selectedFrames.length > 0 &&
    selectedFrames.every((item) => isImageFilename(item.file));
  const activeFrameSummary =
    recalculated.frameSummaries[safeFrameIndex] ?? null;
  const ptsDensityText = Number.isInteger(recalculated.pointsPer100SqYds)
    ? String(recalculated.pointsPer100SqYds)
    : recalculated.pointsPer100SqYds.toFixed(1);

  return (
    <main className="workspace-shell">
      {/* Shared Top Header with Inspect | Roll History | Yield Analytics */}
      <WorkspaceHeader />

      {/* Compact Dismissible Status Banner */}
      {showDemoBanner && (
        <div className="demo-pill-banner" role="note">
          <div className="demo-pill-content">
            <span className="demo-pill-dot" aria-hidden="true" />
            <span>
              <strong>ASTM D5430-13 4-Point Roll Engine</strong> · Active loom:{" "}
              <strong>{machineId}</strong> · <strong>{shift}</strong> · SQLite
              roll persistence active · <strong>Manager</strong>
            </span>
          </div>
          <button
            type="button"
            className="banner-close-btn"
            onClick={() => setShowDemoBanner(false)}
            aria-label="Dismiss status banner"
          >
            ×
          </button>
        </div>
      )}

      {/* Floating Grade-C & Track Alignment Escalation Toast */}
      {showEscalationToast && result && (
        <aside className="escalation-toast" role="alert" aria-live="assertive">
          <span className="toast-icon" aria-hidden="true">
            !
          </span>
          <div className="toast-body">
            <p className="toast-title">{toastHeadline}</p>
            <p className="toast-meta tabular">
              Grade {recalculated.grade} ·{" "}
              {formatDensityAndYield(
                recalculated.pointsPer100SqYds,
                recalculated.cleanYieldPercent,
              )}
              {recalculated.trackAlignmentWarning &&
              recalculated.trackAlignmentMessage
                ? ` — ${recalculated.trackAlignmentMessage}`
                : ""}
            </p>
            <div className="toast-actions">
              <button
                type="button"
                className="toast-ack-btn"
                disabled={acknowledgingAlert}
                onClick={() => {
                  void handleAcknowledgeEscalation();
                }}
              >
                {acknowledgingAlert ? "Acknowledging…" : "Acknowledge"}
              </button>
            </div>
          </div>
          <button
            type="button"
            className="toast-close-btn"
            onClick={closeToastLocally}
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

            <button
              type="button"
              className="action-btn exit-inspection-btn"
              disabled={!busy && !result && selectedFrames.length === 0}
              onClick={requestExitInspection}
              title="Abort or exit the current inspection"
            >
              Exit Inspection
            </button>
          </div>

          <div className="upload-body">
            <input
              ref={fileInputRef}
              className="sr-file-input"
              type="file"
              multiple
              accept="image/*,.png,.jpg,.jpeg,.mp4,.avi,.mov,.webm"
              disabled={busy}
              onChange={(event) => {
                ingestFiles(event.target.files, false);
                event.target.value = "";
              }}
              aria-label="Choose one or multiple fabric images, or a fabric video"
            />

            <input
              ref={addMoreInputRef}
              className="sr-file-input"
              type="file"
              multiple
              accept="image/*,.png,.jpg,.jpeg"
              disabled={busy}
              onChange={(event) => {
                ingestFiles(event.target.files, true);
                event.target.value = "";
              }}
              aria-label="Add more fabric roll frame images"
            />

            <div
              role="button"
              tabIndex={busy ? -1 : 0}
              aria-label="Drop fabric roll images or browse computer"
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
              {activeSelectedFrame ? (
                <div className="dropzone-preview-wrap">
                  <div className="dropzone-thumb-frame">
                    {activeSelectedFrame.thumbnailUrl ? (
                      // Local blob/canvas preview cannot use Next static image optimization.
                      // eslint-disable-next-line @next/next/no-img-element
                      <img
                        src={activeSelectedFrame.thumbnailUrl}
                        alt={`Selected sample preview for ${activeSelectedFrame.fileName}`}
                      />
                    ) : isImageFilename(activeSelectedFrame.file) &&
                      activeSelectedFrame.originalUrl ? (
                      // eslint-disable-next-line @next/next/no-img-element
                      <img
                        src={activeSelectedFrame.originalUrl}
                        alt={`Selected sample preview for ${activeSelectedFrame.fileName}`}
                      />
                    ) : activeSelectedFrame.originalUrl ? (
                      <video
                        src={activeSelectedFrame.originalUrl}
                        muted
                        playsInline
                        preload="metadata"
                        aria-label={`Selected video preview for ${activeSelectedFrame.fileName}`}
                      />
                    ) : (
                      <span className="dropzone-hint">Sample ready</span>
                    )}
                  </div>

                  <div className="dropzone-file-meta tabular">
                    <span
                      className="dropzone-filename"
                      title={activeSelectedFrame.fileName}
                    >
                      {activeSelectedFrame.fileName}
                    </span>
                    <span aria-hidden="true">·</span>
                    <span>
                      {activeSelectedFrame.dimensions
                        ? `${activeSelectedFrame.dimensions.width}×${activeSelectedFrame.dimensions.height}`
                        : formatFileSize(activeSelectedFrame.fileSize)}
                    </span>
                    <button
                      type="button"
                      className="change-sample-link"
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
                    Select 1 or multiple roll images (or video)
                  </span>
                  <span className="dropzone-hint">
                    Drop fabric swatches here or browse · Multiple PNG/JPEG
                    frames or single clip
                  </span>
                </>
              )}
            </div>

            {/* Horizontal Roll Batch Thumbnail Strip */}
            {hasImageBatchSelected && (
              <div
                className="roll-batch-box"
                aria-label="Roll batch frame strip"
              >
                <div className="roll-batch-header">
                  <span className="roll-batch-title tabular">
                    Roll Batch: {selectedFrames.length}{" "}
                    {selectedFrames.length === 1 ? "Frame" : "Frames"} Selected
                  </span>
                  <div className="roll-batch-actions">
                    <button
                      type="button"
                      className="add-more-btn"
                      disabled={busy || selectedFrames.length >= MAX_ROLL_FRAMES}
                      onClick={openAddMorePicker}
                    >
                      + Add more
                    </button>
                  </div>
                </div>

                <div className="roll-batch-strip" role="list">
                  {selectedFrames.map((frameItem, idx) => {
                    const frameSummary =
                      result && recalculated.frameSummaries[idx]
                        ? recalculated.frameSummaries[idx]
                        : null;
                    const frameGrade = frameSummary?.frame_grade ?? null;
                    const isSelected = idx === safeFrameIndex;
                    const thumbSrc =
                      frameItem.thumbnailUrl ||
                      frameItem.originalUrl ||
                      result?.frames?.[idx]?.original_image ||
                      "";
                    return (
                      <div
                        key={frameItem.localId}
                        role="listitem"
                        className={`roll-frame-card ${isSelected ? "is-active" : ""}`}
                      >
                        <button
                          type="button"
                          className="roll-frame-remove-btn"
                          disabled={busy}
                          aria-label={`Remove ${frameItem.fileName} from batch`}
                          title={`Remove ${frameItem.fileName}`}
                          onClick={(event) => {
                            event.stopPropagation();
                            removeBatchFrame(frameItem.localId);
                          }}
                        >
                          <svg
                            width="12"
                            height="12"
                            viewBox="0 0 24 24"
                            fill="none"
                            stroke="currentColor"
                            strokeWidth="2.5"
                            strokeLinecap="round"
                            strokeLinejoin="round"
                            aria-hidden="true"
                          >
                            <line x1="18" y1="6" x2="6" y2="18" />
                            <line x1="6" y1="6" x2="18" y2="18" />
                          </svg>
                        </button>
                        <button
                          type="button"
                          className="roll-frame-select-btn"
                          aria-pressed={isSelected}
                          onClick={() => {
                            setActiveFrameIndex(idx);
                            setMediaError(false);
                          }}
                        >
                          <span className="roll-frame-thumb" aria-hidden="true">
                            {thumbSrc ? (
                              // eslint-disable-next-line @next/next/no-img-element
                              <img src={thumbSrc} alt="" />
                            ) : (
                              <span>F{idx + 1}</span>
                            )}
                          </span>
                          <span
                            className={`roll-frame-badge tabular ${frameGrade ? `grade-${frameGrade}` : "grade-pending"}`}
                          >
                            {frameGrade
                              ? `Frame ${idx + 1} · Grade ${frameGrade}`
                              : `Frame ${idx + 1} · Ready`}
                          </span>
                          <span
                            className="roll-frame-filename"
                            title={frameItem.fileName}
                          >
                            {frameItem.fileName}
                          </span>
                        </button>
                      </div>
                    );
                  })}
                </div>
              </div>
            )}

            {/* Loom Selection, Golden Sample Baseline & Grading Preset Controls */}
            <div className="sample-controls-box">
              <div className="control-row">
                <span className="control-label">Machine / Loom</span>
                <div
                  className="preset-segmented"
                  role="group"
                  aria-label="Machine or Loom"
                >
                  {LOOM_IDS.map((loom) => (
                    <button
                      key={loom}
                      type="button"
                      className={`preset-btn ${machineId === loom ? "is-active" : ""}`}
                      aria-pressed={machineId === loom}
                      disabled={busy}
                      onClick={() => setMachineId(loom)}
                    >
                      {loom}
                    </button>
                  ))}
                </div>
              </div>

              <div className="control-row">
                <span className="control-label">Grading Preset</span>
                <div
                  className="preset-segmented"
                  role="group"
                  aria-label="Grading Preset"
                >
                  <button
                    type="button"
                    className={`preset-btn ${gradingPreset === "standard" ? "is-active" : ""}`}
                    aria-pressed={gradingPreset === "standard"}
                    disabled={busy}
                    onClick={() => handlePresetChange("standard")}
                  >
                    Standard
                  </button>
                  <button
                    type="button"
                    className={`preset-btn ${gradingPreset === "export_strict" ? "is-active" : ""}`}
                    aria-pressed={gradingPreset === "export_strict"}
                    disabled={busy}
                    onClick={() => handlePresetChange("export_strict")}
                  >
                    Export Strict
                  </button>
                </div>
              </div>
            </div>

            <button
              type="button"
              className="analyze-cta tabular"
              disabled={selectedFrames.length === 0 || busy}
              onClick={() => {
                void analyze();
              }}
            >
              {busy ? (
                <>
                  <span className="spinner-ring" aria-hidden="true" />
                  <span>
                    {selectedFrames.length > 1
                      ? `Analyzing Roll (${selectedFrames.length} Images)…`
                      : "Analyzing sample…"}
                  </span>
                </>
              ) : (
                <span>
                  {selectedFrames.length > 1
                    ? `Analyze Roll (${selectedFrames.length} Images) →`
                    : "Analyze sample →"}
                </span>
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
              Up to 25 MiB/file · Roll batch up to {MAX_ROLL_FRAMES} images
              (≤16 MP) · Video ≤30s / 300 frames · Low confidence (25%–45%)
              flagged as Needs Review.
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
                    ["preprocessed", "Preprocessed"],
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
                    {renderAsStaticImage ? (
                      // Dynamic backend/blob/data-URL inspection media is rendered unoptimized at native coordinates.
                      // eslint-disable-next-line @next/next/no-img-element
                      <img
                        src={activeStageSource}
                        alt={
                          viewMode === "preprocessed"
                            ? `OpenCV preprocessed grayscale ROI view for frame ${safeFrameIndex + 1}`
                            : `Inspected fabric frame ${safeFrameIndex + 1}`
                        }
                        onLoad={(event) => {
                          if (
                            activeSelectedFrame &&
                            !activeSelectedFrame.dimensions
                          ) {
                            const nextDims = {
                              width: event.currentTarget.naturalWidth,
                              height: event.currentTarget.naturalHeight,
                            };
                            setSelectedFrames((prev) =>
                              prev.map((item) =>
                                item.localId === activeSelectedFrame.localId
                                  ? { ...item, dimensions: nextDims }
                                  : item,
                              ),
                            );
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
                            activeSelectedFrame &&
                            !activeSelectedFrame.dimensions &&
                            event.currentTarget.videoWidth > 0 &&
                            event.currentTarget.videoHeight > 0
                          ) {
                            const nextDims = {
                              width: event.currentTarget.videoWidth,
                              height: event.currentTarget.videoHeight,
                            };
                            setSelectedFrames((prev) =>
                              prev.map((item) =>
                                item.localId === activeSelectedFrame.localId
                                  ? { ...item, dimensions: nextDims }
                                  : item,
                              ),
                            );
                          }
                        }}
                        onError={() => setMediaError(true)}
                      />
                    )}

                    {/* Dynamic active-only box overlay when operator dismisses false positives on the active image frame */}
                    {renderCustomImageBoxes && (
                      <svg
                        className="overlay-svg"
                        viewBox="0 0 100 100"
                        preserveAspectRatio="none"
                        aria-hidden="true"
                      >
                        {activeFrameSpatialPoints.map((pt) => {
                          const stroke = pt.needsReview
                            ? "#A66E14"
                            : pt.severity === "high"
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
                                strokeDasharray={
                                  pt.needsReview ? "1.6 1" : undefined
                                }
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
                          {activeFrameSpatialPoints.map((pt) => {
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
                        {activeFrameSpatialPoints.map((pt) => (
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
                    title="Measured processing latency for the selected frame"
                  >
                    {stageLatencyBadgeText}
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
                      ? "Inspecting fabric roll frames…"
                      : "Ready for fabric inspection"}
                  </h3>
                  <p>
                    {busy
                      ? "Running OpenCV preprocessing, YOLOv8n detection, and ASTM D5430-13 4-point roll grading."
                      : "Upload one or multiple fabric roll images on the left to inspect bounding boxes, spatial heatmaps, OpenCV preprocessed ROI frames, and the original weave."}
                  </p>
                </div>
              )}
            </div>

            {result &&
              recalculated.totalFrames > 1 &&
              result.media_type === "image" && (
                <div
                  className="frame-nav-bar"
                  role="region"
                  aria-label="Roll frame navigation"
                >
                  <button
                    type="button"
                    className="frame-nav-btn"
                    disabled={safeFrameIndex <= 0}
                    aria-label="Previous frame"
                    onClick={() => {
                      setActiveFrameIndex(Math.max(0, safeFrameIndex - 1));
                      setMediaError(false);
                    }}
                  >
                    <svg
                      width="16"
                      height="16"
                      viewBox="0 0 24 24"
                      fill="none"
                      stroke="currentColor"
                      strokeWidth="2.2"
                      strokeLinecap="round"
                      strokeLinejoin="round"
                      aria-hidden="true"
                    >
                      <polyline points="15 18 9 12 15 6" />
                    </svg>
                    <span>Previous</span>
                  </button>

                  <span className="frame-nav-counter tabular">
                    Frame {safeFrameIndex + 1} of {recalculated.totalFrames}
                  </span>

                  <button
                    type="button"
                    className="frame-nav-btn"
                    disabled={safeFrameIndex >= recalculated.totalFrames - 1}
                    aria-label="Next frame"
                    onClick={() => {
                      setActiveFrameIndex(
                        Math.min(
                          recalculated.totalFrames - 1,
                          safeFrameIndex + 1,
                        ),
                      );
                      setMediaError(false);
                    }}
                  >
                    <span>Next</span>
                    <svg
                      width="16"
                      height="16"
                      viewBox="0 0 24 24"
                      fill="none"
                      stroke="currentColor"
                      strokeWidth="2.2"
                      strokeLinecap="round"
                      strokeLinejoin="round"
                      aria-hidden="true"
                    >
                      <polyline points="9 18 15 12 9 6" />
                    </svg>
                  </button>
                </div>
              )}

            {mediaError && (
              <div
                className="error-callout"
                style={{ margin: "12px 20px 0" }}
                role="alert"
              >
                The annotated media could not be rendered inline.{" "}
                {frameAnnotatedUrl && (
                  <a
                    href={frameAnnotatedUrl}
                    target="_blank"
                    rel="noreferrer"
                  >
                    Open annotated file directly ↗
                  </a>
                )}
              </div>
            )}

            {/* Interactive Dismissible Defect Pills + Frame Context + Safety Undo */}
            <div className="defect-pills-tray" aria-live="polite">
              {!result ? (
                <span className="pills-placeholder-copy">
                  Detected defect pills will appear here so operators can verify
                  low-confidence flags and dismiss false positives per frame.
                </span>
              ) : (
                <>
                  {recalculated.totalFrames > 1 &&
                    result.media_type === "image" &&
                    activeFrameSummary && (
                      <span className="active-frame-context-pill tabular">
                        Frame {safeFrameIndex + 1} · Grade{" "}
                        {activeFrameSummary.frame_grade} ·{" "}
                        {activeFrameSummary.frame_points} pts
                      </span>
                    )}

                  {activeFrameDetections.length === 0 ? (
                    <span className="clean-pass-pill">
                      ✓ 0 active defects on{" "}
                      {recalculated.totalFrames > 1 &&
                      result.media_type === "image"
                        ? `Frame ${safeFrameIndex + 1}`
                        : "sample"}
                    </span>
                  ) : (
                    <>
                      {visibleActiveDetections.map(({ index, detection }) => {
                        const label = formatDefectLabel(
                          detection.class_name,
                          1,
                        );
                        const confidencePct = Math.round(
                          detection.confidence * 100,
                        );
                        const severityClass = detection.needs_review
                          ? "needs-review"
                          : detection.penalty_points >= 4
                            ? "severity-high"
                            : detection.penalty_points >= 2
                              ? "severity-medium"
                              : "severity-low";
                        return (
                          <span
                            key={index}
                            className={`defect-pill ${severityClass} tabular`}
                            title={
                              detection.needs_review
                                ? `${detection.review_reason ?? "Low confidence"} (${detection.penalty_points} ASTM pts, ${detection.max_dimension_inches.toFixed(2)} in)`
                                : `Max dimension: ${detection.max_dimension_inches.toFixed(2)} in · ${detection.penalty_points} ASTM pts`
                            }
                          >
                            <span>
                              {detection.needs_review
                                ? `${label} · ${confidencePct}% · Needs Review`
                                : `${label} · ${confidencePct}% · ${detection.penalty_points} pts`}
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

                      {activeFrameDetections.length > 24 && (
                        <button
                          type="button"
                          className="undo-link-btn tabular"
                          onClick={() => setShowAllPills((prev) => !prev)}
                        >
                          {showAllPills
                            ? "Show fewer"
                            : `+${activeFrameDetections.length - 24} more`}
                        </button>
                      )}
                    </>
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
            {result ? (
              recalculated.grade === "A" ? (
                <span className="approval-status-badge status-approved">
                  ✓ Auto-Approved (Grade A)
                </span>
              ) : (
                <>
                  <span
                    className={`approval-status-badge status-${approvalStatus}`}
                  >
                    {approvalStatus === "approved"
                      ? "✓ Approved"
                      : approvalStatus === "declined"
                        ? "✕ Declined"
                        : "Pending Manager Decision"}
                  </span>
                  <button
                    type="button"
                    className={`action-btn ${approvalStatus === "approved" ? "is-verified" : "is-primary-outline"}`}
                    disabled={decisionLoading || approvalStatus === "approved"}
                    onClick={() => {
                      void handleRollDecision("approved");
                    }}
                  >
                    {decisionLoading && approvalStatus !== "approved"
                      ? "Saving…"
                      : "Approve Roll"}
                  </button>
                  <button
                    type="button"
                    className={`action-btn ${approvalStatus === "declined" ? "is-declined" : "is-decline-outline"}`}
                    disabled={decisionLoading || approvalStatus === "declined"}
                    onClick={() => {
                      void handleRollDecision("declined");
                    }}
                  >
                    {decisionLoading && approvalStatus !== "declined"
                      ? "Saving…"
                      : "Decline Roll"}
                  </button>
                </>
              )
            ) : (
              <span className="approval-status-badge status-pending">
                Awaiting Inspection
              </span>
            )}
          </div>
        </div>

        <div className="summary-cards-grid">
          {/* Card 1: ASTM 4-POINT GRADE */}
          <div className="metric-card">
            <span className="metric-label">ASTM 4-POINT GRADE</span>
            <span
              className={`grade-pill-large tabular grade-${result ? recalculated.grade : "empty"}`}
            >
              {result ? `Grade ${recalculated.grade}` : "—"}
            </span>
            <div>
              <p className="metric-verdict tabular">
                {result
                  ? `${ptsDensityText} pts / 100 sq. yds`
                  : "Waiting for sample"}
              </p>
              <p className="metric-subcopy tabular">
                {result
                  ? `${formatCleanYieldFrames(
                      recalculated.cleanYieldPercent,
                      recalculated.cleanFramesCount,
                      recalculated.totalFrames,
                      Boolean(result.calibration_verified),
                    )} · ${gradingPreset === "export_strict" ? "Export Strict" : "Standard"}`
                  : "Normalized ASTM D5430-13 roll density & clean yield"}
              </p>
            </div>
          </div>

          {/* Card 2: PENALTY POINTS */}
          <div className="metric-card">
            <span className="metric-label">PENALTY POINTS</span>
            <div className="points-headline-row tabular">
              <strong className="points-value">
                {result ? `${recalculated.totalRollPenaltyPoints} pts` : "—"}
              </strong>
              <span className="cap-rule-note">
                {result &&
                recalculated.rawTotalPoints >
                  recalculated.totalRollPenaltyPoints
                  ? `(Max 4/frame · raw ${recalculated.rawTotalPoints} pts)`
                  : "(Max 4/frame)"}
              </span>
            </div>
            <div>
              {result && recalculated.totalFrames > 1 && (
                <p className="per-frame-points-note tabular">
                  {recalculated.perFrameBreakdownText}
                </p>
              )}
              <p className="metric-subcopy tabular">
                {result
                  ? recalculated.breakdownText
                  : "Per-frame capped ASTM penalty points appear after analysis"}
              </p>
            </div>
          </div>

          {/* Card 3: SPATIAL DEFECT MAP */}
          <div className="metric-card">
            <span className="metric-label">SPATIAL DEFECT MAP</span>
            <div className="spatial-map-box">
              <svg
                className="spatial-map-svg"
                viewBox="0 0 160 92"
                role="img"
                aria-label={`2D fabric roll defect map with ${allRollSpatialPoints.length} active defect markers`}
              >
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

                {result &&
                  recalculated.trackAlignmentWarning &&
                  recalculated.alignedTrackX !== null && (
                    <g aria-hidden="true">
                      <rect
                        x={Math.max(0, recalculated.alignedTrackX * 160 - 8)}
                        y="0"
                        width="16"
                        height="92"
                        fill="#F5B942"
                        fillOpacity="0.16"
                      />
                      <line
                        x1={recalculated.alignedTrackX * 160}
                        y1="0"
                        x2={recalculated.alignedTrackX * 160}
                        y2="92"
                        stroke="#A66E14"
                        strokeWidth="1.5"
                        strokeDasharray="3 2"
                      />
                    </g>
                  )}

                {allRollSpatialPoints.map((pt) => {
                  const fill = pt.needsReview
                    ? "#A66E14"
                    : pt.severity === "high"
                      ? "#C04A3A"
                      : pt.severity === "medium"
                        ? "#D97757"
                        : "#3A7D63";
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
                          {`Frame ${pt.frameIndex + 1} · ${pt.label} · (${Math.round(pt.nx * 100)}%, ${Math.round(pt.ny * 100)}%) · ${Math.round(pt.confidence * 100)}%${pt.needsReview ? " · Needs Review" : ""}`}
                        </title>
                      </circle>
                    </g>
                  );
                })}
              </svg>
            </div>
            {result && recalculated.trackAlignmentWarning ? (
              <span
                className="track-warning-pill"
                title={recalculated.trackAlignmentMessage ?? undefined}
              >
                ⚠ Track Alignment
              </span>
            ) : (
              <p className="metric-subcopy tabular">
                {result
                  ? `${allRollSpatialPoints.length} active marker${allRollSpatialPoints.length === 1 ? "" : "s"} plotted across ${recalculated.totalFrames} frame${recalculated.totalFrames === 1 ? "" : "s"}`
                  : "Normalized (x, y) roll defect coordinates"}
              </p>
            )}
          </div>

          {/* Card 4: GRADE BANDS */}
          <div className="metric-card">
            <span className="metric-label">GRADE BANDS</span>
            <div className="grade-bands-list tabular">
              {activeGradeBands.map((band) => {
                const isActive =
                  Boolean(result) && recalculated.grade === band.grade;
                return (
                  <div
                    key={band.grade}
                    className={`grade-band-chip ${isActive ? `is-active-${band.grade}` : ""}`}
                    aria-current={isActive ? "true" : undefined}
                  >
                    <span>{band.label}</span>
                    {isActive && <span aria-hidden="true">●</span>}
                  </div>
                );
              })}
            </div>
            <p className="metric-subcopy">
              {gradingPreset === "export_strict"
                ? "Export Strict · pts / 100 sq. yds"
                : "Standard buyer · pts / 100 sq. yds"}
            </p>
          </div>
        </div>

        {result && (
          <details className="provenance-drawer">
            <summary>
              ASTM D5430-13 calibration &amp; model provenance (
              {recalculated.pixelsPerInch} px/in ·{" "}
              {recalculated.fabricWidthInches} in width ·{" "}
              {result.calibration_verified
                ? "Ruler-calibrated"
                : "Assumed demo calibration"}{" "}
              · {recalculated.totalFrames} frame
              {recalculated.totalFrames === 1 ? "" : "s"})
            </summary>
            <div className="provenance-drawer-body">
              <ul className="cautions-list">
                {result.warnings.map((warning) => (
                  <li key={warning}>{warning}</li>
                ))}
              </ul>
              <p className="provenance-mono">
                {result.roll_id ? `${result.roll_id} · ` : ""}Analysis{" "}
                {result.analysis_id} · Standard {result.grading_standard} ·
                Model SHA-256 {result.model_sha256}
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
            {sessionChecks.length === 1 ? "check" : "checks"} in session
          </span>
        </div>

        {sessionChecks.length === 0 ? (
          <p className="session-empty-copy">
            Analyzed swatches and multi-frame rolls from this session appear
            here as clickable cards (#01, #02…) for instant comparison and
            recall.
          </p>
        ) : (
          <div className="session-cards-row">
            {sessionChecks.map((item) => {
              const itemDims = item.frames.map((f) => f.dimensions);
              const itemSummary = recalculateAstmInspection(
                item.analysis.detections,
                new Set(item.dismissedIndices),
                {
                  gradingPreset: item.gradingPreset,
                  pixelsPerInch: item.analysis.pixels_per_inch,
                  fabricWidthInches: item.analysis.fabric_width_inches,
                  inspectedLengthInches: item.analysis.inspected_length_inches,
                  imageWidth:
                    itemDims[0]?.width ?? item.analysis.image_width,
                  imageHeight:
                    itemDims[0]?.height ?? item.analysis.image_height,
                  framesProcessed:
                    item.analysis.frames?.length ??
                    item.analysis.frames_processed,
                  frameDimensions:
                    item.analysis.media_type === "video"
                      ? undefined
                      : itemDims,
                  mediaType: item.analysis.media_type,
                },
              );
              const badgeNumber = `#${String(item.checkNumber).padStart(2, "0")}`;
              const firstFrame = item.frames[0];
              const previewSrc =
                firstFrame?.thumbnailUrl ||
                (firstFrame && isImageFilename(firstFrame.file)
                  ? firstFrame.originalUrl
                  : "") ||
                (item.analysis.media_type === "image"
                  ? `${API_BASE}${item.analysis.annotated_url}`
                  : "");
              return (
                <button
                  key={item.id}
                  type="button"
                  className={`session-mini-card ${activeSessionId === item.id ? "is-selected" : ""}`}
                  onClick={() => restoreSessionCheck(item)}
                  aria-label={`Restore check ${badgeNumber}, Grade ${itemSummary.grade}, ${item.labelName}`}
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
                    <span className="session-mini-name">{item.labelName}</span>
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
            <kbd>3</kbd> Preprocessed
          </span>
          <span aria-hidden="true">·</span>
          <span>
            <kbd>Z</kbd> Zoom
          </span>
        </div>
      </footer>

      {showExitConfirm && (
        <div
          role="dialog"
          aria-modal="true"
          aria-labelledby="exit-confirm-title"
          className="confirm-modal-backdrop"
          onClick={() => setShowExitConfirm(false)}
        >
          <div
            className="card-panel confirm-modal-card"
            onClick={(event) => event.stopPropagation()}
          >
            <div className="card-header">
              <h2
                id="exit-confirm-title"
                style={{ margin: 0, fontSize: "1.05rem", fontWeight: 700 }}
              >
                Exit Current Inspection?
              </h2>
              <button
                type="button"
                className="modal-icon-close-btn"
                aria-label="Close"
                title="Close"
                onClick={() => setShowExitConfirm(false)}
              >
                <svg
                  width="16"
                  height="16"
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="2.2"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  aria-hidden="true"
                >
                  <line x1="18" y1="6" x2="6" y2="18" />
                  <line x1="6" y1="6" x2="18" y2="18" />
                </svg>
              </button>
            </div>
            <div style={{ padding: "14px 20px 20px" }}>
              <p
                style={{
                  margin: "0 0 18px",
                  fontSize: "0.88rem",
                  color: "var(--text-muted)",
                  lineHeight: 1.5,
                }}
              >
                {busy
                  ? "An inspection is currently running. Exiting will abort the active run and clear temporary frames. Saved roll history will not be deleted."
                  : "Exiting will clear the temporary selected frames and current workspace view. Previously saved roll history will not be deleted."}
              </p>
              <div
                style={{
                  display: "flex",
                  justifyContent: "flex-end",
                  gap: 10,
                }}
              >
                <button
                  type="button"
                  className="action-btn"
                  onClick={() => setShowExitConfirm(false)}
                >
                  Cancel
                </button>
                <button
                  type="button"
                  className="action-btn is-declined"
                  onClick={executeExitInspection}
                >
                  Yes, Exit Inspection
                </button>
              </div>
            </div>
          </div>
        </div>
      )}
    </main>
  );
}
