// Upgraded Warm Linen & Terracotta centered Sign-Up card (/signup) with Employee/Badge ID, 3-level Password Strength Bar, Shift selector, and Dynamic Role Permission Preview Box.
"use client";

import { useMemo, useState, type FormEvent } from "react";
import Link from "next/link";
import { useWorkspace } from "../../components/WorkspaceProvider";
import {
  API_BASE,
  FACTORY_SHIFTS,
  evaluatePasswordStrength,
  formatRoleLabel,
  type FactoryShift,
  type UserRole,
} from "../../lib/analysis";
import { useAuth } from "../../lib/auth";

const ROLE_OPTIONS: ReadonlyArray<{
  role: UserRole;
  title: string;
  badgeHint: string;
}> = [
  { role: "operator", title: "Operator", badgeHint: "e.g. OP-105" },
  { role: "manager", title: "Manager", badgeHint: "e.g. MGR-02" },
  { role: "maintenance", title: "Maintenance", badgeHint: "e.g. MNT-08" },
];

const ROLE_PERMISSION_DESCRIPTIONS: Record<UserRole, string> = {
  operator:
    "Run live/batch fabric inspections, review AI defect boxes, dismiss false positives, and log shift yield.",
  maintenance:
    "Monitor loom health trends, inspect track-alignment warnings, and mark machine faults resolved.",
  manager:
    "Full access to live inspection, Golden Baseline calibration, Export Strict grading, yield analytics, and Grade-C alerts.",
};

export default function SignupPage() {
  const { signup } = useAuth();
  const { theme, toggleTheme, backendOnline, setBackendOnline } =
    useWorkspace();

  const [fullName, setFullName] = useState<string>("");
  const [employeeId, setEmployeeId] = useState<string>("");
  const [email, setEmail] = useState<string>("");
  const [password, setPassword] = useState<string>("");
  const [showPassword, setShowPassword] = useState<boolean>(false);
  const [defaultShift, setDefaultShift] = useState<FactoryShift>("Shift A");
  const [selectedRole, setSelectedRole] = useState<UserRole>("operator");

  const [submitting, setSubmitting] = useState<boolean>(false);
  const [errorMessage, setErrorMessage] = useState<string>("");

  const passwordStrength = useMemo(
    () => evaluatePasswordStrength(password),
    [password],
  );

  const activeBadgePlaceholder =
    ROLE_OPTIONS.find((item) => item.role === selectedRole)?.badgeHint ??
    "e.g. OP-105";

  async function handleSignupSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (submitting) return;

    if (fullName.trim().length < 2) {
      setErrorMessage("Full name must contain at least 2 characters.");
      return;
    }
    if (employeeId.trim().length < 2) {
      setErrorMessage("Enter a valid Employee / Badge ID (e.g. OP-105).");
      return;
    }
    if (password.length < 8) {
      setErrorMessage("Password must contain at least 8 characters.");
      return;
    }

    setSubmitting(true);
    setErrorMessage("");
    try {
      await signup({
        full_name: fullName.trim(),
        employee_id: employeeId.trim().toUpperCase(),
        email: email.trim(),
        password,
        role: selectedRole,
        shift: defaultShift,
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
            : "Could not register account.",
      );
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <main className="auth-centered-canvas">
      <section className="auth-unified-card" aria-labelledby="signup-heading">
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
          <h1 id="signup-heading" className="auth-title">
            Register Factory Staff Account
          </h1>
          <p className="auth-subtitle">
            Provision a badge-linked workspace account with Argon2id security
            and shift-level quality tracking.
          </p>
        </div>

        {errorMessage && (
          <div className="error-callout" role="alert">
            {errorMessage}
          </div>
        )}

        <form
          className="auth-form"
          onSubmit={(event) => void handleSignupSubmit(event)}
        >
          <div className="auth-two-col-row">
            <label className="auth-field">
              <span className="auth-field-label">Full Name</span>
              <input
                type="text"
                className="auth-input"
                placeholder="e.g. Zainab Raza"
                autoComplete="name"
                required
                minLength={2}
                disabled={submitting}
                value={fullName}
                onChange={(event) => setFullName(event.target.value)}
              />
            </label>

            <label className="auth-field">
              <span className="auth-field-label">Employee / Badge ID</span>
              <input
                type="text"
                className="auth-input mono-badge-input"
                placeholder={activeBadgePlaceholder}
                required
                minLength={2}
                maxLength={32}
                disabled={submitting}
                value={employeeId}
                onChange={(event) =>
                  setEmployeeId(event.target.value.toUpperCase())
                }
              />
            </label>
          </div>

          <label className="auth-field">
            <span className="auth-field-label">Work Email</span>
            <input
              type="email"
              className="auth-input"
              placeholder="zainab@fabrix.com"
              autoComplete="email"
              required
              disabled={submitting}
              value={email}
              onChange={(event) => setEmail(event.target.value)}
            />
          </label>

          {/* Password with Show/Hide Eye Toggle + 3-Level Strength Bar */}
          <div className="auth-field">
            <div className="password-label-row">
              <label
                htmlFor="signup-password-input"
                className="auth-field-label"
              >
                Password{" "}
                <span className="auth-hint">(minimum 8 characters)</span>
              </label>
              {passwordStrength.level > 0 && (
                <span
                  className={`pw-strength-label level-${passwordStrength.level}`}
                  aria-live="polite"
                >
                  {passwordStrength.label}
                </span>
              )}
            </div>

            <div className="password-input-wrap">
              <input
                id="signup-password-input"
                type={showPassword ? "text" : "password"}
                className="auth-input has-eye-toggle"
                placeholder="Create a strong password"
                autoComplete="new-password"
                required
                minLength={8}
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

            {/* 3-Level Password Strength Bar: Weak / Fair / Strong */}
            <div
              className="pw-strength-bars"
              role="meter"
              aria-label="Password strength"
              aria-valuemin={0}
              aria-valuemax={3}
              aria-valuenow={passwordStrength.level}
              aria-valuetext={passwordStrength.label}
            >
              {[1, 2, 3].map((barIdx) => {
                const filled = passwordStrength.level >= barIdx;
                return (
                  <span
                    key={barIdx}
                    className={`pw-strength-segment ${filled ? `is-filled level-${passwordStrength.level}` : ""}`}
                  />
                );
              })}
            </div>
          </div>

          {/* Default Shift Selector */}
          <div className="auth-field">
            <span className="auth-field-label">Default Shift</span>
            <div
              className="shift-segmented"
              role="radiogroup"
              aria-label="Default Shift"
            >
              {FACTORY_SHIFTS.map((shiftOption) => {
                const isActive = defaultShift === shiftOption;
                return (
                  <button
                    key={shiftOption}
                    type="button"
                    role="radio"
                    aria-checked={isActive}
                    disabled={submitting}
                    className={`shift-pill-btn ${isActive ? "is-active" : ""}`}
                    onClick={() => setDefaultShift(shiftOption)}
                  >
                    {shiftOption}
                  </button>
                );
              })}
            </div>
          </div>

          {/* Role Selector + Dynamic Role Permission Preview Box */}
          <div className="auth-field">
            <span className="auth-field-label">Role</span>
            <div
              className="shift-segmented"
              role="radiogroup"
              aria-label="Factory Role"
            >
              {ROLE_OPTIONS.map((opt) => {
                const isActive = selectedRole === opt.role;
                return (
                  <button
                    key={opt.role}
                    type="button"
                    role="radio"
                    aria-checked={isActive}
                    disabled={submitting}
                    className={`shift-pill-btn ${isActive ? "is-active" : ""}`}
                    onClick={() => setSelectedRole(opt.role)}
                  >
                    {opt.title}
                  </button>
                );
              })}
            </div>

            {/* Dynamic Role Permission Preview Box */}
            <div
              className="role-permission-preview-box"
              role="status"
              aria-live="polite"
            >
              <span className="role-preview-header">
                <span
                  className={`user-role-dot role-${selectedRole}`}
                  aria-hidden="true"
                />
                <strong>{formatRoleLabel(selectedRole)} Permissions</strong>
              </span>
              <p className="role-preview-copy">
                {ROLE_PERMISSION_DESCRIPTIONS[selectedRole]}
              </p>
            </div>
          </div>

          <button type="submit" className="analyze-cta" disabled={submitting}>
            {submitting ? (
              <>
                <span className="spinner-ring" aria-hidden="true" />
                <span>Creating {formatRoleLabel(selectedRole)} account…</span>
              </>
            ) : (
              <span>Create Account &amp; Enter Workspace →</span>
            )}
          </button>
        </form>

        <div className="auth-card-footer">
          <span>
            Already registered on the floor?{" "}
            <Link href="/login" className="change-sample-link">
              Sign in instead →
            </Link>
          </span>
        </div>
      </section>
    </main>
  );
}
