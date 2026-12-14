// Shared Warm Linen & Terracotta navigation header for authenticated Manager workspace portals.
"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useAuth } from "../lib/auth";
import { useWorkspace } from "./WorkspaceProvider";

export function WorkspaceHeader() {
  const pathname = usePathname() || "/";
  const { user, shift, logout } = useAuth();
  const { theme, toggleTheme, backendOnline } = useWorkspace();

  const isHistoryRoute = pathname.startsWith("/history");
  const isAnalyticsRoute = pathname.startsWith("/analytics");
  const isInspectRoute =
    !isHistoryRoute &&
    !isAnalyticsRoute &&
    !pathname.startsWith("/login") &&
    !pathname.startsWith("/signup");

  const displayUserName = user?.full_name ?? "QA Manager";

  return (
    <header className="top-header">
      <div className="header-brand-and-nav">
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

        <nav
          className="nav-segmented"
          aria-label="Primary workspace navigation"
        >
          <Link
            href="/"
            className={`nav-tab-link ${isInspectRoute ? "is-active" : ""}`}
            aria-current={isInspectRoute ? "page" : undefined}
          >
            Inspect
          </Link>
          <Link
            href="/history"
            className={`nav-tab-link ${isHistoryRoute ? "is-active" : ""}`}
            aria-current={isHistoryRoute ? "page" : undefined}
          >
            Roll History
          </Link>
          <Link
            href="/analytics"
            className={`nav-tab-link ${isAnalyticsRoute ? "is-active" : ""}`}
            aria-current={isAnalyticsRoute ? "page" : undefined}
          >
            Yield Analytics
          </Link>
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

        <div
          className="user-auth-pill"
          aria-label="Signed-in Manager"
          title={
            user?.employee_id
              ? `${displayUserName} (${user.employee_id}) · Manager · ${shift}`
              : undefined
          }
        >
          <span className="user-role-dot role-manager" aria-hidden="true" />
          <span className="user-auth-label">
            <strong>{displayUserName}</strong>
            <span className="user-auth-sep" aria-hidden="true">
              ·
            </span>
            <span className="user-role-tag role-manager">Manager</span>
            <span className="user-auth-sep" aria-hidden="true">
              ·
            </span>
            <span className="header-shift-tag">{shift}</span>
          </span>
          <button
            type="button"
            className="logout-pill-btn"
            onClick={logout}
            title="Logout"
            aria-label="Logout"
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
              aria-hidden="true"
            >
              <path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4" />
              <polyline points="16 17 21 12 16 7" />
              <line x1="21" y1="12" x2="9" y2="12" />
            </svg>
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
