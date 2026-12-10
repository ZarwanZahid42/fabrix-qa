// Module 7 Machine Health & Maintenance Portal (/maintenance) in Warm Linen & Terracotta theme.
"use client";

import { Fragment, useEffect, useState } from "react";
import Link from "next/link";
import { WorkspaceHeader } from "../../components/WorkspaceHeader";
import { useWorkspace } from "../../components/WorkspaceProvider";
import {
  API_BASE,
  LOOM_IDS,
  fetchMachineHealthSummary,
  fetchMachineReports,
  resolveMachineReportApi,
  type LoomHealthCard,
  type MachineHealthSummary,
  type MachineReportItem,
} from "../../lib/analysis";

type LoomFilter = "ALL" | "LOOM-01" | "LOOM-02" | "LOOM-03";
type StatusFilter = "ALL" | "Open" | "Resolved";

const QUICK_RESOLUTION_PRESETS: ReadonlyArray<string> = [
  "Realigned reed guide and recalibrated warp track tension",
  "Cleaned lubrication seal and wiped oil residue off take-up roller",
  "Replaced worn heald wire / needle guide and ran clean test yard",
];

function formatMaintenanceTimestamp(iso: string): string {
  try {
    const parsed = new Date(iso);
    if (Number.isNaN(parsed.getTime())) return iso;
    return parsed.toLocaleString("en-US", {
      month: "short",
      day: "2-digit",
      year: "numeric",
      hour: "2-digit",
      minute: "2-digit",
    });
  } catch {
    return iso;
  }
}

function loomStatusBadgeClass(status: LoomHealthCard["status"]): string {
  if (status === "Healthy") return "loom-status-pill is-healthy";
  if (status === "Warning") return "loom-status-pill is-warning";
  return "loom-status-pill is-critical";
}

export default function MaintenancePage() {
  const { role, setBackendOnline } = useWorkspace();

  const [summary, setSummary] = useState<MachineHealthSummary | null>(null);
  const [reports, setReports] = useState<MachineReportItem[]>([]);
  const [hasLoaded, setHasLoaded] = useState<boolean>(false);
  const [fetchError, setFetchError] = useState<string>("");

  const [loomFilter, setLoomFilter] = useState<LoomFilter>("ALL");
  const [statusFilter, setStatusFilter] = useState<StatusFilter>("ALL");
  const [refreshTick, setRefreshTick] = useState<number>(0);

  const [resolvingReportId, setResolvingReportId] = useState<number | null>(
    null,
  );
  const [resolutionDraft, setResolutionDraft] = useState<string>("");
  const [savingResolution, setSavingResolution] = useState<boolean>(false);
  const [resolutionError, setResolutionError] = useState<string>("");

  // Load 4 KPI summary + LOOM-01..03 health cards
  useEffect(() => {
    const controller = new AbortController();
    let active = true;

    const loadSummary = async () => {
      try {
        const nextSummary = await fetchMachineHealthSummary(
          role,
          controller.signal,
        );
        if (!active) return;
        setSummary(nextSummary);
        setFetchError("");
        setHasLoaded(true);
        setBackendOnline(true);
      } catch (failure) {
        if (
          !active ||
          (failure instanceof Error && failure.name === "AbortError")
        ) {
          return;
        }
        if (failure instanceof TypeError) {
          setBackendOnline(false);
        }
        setFetchError(
          failure instanceof TypeError
            ? `Cannot reach the backend at ${API_BASE}. Start FastAPI to load loom health & maintenance reports.`
            : failure instanceof Error
              ? failure.message
              : "Could not load machine health summary.",
        );
        setHasLoaded(true);
      }
    };

    void loadSummary();
    return () => {
      active = false;
      controller.abort();
    };
  }, [role, refreshTick, setBackendOnline]);

  // Load filtered machine defect reports
  useEffect(() => {
    const controller = new AbortController();
    let active = true;

    const loadReports = async () => {
      try {
        const nextReports = await fetchMachineReports({
          machineId: loomFilter,
          status: statusFilter,
          role,
          signal: controller.signal,
        });
        if (!active) return;
        setReports(nextReports);
        setBackendOnline(true);
      } catch (failure) {
        if (
          !active ||
          (failure instanceof Error && failure.name === "AbortError")
        ) {
          return;
        }
        if (failure instanceof TypeError) {
          setBackendOnline(false);
        }
      }
    };

    void loadReports();
    return () => {
      active = false;
      controller.abort();
    };
  }, [loomFilter, statusFilter, role, refreshTick, setBackendOnline]);

  function openResolveForm(report: MachineReportItem) {
    setResolvingReportId(report.id);
    setResolutionError("");
    if (report.issue_type === "Track Alignment Drift") {
      setResolutionDraft(QUICK_RESOLUTION_PRESETS[0]);
    } else if (report.issue_type === "Oil Contamination") {
      setResolutionDraft(QUICK_RESOLUTION_PRESETS[1]);
    } else {
      setResolutionDraft(QUICK_RESOLUTION_PRESETS[2]);
    }
  }

  function closeResolveForm() {
    if (savingResolution) return;
    setResolvingReportId(null);
    setResolutionDraft("");
    setResolutionError("");
  }

  async function handleConfirmResolution(reportId: number) {
    if (savingResolution) return;
    const trimmed = resolutionDraft.trim();
    if (trimmed.length < 3) {
      setResolutionError(
        "Enter a maintenance resolution note (at least 3 characters).",
      );
      return;
    }

    setSavingResolution(true);
    setResolutionError("");
    try {
      await resolveMachineReportApi(reportId, trimmed, role);
      setResolvingReportId(null);
      setResolutionDraft("");
      setRefreshTick((prev) => prev + 1);
      setBackendOnline(true);
    } catch (failure) {
      setResolutionError(
        failure instanceof Error
          ? failure.message
          : "Could not mark machine defect report as resolved.",
      );
    } finally {
      setSavingResolution(false);
    }
  }

  const openAlerts = summary?.open_maintenance_alerts ?? 0;
  const looms = summary?.looms ?? [];

  return (
    <main className="workspace-shell">
      <WorkspaceHeader />

      {fetchError && (
        <div className="error-callout" role="alert">
          {fetchError}
        </div>
      )}

      {/* Row 1 — 4 Machine KPI Cards */}
      <section
        className="analytics-kpi-grid"
        aria-label="Weaving loom maintenance key performance indicators"
      >
        {/* KPI 1: Active Looms Monitored */}
        <article className="analytics-kpi-card">
          <span className="metric-label">ACTIVE LOOMS MONITORED</span>
          <div className="kpi-value-row tabular">
            <strong className="kpi-big-value">
              {summary
                ? `${summary.active_looms_monitored} Looms`
                : hasLoaded
                  ? "3 Looms"
                  : "…"}
            </strong>
            <span className="kpi-delta-pill is-sage">LOOM-01..03 online</span>
          </div>
          <p className="kpi-subcopy">
            Continuous ASTM roll &amp; X-track telemetry per weaving machine
          </p>
        </article>

        {/* KPI 2: Open Maintenance Alerts */}
        <article className="analytics-kpi-card">
          <span className="metric-label">OPEN MAINTENANCE ALERTS</span>
          <div className="kpi-value-row tabular">
            <strong
              className={`kpi-big-value ${openAlerts > 0 ? "is-coral" : ""}`}
            >
              {summary
                ? `${openAlerts} ${openAlerts === 1 ? "Alert" : "Alerts"}`
                : hasLoaded
                  ? "0 Alerts"
                  : "…"}
            </strong>
            {summary && (
              <span
                className={`kpi-delta-pill ${openAlerts > 0 ? "is-coral" : "is-sage"}`}
              >
                {openAlerts > 0 ? "Action required" : "All looms clear"}
              </span>
            )}
          </div>
          <p className="kpi-subcopy">
            Auto-generated from Grade-C rolls, X-track drift &amp; recurring
            defects
          </p>
        </article>

        {/* KPI 3: Most Frequent Fault */}
        <article className="analytics-kpi-card">
          <span className="metric-label">MOST FREQUENT FAULT</span>
          <div className="kpi-value-row tabular">
            <strong className="kpi-fault-value">
              {summary
                ? summary.most_frequent_fault
                : hasLoaded
                  ? "No Faults Logged"
                  : "…"}
            </strong>
            {summary && summary.most_frequent_fault_count > 0 && (
              <span className="kpi-delta-pill is-amber">
                {summary.most_frequent_fault_count}× logged
              </span>
            )}
          </div>
          <p className="kpi-subcopy">
            Primary mechanical root-cause pattern across inspected rolls
          </p>
        </article>

        {/* KPI 4: Resolved Issues */}
        <article className="analytics-kpi-card">
          <span className="metric-label">RESOLVED ISSUES</span>
          <div className="kpi-value-row tabular">
            <strong className="kpi-big-value">
              {summary
                ? `${summary.resolved_issues_count} Resolved`
                : hasLoaded
                  ? "0 Resolved"
                  : "…"}
            </strong>
            <span className="kpi-delta-pill is-sage">SQLite audit log</span>
          </div>
          <p className="kpi-subcopy">
            Closed maintenance tickets with technician sign-off notes
          </p>
        </article>
      </section>

      {/* Row 2 — Machine Health Status Cards (LOOM-01, LOOM-02, LOOM-03) */}
      <section className="card-panel" aria-labelledby="loom-health-heading">
        <div className="card-header">
          <div className="section-heading-group">
            <span className="step-badge">M7</span>
            <h2 id="loom-health-heading">
              MACHINE HEALTH STATUS (LOOM-01 · LOOM-02 · LOOM-03)
            </h2>
          </div>
          {loomFilter !== "ALL" && (
            <button
              type="button"
              className="undo-link-btn"
              onClick={() => setLoomFilter("ALL")}
            >
              Show all looms
            </button>
          )}
        </div>

        <div className="loom-health-grid">
          {(looms.length > 0
            ? looms
            : LOOM_IDS.map((id) => ({
                machine_id: id,
                status: "Healthy" as const,
                open_reports_count: 0,
                total_rolls_inspected: 0,
                average_clean_yield_percent: 100,
                recurring_track_warning: false,
                latest_x_track_percent: null,
              }))
          ).map((loom) => {
            const isSelected = loomFilter === loom.machine_id;
            const yieldColor =
              loom.average_clean_yield_percent >= 85
                ? "#3A7D63"
                : loom.average_clean_yield_percent >= 70
                  ? "#D99B26"
                  : "#C04A3A";

            return (
              <article
                key={loom.machine_id}
                className={`loom-status-card ${isSelected ? "is-selected" : ""}`}
              >
                <div className="loom-card-top">
                  <div>
                    <span className="loom-code-title">{loom.machine_id}</span>
                    <span className="loom-sublabel">
                      Weaving Line · Optical Inspection Rig
                    </span>
                  </div>
                  <span className={loomStatusBadgeClass(loom.status)}>
                    {loom.status}
                  </span>
                </div>

                <div className="loom-metrics-row tabular">
                  <div className="loom-metric-box">
                    <span className="loom-metric-label">Rolls Inspected</span>
                    <strong className="loom-metric-val">
                      {loom.total_rolls_inspected}
                    </strong>
                  </div>
                  <div className="loom-metric-box">
                    <span className="loom-metric-label">Average Yield</span>
                    <strong className="loom-metric-val">
                      {loom.average_clean_yield_percent.toFixed(1)}%
                    </strong>
                  </div>
                  <div className="loom-metric-box">
                    <span className="loom-metric-label">Open Faults</span>
                    <strong className="loom-metric-val">
                      {loom.open_reports_count}
                    </strong>
                  </div>
                </div>

                <div className="loom-yield-track" aria-hidden="true">
                  <div
                    className="loom-yield-fill"
                    style={{
                      width: `${Math.min(100, Math.max(0, loom.average_clean_yield_percent))}%`,
                      backgroundColor: yieldColor,
                    }}
                  />
                </div>

                <div className="loom-card-footer">
                  {loom.recurring_track_warning ? (
                    <span className="track-warning-pill">
                      ⚠ Recurring X-Track Drift
                      {loom.latest_x_track_percent !== null
                        ? ` (${loom.latest_x_track_percent.toFixed(1)}%)`
                        : ""}
                    </span>
                  ) : (
                    <span className="loom-nominal-tag">
                      ✓ Warp &amp; Weft Track Nominal
                    </span>
                  )}

                  <button
                    type="button"
                    className="change-sample-link"
                    onClick={() =>
                      setLoomFilter((prev) =>
                        prev === loom.machine_id
                          ? "ALL"
                          : (loom.machine_id as LoomFilter),
                      )
                    }
                  >
                    {isSelected ? "Showing reports ✓" : "Filter reports →"}
                  </button>
                </div>
              </article>
            );
          })}
        </div>
      </section>

      {/* Row 3 — Machine Defect Reports Table */}
      <section className="card-panel" aria-labelledby="machine-reports-heading">
        <div className="card-header">
          <div className="section-heading-group">
            <span className="step-badge">LOG</span>
            <h2 id="machine-reports-heading">MACHINE DEFECT REPORTS</h2>
          </div>

          <div className="logs-toolbar">
            <div
              className="mode-pill-group"
              role="group"
              aria-label="Filter reports by loom"
            >
              {(["ALL", ...LOOM_IDS] as const).map((loomOpt) => (
                <button
                  key={loomOpt}
                  type="button"
                  className={`mode-pill ${loomFilter === loomOpt ? "is-active" : ""}`}
                  aria-pressed={loomFilter === loomOpt}
                  onClick={() => setLoomFilter(loomOpt)}
                >
                  {loomOpt === "ALL" ? "All Looms" : loomOpt}
                </button>
              ))}
            </div>

            <div
              className="mode-pill-group"
              role="group"
              aria-label="Filter reports by status"
            >
              {(
                [
                  ["ALL", "All Status"],
                  ["Open", "Open"],
                  ["Resolved", "Resolved"],
                ] as const
              ).map(([stKey, stLabel]) => (
                <button
                  key={stKey}
                  type="button"
                  className={`mode-pill ${statusFilter === stKey ? "is-active" : ""}`}
                  aria-pressed={statusFilter === stKey}
                  onClick={() => setStatusFilter(stKey)}
                >
                  {stLabel}
                </button>
              ))}
            </div>

            <button
              type="button"
              className="action-btn"
              onClick={() => setRefreshTick((prev) => prev + 1)}
              title="Refresh machine defect reports"
            >
              Refresh
            </button>
          </div>
        </div>

        <div className="logs-table-wrap">
          {reports.length === 0 ? (
            <div className="empty-table-state">
              {hasLoaded ? (
                <>
                  No machine defect reports match your current filter.{" "}
                  {(loomFilter !== "ALL" || statusFilter !== "ALL") && (
                    <button
                      type="button"
                      className="undo-link-btn"
                      onClick={() => {
                        setLoomFilter("ALL");
                        setStatusFilter("ALL");
                      }}
                    >
                      Reset filters
                    </button>
                  )}
                </>
              ) : (
                "Loading persisted machine defect reports…"
              )}
            </div>
          ) : (
            <table className="roll-logs-table tabular">
              <thead>
                <tr>
                  <th scope="col">Report ID</th>
                  <th scope="col">Machine</th>
                  <th scope="col">Linked Roll</th>
                  <th scope="col">Issue Type</th>
                  <th scope="col">Severity</th>
                  <th scope="col">Status</th>
                  <th scope="col">Timestamp</th>
                  <th scope="col">Action</th>
                </tr>
              </thead>
              <tbody>
                {reports.map((report) => {
                  const isEditingThis = resolvingReportId === report.id;
                  return (
                    <Fragment key={report.id}>
                      <tr>
                        <td>
                          <span className="roll-id-mono">
                            {report.report_code}
                          </span>
                        </td>
                        <td>
                          <span className="preset-tag">
                            {report.machine_id}
                          </span>
                        </td>
                        <td>
                          <span className="roll-id-mono">
                            {report.roll_code}
                          </span>
                        </td>
                        <td>
                          <div className="issue-type-cell">
                            <strong>{report.issue_type}</strong>
                            <span className="issue-submeta">
                              {report.defect_count}{" "}
                              {report.defect_count === 1 ? "defect" : "defects"}
                              {report.x_track_percent !== null
                                ? ` · X-track ${report.x_track_percent.toFixed(1)}%`
                                : ""}
                            </span>
                          </div>
                        </td>
                        <td>
                          <span
                            className={`severity-pill ${report.severity === "Critical" ? "is-critical" : "is-warning"}`}
                          >
                            {report.severity}
                          </span>
                        </td>
                        <td>
                          <span
                            className={`report-status-pill ${report.status === "Resolved" ? "is-resolved" : "is-open"}`}
                          >
                            {report.status}
                          </span>
                        </td>
                        <td>{formatMaintenanceTimestamp(report.created_at)}</td>
                        <td>
                          {report.status === "Open" ? (
                            <button
                              type="button"
                              className="cert-download-btn"
                              disabled={savingResolution}
                              onClick={() =>
                                isEditingThis
                                  ? closeResolveForm()
                                  : openResolveForm(report)
                              }
                            >
                              {isEditingThis ? "Cancel" : "Mark Resolved"}
                            </button>
                          ) : (
                            <div
                              className="resolved-audit-meta"
                              title={report.resolution_note ?? undefined}
                            >
                              <span className="resolved-check">
                                Resolved ✓
                              </span>
                              {report.resolved_by && (
                                <span className="resolved-by-name">
                                  by {report.resolved_by}
                                </span>
                              )}
                            </div>
                          )}
                        </td>
                      </tr>

                      {report.status === "Resolved" &&
                        report.resolution_note && (
                          <tr className="resolved-note-subrow">
                            <td colSpan={8}>
                              <div className="resolved-note-banner">
                                <strong>Resolution Note:</strong>{" "}
                                {report.resolution_note}
                                {report.resolved_at
                                  ? ` (${formatMaintenanceTimestamp(report.resolved_at)})`
                                  : ""}
                              </div>
                            </td>
                          </tr>
                        )}

                      {isEditingThis && report.status === "Open" && (
                        <tr className="resolve-drawer-row">
                          <td colSpan={8}>
                            <div className="resolve-drawer-box">
                              <div className="resolve-drawer-header">
                                <strong>
                                  Resolve {report.report_code} on{" "}
                                  {report.machine_id} ({report.issue_type})
                                </strong>
                                <div className="resolve-preset-chips">
                                  {QUICK_RESOLUTION_PRESETS.map((preset) => (
                                    <button
                                      key={preset}
                                      type="button"
                                      className="resolve-chip-btn"
                                      disabled={savingResolution}
                                      onClick={() => setResolutionDraft(preset)}
                                    >
                                      {preset}
                                    </button>
                                  ))}
                                </div>
                              </div>

                              {resolutionError && (
                                <div className="error-callout" role="alert">
                                  {resolutionError}
                                </div>
                              )}

                              <div className="resolve-input-row">
                                <input
                                  type="text"
                                  className="auth-input"
                                  placeholder="Describe mechanical calibration or cleaning action taken…"
                                  aria-label={`Resolution note for ${report.report_code}`}
                                  value={resolutionDraft}
                                  disabled={savingResolution}
                                  onChange={(e) =>
                                    setResolutionDraft(e.target.value)
                                  }
                                />
                                <button
                                  type="button"
                                  className="resolve-confirm-btn"
                                  disabled={savingResolution}
                                  onClick={() => {
                                    void handleConfirmResolution(report.id);
                                  }}
                                >
                                  {savingResolution
                                    ? "Saving…"
                                    : "Confirm Resolved ✓"}
                                </button>
                                <button
                                  type="button"
                                  className="action-btn"
                                  disabled={savingResolution}
                                  onClick={closeResolveForm}
                                >
                                  Cancel
                                </button>
                              </div>
                            </div>
                          </td>
                        </tr>
                      )}
                    </Fragment>
                  );
                })}
              </tbody>
            </table>
          )}
        </div>
      </section>

      <footer className="workspace-footer">
        <span>
          FabriX-QA · Module 7 Machine Health &amp; Loom Maintenance Portal
        </span>
        {role === "manager" ? (
          <Link href="/" className="change-sample-link">
            ← Return to Active Inspection Workspace
          </Link>
        ) : (
          <span>Authenticated Maintenance Engineering View</span>
        )}
      </footer>
    </main>
  );
}
