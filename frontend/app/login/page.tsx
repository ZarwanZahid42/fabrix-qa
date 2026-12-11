// Upgraded Warm Linen & Terracotta centered Sign-In card (/login) with Email/Employee ID, Shift A/B/C, session persistence, 1-click demo pills, and public Verify Roll Certificate modal.
"use client";

import { useState, type FormEvent } from "react";
import Link from "next/link";
import { useWorkspace } from "../../components/WorkspaceProvider";
import {
  API_BASE,
  FACTORY_SHIFTS,
  type FactoryShift,
  type UserRole,
} from "../../lib/analysis";
import { DEMO_ACCOUNT_PRESETS, useAuth } from "../../lib/auth";

export default function LoginPage() {
  const { login, loginDemoRole } = useAuth();
  const { theme, toggleTheme, backendOnline, setBackendOnline } =
    useWorkspace();

  const [identifier, setIdentifier] = useState<string>("");
  const [password, setPassword] = useState<string>("");
  const [showPassword, setShowPassword] = useState<boolean>(false);
  const [selectedShift, setSelectedShift] = useState<FactoryShift>("Shift A");
  const [rememberShift, setRememberShift] = useState<boolean>(true);

  const [submitting, setSubmitting] = useState<boolean>(false);
  const [activeDemoRole, setActiveDemoRole] = useState<UserRole | null>(null);
  const [errorMessage, setErrorMessage] = useState<string>("");

  async function handleFormSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (submitting) return;
    const trimmedIdentifier = identifier.trim();
    if (!trimmedIdentifier || !password) {
      setErrorMessage("Enter your Email or Employee ID and password.");
      return;
    }

    setSubmitting(true);
    setActiveDemoRole(null);
    setErrorMessage("");
    try {
      await login(trimmedIdentifier, password, {
        shift: selectedShift,
        rememberShift,
      });
      setBackendOnline(true);
    } catch (failure) {
      if (failure instanceof TypeError) {
        setBackendOnline(false);
      }
      setErrorMessage(
        failure instanceof TypeError
          ? `Cannot reach the Edge Node backend at ${API_BASE}. Start the FastAPI server first.`
          : failure instanceof Error
            ? failure.message
            : "Sign-in failed. Check your credentials and try again.",
      );
    } finally {
      setSubmitting(false);
    }
  }

  async function handleQuickDemoLogin(presetRole: UserRole) {
    if (submitting) return;
    const preset = DEMO_ACCOUNT_PRESETS.find(
      (item) => item.role === presetRole,
    );
    if (!preset) return;

    setIdentifier(preset.employeeId);
    setPassword(preset.password);
    setSubmitting(true);
    setActiveDemoRole(preset.role);
    setErrorMessage("");

    try {
      await loginDemoRole(preset.role, {
        shift: selectedShift,
        rememberShift,
      });
      setBackendOnline(true);
    } catch (failure) {
      if (failure instanceof TypeError) {
        setBackendOnline(false);
      }
      setErrorMessage(
        failure instanceof TypeError
          ? `Cannot reach the Edge Node backend at ${API_BASE}. Start the FastAPI server first.`
          : failure instanceof Error
            ? failure.message
            : "Demo sign-in failed.",
      );
    } finally {
      setSubmitting(false);
      setActiveDemoRole(null);
    }
  }

  return (
    <main className="auth-centered-canvas">
      <section className="auth-unified-card" aria-labelledby="login-heading">
        {/* Top Bar inside Card */}
        <div className="auth-card-topbar">
          <div className="brand-group">
            <span className="fx-logo" aria-hidden="true">
              Fx
            </span>
            <span className="brand-titles">
              <span className="brand-name">FabriX-QA</span>
              <span className="brand-subtitle">
                Fabric Intelligence Workspace
              </span>
            </span>
          </div>

          <div className="auth-topbar-right">
            <span
              className={`status-pill ${backendOnline ? "is-online" : "is-offline"}`}
              role="status"
              aria-live="polite"
            >
              <span className="pulse-dot" aria-hidden="true" />
              {backendOnline ? "Edge Node Connected" : "Edge Node Offline"}
            </span>

            <button
              type="button"
              role="switch"
              aria-checked={theme === "dark"}
              aria-label="Toggle light and dark theme"
              className="theme-switch"
              onClick={toggleTheme}
              title={
                theme === "light"
                  ? "Switch to dark mode"
                  : "Switch to light mode"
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
        </div>

        {/* Heading */}
        <div className="auth-heading-block">
          <h1 id="login-heading" className="auth-title">
            Sign in to Production Shift
          </h1>
          <p className="auth-subtitle">
            Authenticate with your factory email or employee badge ID to access
            ASTM D5430-13 inspection, yield analytics, and loom maintenance.
          </p>
        </div>

        {errorMessage && (
          <div className="error-callout" role="alert">
            {errorMessage}
          </div>
        )}

        {/* Login Form */}
        <form
          className="auth-form"
          onSubmit={(event) => void handleFormSubmit(event)}
        >
          <label className="auth-field">
            <span className="auth-field-label">Email or Employee ID</span>
            <input
              type="text"
              className="auth-input"
              placeholder="operator@fabrix.com or OP-101"
              autoComplete="username"
              required
              disabled={submitting}
              value={identifier}
              onChange={(event) => setIdentifier(event.target.value)}
            />
          </label>

          <div className="auth-field">
            <label htmlFor="login-password-input" className="auth-field-label">
              Password
            </label>
            <div className="password-input-wrap">
              <input
                id="login-password-input"
                type={showPassword ? "text" : "password"}
                className="auth-input has-eye-toggle"
                placeholder="Enter your password"
                autoComplete="current-password"
                required
                disabled={submitting}
                value={password}
                onChange={(event) => setPassword(event.target.value)}
              />
              <button
                type="button"
                className="password-eye-btn"
                aria-label={showPassword ? "Hide password" : "Show password"}
                aria-pressed={showPassword}
                onClick={() => setShowPassword((prev) => !prev)}
                tabIndex={0}
              >
                {showPassword ? (
                  <svg
                    width="17"
                    height="17"
                    viewBox="0 0 24 24"
                    fill="none"
                    stroke="currentColor"
                    strokeWidth="2"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    aria-hidden="true"
                  >
                    <path d="M17.94 17.94A10.07 10.07 0 0 1 12 20c-7 0-11-8-11-8a18.45 18.45 0 0 1 5.06-5.94" />
                    <path d="M9.9 4.24A9.12 9.12 0 0 1 12 4c7 0 11 8 11 8a18.5 18.5 0 0 1-2.16 3.19" />
                    <line x1="1" y1="1" x2="23" y2="23" />
                  </svg>
                ) : (
                  <svg
                    width="17"
                    height="17"
                    viewBox="0 0 24 24"
                    fill="none"
                    stroke="currentColor"
                    strokeWidth="2"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    aria-hidden="true"
                  >
                    <path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z" />
                    <circle cx="12" cy="12" r="3" />
                  </svg>
                )}
              </button>
            </div>
          </div>

          {/* Factory Shift 3-Pill Segmented Selector */}
          <div className="auth-field">
            <span className="auth-field-label">Active Production Shift</span>
            <div
              className="shift-segmented"
              role="radiogroup"
              aria-label="Factory Shift"
            >
              {FACTORY_SHIFTS.map((shiftOption) => {
                const isActive = selectedShift === shiftOption;
                return (
                  <button
                    key={shiftOption}
                    type="button"
                    role="radio"
                    aria-checked={isActive}
                    disabled={submitting}
                    className={`shift-pill-btn ${isActive ? "is-active" : ""}`}
                    onClick={() => setSelectedShift(shiftOption)}
                  >
                    {shiftOption}
                  </button>
                );
              })}
            </div>
          </div>

          {/* Session Persistence Checkbox */}
          <label className="shift-remember-row">
            <input
              type="checkbox"
              className="shift-checkbox"
              checked={rememberShift}
              disabled={submitting}
              onChange={(event) => setRememberShift(event.target.checked)}
            />
            <span>Keep me signed in for this shift</span>
          </label>

          <button type="submit" className="analyze-cta" disabled={submitting}>
            {submitting && !activeDemoRole ? (
              <>
                <span className="spinner-ring" aria-hidden="true" />
                <span>Signing in to {selectedShift}…</span>
              </>
            ) : (
              <span>Sign In to Workspace →</span>
            )}
          </button>
        </form>

        {/* Quick Demo Role Access (1-Click Login) */}
        <div
          className="quick-demo-strip"
          aria-label="Quick Demo Role Access"
        >
          <div className="quick-demo-label-row">
            <span className="quick-demo-title">
              Quick Demo Role Access (1-Click)
            </span>
            <span className="quick-demo-shift-tag">{selectedShift}</span>
          </div>
          <div className="quick-demo-pills-row">
            {DEMO_ACCOUNT_PRESETS.map((preset) => {
              const isBusyThis = submitting && activeDemoRole === preset.role;
              return (
                <button
                  key={preset.role}
                  type="button"
                  className={`quick-demo-pill role-${preset.role}`}
                  disabled={submitting}
                  onClick={() => {
                    void handleQuickDemoLogin(preset.role);
                  }}
                >
                  {isBusyThis ? "Signing in…" : preset.buttonLabel}
                </button>
              );
            })}
          </div>
        </div>

        {/* Footer Link: Signup */}
        <div className="auth-card-footer">
          <span>
            New staff member?{" "}
            <Link href="/signup" className="change-sample-link">
              Create account →
            </Link>
          </span>
        </div>
      </section>
    </main>
  );
}
