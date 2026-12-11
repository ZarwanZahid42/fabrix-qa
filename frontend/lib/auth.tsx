// Client JWT authentication context, localStorage/sessionStorage shift store, and 3-role RBAC route guard.
"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useSyncExternalStore,
  type ReactNode,
} from "react";
import { usePathname, useRouter } from "next/navigation";
import {
  AUTH_STORAGE_KEY,
  AuthUnauthorizedError,
  ROLE_STORAGE_KEY,
  canAccessRoute,
  defaultRouteForRole,
  fetchCurrentUserApi,
  loginUserApi,
  parseStoredAuthJson,
  signupUserApi,
  type AuthSession,
  type AuthUser,
  type FactoryShift,
  type UserRole,
} from "./analysis";

const AUTH_CHANGE_EVENT = "fabrix-auth-change";
const ROLE_CHANGE_EVENT = "fabrix-role-change";

export interface DemoAccountPreset {
  role: UserRole;
  employeeId: string;
  label: string;
  buttonLabel: string;
  email: string;
  password: string;
  description: string;
}

export const DEMO_ACCOUNT_PRESETS: ReadonlyArray<DemoAccountPreset> = [
  {
    role: "operator",
    employeeId: "OP-101",
    label: "Operator",
    buttonLabel: "Operator (OP-101)",
    email: "operator@fabrix.com",
    password: "Password123!",
    description: "Inspect rolls & review evidence",
  },
  {
    role: "manager",
    employeeId: "MGR-01",
    label: "Manager",
    buttonLabel: "Manager (MGR-01)",
    email: "manager@fabrix.com",
    password: "Password123!",
    description: "Baselines, analytics & full QA",
  },
  {
    role: "maintenance",
    employeeId: "MNT-04",
    label: "Maintenance",
    buttonLabel: "Maintenance (MNT-04)",
    email: "maintenance@fabrix.com",
    password: "Password123!",
    description: "Loom health & fault resolution",
  },
];

function emptySubscribe(): () => void {
  return () => {};
}

function subscribeToAuthStore(callback: () => void): () => void {
  if (typeof window === "undefined") return () => {};
  window.addEventListener("storage", callback);
  window.addEventListener(AUTH_CHANGE_EVENT, callback);
  return () => {
    window.removeEventListener("storage", callback);
    window.removeEventListener(AUTH_CHANGE_EVENT, callback);
  };
}

function getAuthRawSnapshot(): string | null {
  if (typeof window === "undefined") return null;
  try {
    return (
      window.localStorage.getItem(AUTH_STORAGE_KEY) ??
      window.sessionStorage.getItem(AUTH_STORAGE_KEY)
    );
  } catch {
    return null;
  }
}

function getServerAuthRawSnapshot(): string | null {
  return null;
}

function isUsingSessionStorageOnly(): boolean {
  if (typeof window === "undefined") return false;
  try {
    return (
      window.localStorage.getItem(AUTH_STORAGE_KEY) === null &&
      window.sessionStorage.getItem(AUTH_STORAGE_KEY) !== null
    );
  } catch {
    return false;
  }
}

function persistAuthSession(
  nextSession: AuthSession | null,
  rememberShift = true,
): void {
  if (typeof window === "undefined") return;
  try {
    if (nextSession) {
      const encoded = JSON.stringify(nextSession);
      if (rememberShift) {
        window.localStorage.setItem(AUTH_STORAGE_KEY, encoded);
        window.localStorage.setItem(ROLE_STORAGE_KEY, nextSession.user.role);
        window.sessionStorage.removeItem(AUTH_STORAGE_KEY);
        window.sessionStorage.removeItem(ROLE_STORAGE_KEY);
      } else {
        window.sessionStorage.setItem(AUTH_STORAGE_KEY, encoded);
        window.sessionStorage.setItem(ROLE_STORAGE_KEY, nextSession.user.role);
        window.localStorage.removeItem(AUTH_STORAGE_KEY);
        window.localStorage.removeItem(ROLE_STORAGE_KEY);
      }
    } else {
      window.localStorage.removeItem(AUTH_STORAGE_KEY);
      window.localStorage.removeItem(ROLE_STORAGE_KEY);
      window.sessionStorage.removeItem(AUTH_STORAGE_KEY);
      window.sessionStorage.removeItem(ROLE_STORAGE_KEY);
    }
    window.dispatchEvent(new Event(AUTH_CHANGE_EVENT));
    window.dispatchEvent(new Event(ROLE_CHANGE_EVENT));
  } catch {
    // Ignore storage write blocks in restricted browser contexts.
  }
}

export interface LoginOptions {
  shift?: FactoryShift;
  rememberShift?: boolean;
}

export interface AuthContextValue {
  session: AuthSession | null;
  user: AuthUser | null;
  token: string | null;
  role: UserRole;
  shift: FactoryShift;
  employeeId: string;
  isAuthenticated: boolean;
  isHydrated: boolean;
  login: (
    identifier: string,
    password: string,
    options?: LoginOptions,
  ) => Promise<AuthSession>;
  signup: (input: {
    full_name: string;
    employee_id: string;
    email: string;
    password: string;
    role: UserRole;
    shift: FactoryShift;
  }) => Promise<AuthSession>;
  loginDemoRole: (
    role: UserRole,
    options?: LoginOptions,
  ) => Promise<AuthSession>;
  logout: () => void;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const router = useRouter();
  const pathname = usePathname() || "/";

  const isHydrated = useSyncExternalStore(
    emptySubscribe,
    () => true,
    () => false,
  );
  const rawAuthJson = useSyncExternalStore(
    subscribeToAuthStore,
    getAuthRawSnapshot,
    getServerAuthRawSnapshot,
  );

  const session = useMemo(
    () => parseStoredAuthJson(rawAuthJson),
    [rawAuthJson],
  );
  const user = session?.user ?? null;
  const token = session?.access_token ?? null;
  const role: UserRole = user?.role ?? "operator";
  const shift: FactoryShift = user?.shift ?? "Shift A";
  const employeeId: string = user?.employee_id ?? "OP-101";
  const isAuthenticated = Boolean(session && user && token);

  const isPublicAuthRoute = pathname === "/login" || pathname === "/signup";
  const isLegacyLoginRoute = pathname === "/auth/login";

  // Verify stored JWT against GET /auth/me when online; purge on 401 expiry/tampering.
  useEffect(() => {
    if (!isHydrated || !token) return;
    const controller = new AbortController();

    const verify = async () => {
      try {
        const verified = await fetchCurrentUserApi(token, controller.signal);
        if (
          !user ||
          verified.user.role !== user.role ||
          verified.user.shift !== user.shift ||
          verified.user.employee_id !== user.employee_id ||
          verified.user.full_name !== user.full_name ||
          verified.user.email !== user.email
        ) {
          const keepInLocal = !isUsingSessionStorageOnly();
          persistAuthSession(verified, keepInLocal);
        }
      } catch (failure) {
        if (failure instanceof AuthUnauthorizedError) {
          persistAuthSession(null);
        }
      }
    };

    void verify();
    return () => {
      controller.abort();
    };
  }, [isHydrated, token, user]);

  // Enforce route protection and role-specific home routing.
  useEffect(() => {
    if (!isHydrated) return;

    if (isLegacyLoginRoute) {
      router.replace("/login");
      return;
    }

    if (!isAuthenticated && !isPublicAuthRoute) {
      router.replace("/login");
      return;
    }

    if (isAuthenticated && user) {
      if (isPublicAuthRoute) {
        router.replace(defaultRouteForRole(user.role));
        return;
      }
      if (!canAccessRoute(user.role, pathname)) {
        router.replace(defaultRouteForRole(user.role));
      }
    }
  }, [
    isHydrated,
    isAuthenticated,
    isPublicAuthRoute,
    isLegacyLoginRoute,
    pathname,
    router,
    user,
  ]);

  const login = useCallback(
    async (
      identifier: string,
      password: string,
      options?: LoginOptions,
    ): Promise<AuthSession> => {
      const rememberShift = options?.rememberShift ?? true;
      const selectedShift = options?.shift ?? "Shift A";
      const authenticated = await loginUserApi({
        identifier,
        password,
        shift: selectedShift,
        remember_shift: rememberShift,
      });
      persistAuthSession(authenticated, rememberShift);
      router.replace(defaultRouteForRole(authenticated.user.role));
      return authenticated;
    },
    [router],
  );

  const signup = useCallback(
    async (input: {
      full_name: string;
      employee_id: string;
      email: string;
      password: string;
      role: UserRole;
      shift: FactoryShift;
    }): Promise<AuthSession> => {
      const registered = await signupUserApi(input);
      persistAuthSession(registered, true);
      router.replace(defaultRouteForRole(registered.user.role));
      return registered;
    },
    [router],
  );

  const loginDemoRole = useCallback(
    async (
      demoRole: UserRole,
      options?: LoginOptions,
    ): Promise<AuthSession> => {
      const preset =
        DEMO_ACCOUNT_PRESETS.find((item) => item.role === demoRole) ??
        DEMO_ACCOUNT_PRESETS[0];
      return login(preset.employeeId, preset.password, options);
    },
    [login],
  );

  const logout = useCallback(() => {
    persistAuthSession(null);
    router.replace("/login");
  }, [router]);

  const contextValue = useMemo<AuthContextValue>(
    () => ({
      session,
      user,
      token,
      role,
      shift,
      employeeId,
      isAuthenticated,
      isHydrated,
      login,
      signup,
      loginDemoRole,
      logout,
    }),
    [
      session,
      user,
      token,
      role,
      shift,
      employeeId,
      isAuthenticated,
      isHydrated,
      login,
      signup,
      loginDemoRole,
      logout,
    ],
  );

  return (
    <AuthContext.Provider value={contextValue}>{children}</AuthContext.Provider>
  );
}

export function AuthRouteGate({ children }: { children: ReactNode }) {
  const pathname = usePathname() || "/";
  const { user, isAuthenticated, isHydrated } = useAuth();

  const isPublicAuthRoute = pathname === "/login" || pathname === "/signup";
  const isLegacyLoginRoute = pathname === "/auth/login";

  const blockedProtectedView =
    !isPublicAuthRoute &&
    (!isHydrated ||
      !isAuthenticated ||
      !user ||
      isLegacyLoginRoute ||
      !canAccessRoute(user.role, pathname));

  const redirectingFromAuthPage =
    isHydrated && isAuthenticated && isPublicAuthRoute;

  if (blockedProtectedView || redirectingFromAuthPage) {
    return (
      <main className="auth-gate-screen" aria-live="polite">
        <div className="auth-gate-card">
          <span className="fx-logo" aria-hidden="true">
            Fx
          </span>
          <div className="auth-gate-copy">
            <strong>FabriX-QA Workspace</strong>
            <span>
              {!isHydrated
                ? "Checking authenticated workspace session…"
                : !isAuthenticated
                  ? "Redirecting to sign in…"
                  : "Opening your role workspace…"}
            </span>
          </div>
        </div>
      </main>
    );
  }

  return <>{children}</>;
}

export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error("useAuth must be used within an AuthProvider.");
  }
  return context;
}
