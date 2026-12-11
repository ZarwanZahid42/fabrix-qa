// Shared Warm Linen & Terracotta role-aware navigation header for Operator, Manager, and Maintenance portals.
"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { defaultRouteForRole, formatRoleLabel } from "../lib/analysis";
import { useAuth } from "../lib/auth";
import { useWorkspace } from "./WorkspaceProvider";

export function WorkspaceHeader() {
  const pathname = usePathname() || "/";
  const { user, role, shift, logout } = useAuth();
  const { theme, toggleTheme, backendOnline } = useWorkspace();

  const isMaintenanceRoute = pathname.startsWith("/maintenance");
  const isHistoryRoute = pathname.startsWith("/history");
  const isAnalyticsRoute = pathname.startsWith("/analytics");
  const isInspectRoute =
    !isMaintenanceRoute &&
    !isHistoryRoute &&
    !isAnalyticsRoute &&
    !pathname.startsWith("/login") &&
    !pathname.startsWith("/signup");

  const canSeeInspect = role === "operator" || role === "manager";
  const canSeeMaintenance = role === "maintenance" || role === "manager";

  const homeHref = defaultRouteForRole(role);
  const displayUserName = user?.full_name ?? "Shift User";
  const roleLabel = formatRoleLabel(role);

  return (
    <header className="top-header">
      <div className="header-brand-and-nav">
        <Link className="brand-group" href={homeHref} aria-label="FabriX-QA home">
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

        {/* Role-Aware Segmented Navigation Bar */}
        <nav
          className="nav-segmented"
          aria-label="Primary workspace navigation"
        >
          {canSeeInspect && (
            <Link
              href="/"
              className={`nav-tab-link ${isInspectRoute ? "is-active" : ""}`}
              aria-current={isInspectRoute ? "page" : undefined}
            >
              Inspect
            </Link>
          )}
          {canSeeInspect && (
            <Link
              href="/history"
              className={`nav-tab-link ${isHistoryRoute ? "is-active" : ""}`}
              aria-current={isHistoryRoute ? "page" : undefined}
            >
              Roll History
            </Link>
          )}
          {canSeeInspect && (
            <Link
              href="/analytics"
              className={`nav-tab-link ${isAnalyticsRoute ? "is-active" : ""}`}
              aria-current={isAnalyticsRoute ? "page" : undefined}
            >
              Yield Analytics
            </Link>
          )}
          {canSeeMaintenance && (
            <Link
              href="/maintenance"
              className={`nav-tab-link ${isMaintenanceRoute ? "is-active" : ""}`}
              aria-current={isMaintenanceRoute ? "page" : undefined}
            >
              Machine Health &amp; Maintenance
            </Link>
          )}
        </nav>
      </div>

      <div className="header-controls">
        <span
          className={`status-pill ${backendOnline ? "is-online" : "is-offline"}`}
          role="status"
          aria-live="polite"
        >
          <span className="pulse-dot" aria-hidden="true" />
          {backendOnline ? "Backend Connected" : "Backend Offline"}
        </span>

        {/* Authenticated User Badge (Name · Role · Shift) + Logout */}
        <div
          className="user-auth-pill"
          aria-label="Signed-in workspace user"
          title={
            user?.employee_id
              ? `${displayUserName} (${user.employee_id}) · ${roleLabel} · ${shift}`
              : undefined
          }
        >
          <span className={`user-role-dot role-${role}`} aria-hidden="true" />
          <span className="user-auth-label">
            <strong>{displayUserName}</strong>
            <span className="user-auth-sep" aria-hidden="true">
              ·
            </span>
            <span className={`user-role-tag role-${role}`}>{roleLabel}</span>
            <span className="user-auth-sep" aria-hidden="true">
              ·
            </span>
            <span className="header-shift-tag">{shift}</span>
          </span>
          <button
            type="button"
            className="logout-pill-btn"
            onClick={logout}
            title="Sign out of FabriX-QA"
          >
            Logout
          </button>
        </div>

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
  );
}
