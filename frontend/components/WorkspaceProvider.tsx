// Root-level workspace context preserving active inspection, loom selection, JWT role state, and Light/Dark theme across tabs.
"use client";

import {
  createContext,
  useContext,
  useEffect,
  useRef,
  useState,
  useSyncExternalStore,
  type Dispatch,
  type MutableRefObject,
  type ReactNode,
  type SetStateAction,
} from "react";
import {
  THEME_STORAGE_KEY,
  canPerformManagerAction,
  checkBackendHealth,
  fetchGoldenBaseline,
  normalizeTheme,
  type Analysis,
  type GoldenBaselineStatus,
  type GradingPreset,
  type LoomId,
  type MediaDimensions,
  type ThemeMode,
  type UserRole,
  type ViewMode,
} from "../lib/analysis";
import { useAuth } from "../lib/auth";

export interface SelectedFrameItem {
  localId: string;
  file: File;
  fileName: string;
  fileSize: number;
  originalUrl: string;
  thumbnailUrl: string | null;
  dimensions: MediaDimensions | null;
}

export interface SessionCheckItem {
  id: string;
  checkNumber: number;
  frames: SelectedFrameItem[];
  labelName: string;
  machineId: LoomId;
  analysis: Analysis;
  gradingPreset: GradingPreset;
  latencyMs: number;
  dismissedIndices: number[];
  approved: boolean;
  approvedByRole: UserRole | null;
  toastClosed: boolean;
}

const THEME_CHANGE_EVENT = "fabrix-theme-change";

function subscribeToThemeStore(callback: () => void): () => void {
  if (typeof window === "undefined") return () => {};
  window.addEventListener("storage", callback);
  window.addEventListener(THEME_CHANGE_EVENT, callback);
  return () => {
    window.removeEventListener("storage", callback);
    window.removeEventListener(THEME_CHANGE_EVENT, callback);
  };
}

function getThemeSnapshot(): ThemeMode {
  if (typeof window === "undefined") return "light";
  try {
    return normalizeTheme(window.localStorage.getItem(THEME_STORAGE_KEY));
  } catch {
    return "light";
  }
}

function getServerThemeSnapshot(): ThemeMode {
  return "light";
}

export interface WorkspaceContextValue {
  role: UserRole;
  isManager: boolean;
  theme: ThemeMode;
  toggleTheme: () => void;
  backendOnline: boolean;
  setBackendOnline: Dispatch<SetStateAction<boolean>>;
  showDemoBanner: boolean;
  setShowDemoBanner: Dispatch<SetStateAction<boolean>>;
  goldenBaseline: GoldenBaselineStatus;
  setGoldenBaseline: Dispatch<SetStateAction<GoldenBaselineStatus>>;
  machineId: LoomId;
  setMachineId: Dispatch<SetStateAction<LoomId>>;
  gradingPreset: GradingPreset;
  setGradingPreset: Dispatch<SetStateAction<GradingPreset>>;
  selectedFrames: SelectedFrameItem[];
  setSelectedFrames: Dispatch<SetStateAction<SelectedFrameItem[]>>;
  activeFrameIndex: number;
  setActiveFrameIndex: Dispatch<SetStateAction<number>>;
  result: Analysis | null;
  setResult: Dispatch<SetStateAction<Analysis | null>>;
  latencyMs: number;
  setLatencyMs: Dispatch<SetStateAction<number>>;
  dismissedIndices: number[];
  setDismissedIndices: Dispatch<SetStateAction<number[]>>;
  approved: boolean;
  setApproved: Dispatch<SetStateAction<boolean>>;
  approvedByRole: UserRole | null;
  setApprovedByRole: Dispatch<SetStateAction<UserRole | null>>;
  toastClosed: boolean;
  setToastClosed: Dispatch<SetStateAction<boolean>>;
  viewMode: ViewMode;
  setViewMode: Dispatch<SetStateAction<ViewMode>>;
  zoomed: boolean;
  setZoomed: Dispatch<SetStateAction<boolean>>;
  analysisStage: 0 | 1 | 2 | 3;
  setAnalysisStage: Dispatch<SetStateAction<0 | 1 | 2 | 3>>;
  failedStage: number | null;
  setFailedStage: Dispatch<SetStateAction<number | null>>;
  error: string;
  setError: Dispatch<SetStateAction<string>>;
  mediaError: boolean;
  setMediaError: Dispatch<SetStateAction<boolean>>;
  showAllPills: boolean;
  setShowAllPills: Dispatch<SetStateAction<boolean>>;
  sessionChecks: SessionCheckItem[];
  setSessionChecks: Dispatch<SetStateAction<SessionCheckItem[]>>;
  activeSessionId: string | null;
  setActiveSessionId: Dispatch<SetStateAction<string | null>>;
  objectUrlsRef: MutableRefObject<Set<string>>;
  nextCheckNumberRef: MutableRefObject<number>;
  localFrameSeqRef: MutableRefObject<number>;
}

const WorkspaceContext = createContext<WorkspaceContextValue | null>(null);

export function WorkspaceProvider({ children }: { children: ReactNode }) {
  const { role, isAuthenticated } = useAuth();
  const isManager = canPerformManagerAction(role);

  const objectUrlsRef = useRef<Set<string>>(new Set());
  const nextCheckNumberRef = useRef<number>(1);
  const localFrameSeqRef = useRef<number>(1);

  const theme = useSyncExternalStore(
    subscribeToThemeStore,
    getThemeSnapshot,
    getServerThemeSnapshot,
  );

  const [backendOnline, setBackendOnline] = useState<boolean>(false);
  const [showDemoBanner, setShowDemoBanner] = useState<boolean>(true);
  const [goldenBaseline, setGoldenBaseline] = useState<GoldenBaselineStatus>({
    configured: false,
  });
  const [machineId, setMachineId] = useState<LoomId>("LOOM-01");
  const [rawGradingPreset, setGradingPreset] =
    useState<GradingPreset>("standard");
  const gradingPreset: GradingPreset = isManager
    ? rawGradingPreset
    : "standard";

  const [selectedFrames, setSelectedFrames] = useState<SelectedFrameItem[]>([]);
  const [activeFrameIndex, setActiveFrameIndex] = useState<number>(0);
  const [result, setResult] = useState<Analysis | null>(null);
  const [latencyMs, setLatencyMs] = useState<number>(0);
  const [dismissedIndices, setDismissedIndices] = useState<number[]>([]);
  const [approved, setApproved] = useState<boolean>(false);
  const [approvedByRole, setApprovedByRole] = useState<UserRole | null>(null);
  const [toastClosed, setToastClosed] = useState<boolean>(false);
  const [viewMode, setViewMode] = useState<ViewMode>("boxes");
  const [zoomed, setZoomed] = useState<boolean>(false);
  const [analysisStage, setAnalysisStage] = useState<0 | 1 | 2 | 3>(0);
  const [failedStage, setFailedStage] = useState<number | null>(null);
  const [error, setError] = useState<string>("");
  const [mediaError, setMediaError] = useState<boolean>(false);
  const [showAllPills, setShowAllPills] = useState<boolean>(false);

  const [sessionChecks, setSessionChecks] = useState<SessionCheckItem[]>([]);
  const [activeSessionId, setActiveSessionId] = useState<string | null>(null);

  useEffect(() => {
    document.documentElement.dataset.theme = theme;
  }, [theme]);

  useEffect(() => {
    const registry = objectUrlsRef.current;
    return () => {
      registry.forEach((url) => URL.revokeObjectURL(url));
      registry.clear();
    };
  }, []);

  useEffect(() => {
    let active = true;
    const poll = async () => {
      const ok = await checkBackendHealth(role);
      if (!active) return;
      setBackendOnline(ok);
      if (ok && isAuthenticated && (role === "operator" || role === "manager")) {
        try {
          const baseline = await fetchGoldenBaseline(role);
          if (active) {
            setGoldenBaseline(baseline);
          }
        } catch {
          // Ignore transient baseline fetch errors during background polling.
        }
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
  }, [role, isAuthenticated]);

  function toggleTheme() {
    const nextTheme: ThemeMode = theme === "light" ? "dark" : "light";
    try {
      window.localStorage.setItem(THEME_STORAGE_KEY, nextTheme);
      window.dispatchEvent(new Event(THEME_CHANGE_EVENT));
    } catch {
      document.documentElement.dataset.theme = nextTheme;
    }
  }

  const value: WorkspaceContextValue = {
    role,
    isManager,
    theme,
    toggleTheme,
    backendOnline,
    setBackendOnline,
    showDemoBanner,
    setShowDemoBanner,
    goldenBaseline,
    setGoldenBaseline,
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
    approved,
    setApproved,
    approvedByRole,
    setApprovedByRole,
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
  };

  return (
    <WorkspaceContext.Provider value={value}>
      {children}
    </WorkspaceContext.Provider>
  );
}

export function useWorkspace(): WorkspaceContextValue {
  const context = useContext(WorkspaceContext);
  if (!context) {
    throw new Error("useWorkspace must be used within a WorkspaceProvider.");
  }
  return context;
}
