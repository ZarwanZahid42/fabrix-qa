// Persistent Roll Inspection History Portal (/history) in Warm Linen & Terracotta theme.
"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { WorkspaceHeader } from "../../components/WorkspaceHeader";
import { useWorkspace } from "../../components/WorkspaceProvider";
import {
  API_BASE,
  decideRollStatusApi,
  fetchRollHistory,
  fetchRollHistoryDetail,
  formatDefectLabel,
  type ApprovalStatus,
  type Grade,
  type RollHistoryDetail,
  type RollHistoryItem,
  type RollHistoryListResponse,
} from "../../lib/analysis";

type GradeFilter = "ALL" | Grade;
type SortOrder = "newest" | "oldest";

function formatHistoryTimestamp(iso: string): string {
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

export default function RollHistoryPage() {
  const { setBackendOnline } = useWorkspace();

  const [historyData, setHistoryData] =
    useState<RollHistoryListResponse | null>(null);
  const [hasLoaded, setHasLoaded] = useState<boolean>(false);
  const [fetchError, setFetchError] = useState<string>("");

  const [gradeFilter, setGradeFilter] = useState<GradeFilter>("ALL");
  const [searchQuery, setSearchQuery] = useState<string>("");
  const [sortOrder, setSortOrder] = useState<SortOrder>("newest");
  const [page, setPage] = useState<number>(1);
  const [refreshTick, setRefreshTick] = useState<number>(0);

  const [selectedDetail, setSelectedDetail] =
    useState<RollHistoryDetail | null>(null);
  const [detailLoading, setDetailLoading] = useState<boolean>(false);
  const [decisionBusyId, setDecisionBusyId] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string>("");

  useEffect(() => {
    if (!selectedDetail) return;
    function onKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") {
        setSelectedDetail(null);
      }
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [selectedDetail]);

  useEffect(() => {
    const controller = new AbortController();
    let active = true;

    const loadHistory = async () => {
      try {
        const res = await fetchRollHistory({
          grade: gradeFilter,
          search: searchQuery,
          sort: sortOrder,
          page,
          pageSize: 15,
          signal: controller.signal,
        });
        if (!active) return;
        setHistoryData(res);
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
            ? `Cannot reach the backend at ${API_BASE}. Start FastAPI to load roll history.`
            : failure instanceof Error
              ? failure.message
              : "Could not load roll history.",
        );
        setHasLoaded(true);
      }
    };

    void loadHistory();
    return () => {
      active = false;
      controller.abort();
    };
  }, [gradeFilter, searchQuery, sortOrder, page, refreshTick, setBackendOnline]);

  async function handleOpenDetails(item: RollHistoryItem) {
    setDetailLoading(true);
    setActionError("");
    try {
      const detail = await fetchRollHistoryDetail(item.analysis_id);
      setSelectedDetail(detail);
    } catch (failure) {
      setActionError(
        failure instanceof Error
          ? failure.message
          : "Could not load roll inspection details.",
      );
    } finally {
      setDetailLoading(false);
    }
  }

  function resolveApprovalStatus(item: RollHistoryItem): ApprovalStatus {
    if (
      item.approval_status === "approved" ||
      item.approval_status === "declined" ||
      item.approval_status === "pending"
    ) {
      return item.approval_status;
    }
    return item.grade === "A" ? "approved" : "pending";
  }

  async function handleHistoryDecision(
    item: RollHistoryItem,
    decision: "approved" | "declined",
  ) {
    if (decisionBusyId) return;
    setDecisionBusyId(item.analysis_id);
    setActionError("");
    try {
      const updated = await decideRollStatusApi(item.analysis_id, decision);
      setHistoryData((prev) =>
        prev
          ? {
              ...prev,
              items: prev.items.map((row) =>
                row.analysis_id === item.analysis_id
                  ? { ...row, ...updated }
                  : row,
              ),
            }
          : prev,
      );
      setSelectedDetail((prev) =>
        prev && prev.analysis_id === item.analysis_id
          ? { ...prev, ...updated }
          : prev,
      );
    } catch (failure) {
      setActionError(
        failure instanceof Error
          ? failure.message
          : "Could not save roll decision.",
      );
    } finally {
      setDecisionBusyId(null);
    }
  }

  const summary = historyData?.summary;
  const items = historyData?.items ?? [];

  return (
    <main className="workspace-shell">
      <WorkspaceHeader />

      {/* Page Intro */}
      <section className="card-panel" style={{ marginBottom: 18 }}>
        <div className="card-header" style={{ flexWrap: "wrap", gap: 12 }}>
          <div>
            <h1 style={{ fontSize: "1.28rem", fontWeight: 700, margin: 0 }}>
              Roll Inspection History
            </h1>
            <p
              style={{
                margin: "4px 0 0",
                fontSize: "0.86rem",
                color: "var(--text-muted)",
              }}
            >
              Persistent ASTM D5430-13 roll ledger synced with live false-positive
              recalculation.
            </p>
          </div>
          <div style={{ display: "flex", gap: 10, alignItems: "center" }}>
            <button
              type="button"
              className="action-btn"
              onClick={() => setRefreshTick((t) => t + 1)}
            >
              Refresh
            </button>
            <Link href="/" className="action-btn">
              + New Inspection
            </Link>
          </div>
        </div>

        {/* Summary KPI Strip */}
        <div
          style={{
            display: "grid",
            gridTemplateColumns: "repeat(auto-fit, minmax(170px, 1fr))",
            gap: 12,
            marginTop: 14,
          }}
        >
          <div className="metric-card">
            <span className="metric-label">TOTAL INSPECTED ROLLS</span>
            <strong className="points-value tabular">
              {summary ? summary.total_rolls : "—"}
            </strong>
            <span className="metric-subcopy">Persisted in SQLite</span>
          </div>
          <div className="metric-card">
            <span className="metric-label">AVERAGE CLEAN YIELD</span>
            <strong className="points-value tabular">
              {summary ? `${summary.average_yield_percent.toFixed(1)}%` : "—"}
            </strong>
            <span className="metric-subcopy">Across all inspected rolls</span>
          </div>
          <div className="metric-card">
            <span className="metric-label">GRADE A PASSES</span>
            <strong
              className="points-value tabular"
              style={{ color: "var(--sage-text)" }}
            >
              {summary ? summary.grade_a_count : "—"}
            </strong>
            <span className="metric-subcopy">Meets buyer standard</span>
          </div>
          <div className="metric-card">
            <span className="metric-label">GRADE B / C ALERTS</span>
            <strong
              className="points-value tabular"
              style={{ color: "var(--coral-text)" }}
            >
              {summary
                ? `${summary.grade_b_count} B · ${summary.grade_c_count} C`
                : "—"}
            </strong>
            <span className="metric-subcopy">Requires review or hold</span>
          </div>
        </div>
      </section>

      {/* Filters & Table */}
      <section className="card-panel">
        <div className="history-filter-toolbar">
          <div
            className="history-grade-filter-group"
            role="group"
            aria-label="Filter roll history by grade"
          >
            <span className="history-filter-label">Grade Filter</span>
            {(["ALL", "A", "B", "C"] as const).map((g) => {
              const active = gradeFilter === g;
              const count =
                g === "ALL"
                  ? summary?.total_rolls
                  : g === "A"
                    ? summary?.grade_a_count
                    : g === "B"
                      ? summary?.grade_b_count
                      : summary?.grade_c_count;
              return (
                <button
                  key={g}
                  type="button"
                  aria-pressed={active}
                  onClick={() => {
                    setGradeFilter(g);
                    setPage(1);
                  }}
                  className={`grade-filter-pill tabular ${active ? `is-active-${g}` : ""}`}
                >
                  <span>{g === "ALL" ? "All Grades" : `Grade ${g}`}</span>
                  {typeof count === "number" && (
                    <span style={{ opacity: 0.78, fontSize: "0.78rem" }}>
                      ({count})
                    </span>
                  )}
                </button>
              );
            })}
          </div>

          <div className="history-search-sort-group">
            <input
              type="search"
              value={searchQuery}
              onChange={(e) => {
                setSearchQuery(e.target.value);
                setPage(1);
              }}
              placeholder="Search Roll ID, Analysis ID, or Loom…"
              aria-label="Search roll history"
              style={{
                padding: "7px 12px",
                borderRadius: 10,
                border: "1px solid var(--border-subtle)",
                background: "var(--bg-sub)",
                color: "var(--text-primary)",
                fontSize: "0.84rem",
                minWidth: 240,
              }}
            />
            <select
              value={sortOrder}
              onChange={(e) => {
                setSortOrder(e.target.value as SortOrder);
                setPage(1);
              }}
              aria-label="Sort order"
              style={{
                padding: "7px 10px",
                borderRadius: 10,
                border: "1px solid var(--border-subtle)",
                background: "var(--bg-sub)",
                color: "var(--text-primary)",
                fontSize: "0.84rem",
              }}
            >
              <option value="newest">Newest First</option>
              <option value="oldest">Oldest First</option>
            </select>
          </div>
        </div>

        {(fetchError || actionError) && (
          <div className="error-callout" role="alert" style={{ marginBottom: 12 }}>
            {fetchError || actionError}
          </div>
        )}

        {!hasLoaded ? (
          <p className="session-empty-copy">Loading roll history…</p>
        ) : items.length === 0 ? (
          <div className="empty-stage" style={{ minHeight: 200 }}>
            <h3>No inspected rolls match your filters</h3>
            <p>
              Run a fabric inspection on the{" "}
              <Link href="/" style={{ textDecoration: "underline" }}>
                Inspect workspace
              </Link>{" "}
              to persist rolls automatically.
            </p>
          </div>
        ) : (
          <div style={{ overflowX: "auto" }}>
            <table
              style={{
                width: "100%",
                borderCollapse: "collapse",
                fontSize: "0.86rem",
              }}
            >
              <thead>
                <tr
                  style={{
                    borderBottom: "1px solid var(--border-subtle)",
                    textAlign: "left",
                    color: "var(--text-muted)",
                    fontSize: "0.75rem",
                    textTransform: "uppercase",
                    letterSpacing: "0.04em",
                  }}
                >
                  <th style={{ padding: "10px 8px" }}>Roll ID</th>
                  <th style={{ padding: "10px 8px" }}>Timestamp</th>
                  <th style={{ padding: "10px 8px" }}>Loom · Preset</th>
                  <th style={{ padding: "10px 8px" }}>Yield %</th>
                  <th style={{ padding: "10px 8px" }}>Points</th>
                  <th style={{ padding: "10px 8px" }}>Grade</th>
                  <th style={{ padding: "10px 8px" }}>Status</th>
                  <th style={{ padding: "10px 8px", textAlign: "right" }}>
                    Actions
                  </th>
                </tr>
              </thead>
              <tbody>
                {items.map((item) => {
                  const gradeStyle =
                    item.grade === "A"
                      ? {
                          background: "var(--sage-bg)",
                          color: "var(--sage-text)",
                          borderColor: "var(--sage-border)",
                        }
                      : item.grade === "B"
                        ? {
                            background: "var(--amber-bg)",
                            color: "var(--amber-text)",
                            borderColor: "var(--amber-border)",
                          }
                        : {
                            background: "var(--coral-bg)",
                            color: "var(--coral-text)",
                            borderColor: "var(--coral-border)",
                          };
                  return (
                    <tr
                      key={item.analysis_id}
                      style={{
                        borderBottom: "1px solid var(--border-subtle)",
                      }}
                    >
                      <td style={{ padding: "11px 8px", fontWeight: 600 }}>
                        <div className="tabular">{item.roll_id}</div>
                        <div
                          style={{
                            fontSize: "0.73rem",
                            color: "var(--text-muted)",
                            fontFamily: "monospace",
                          }}
                        >
                          {item.analysis_id.slice(0, 12)}…
                        </div>
                      </td>
                      <td
                        className="tabular"
                        style={{ padding: "11px 8px", color: "var(--text-muted)" }}
                      >
                        {formatHistoryTimestamp(item.timestamp)}
                      </td>
                      <td style={{ padding: "11px 8px" }}>
                        <span>{item.machine_id}</span>
                        <span
                          style={{
                            marginLeft: 6,
                            fontSize: "0.75rem",
                            color: "var(--text-muted)",
                          }}
                        >
                          · {item.preset === "export_strict" ? "Export Strict" : "Standard"}
                        </span>
                      </td>
                      <td className="tabular" style={{ padding: "11px 8px", fontWeight: 600 }}>
                        {item.clean_yield_percent.toFixed(1)}%
                      </td>
                      <td className="tabular" style={{ padding: "11px 8px" }}>
                        {item.total_points} pts
                        <span
                          style={{
                            marginLeft: 6,
                            fontSize: "0.75rem",
                            color: "var(--text-muted)",
                          }}
                        >
                          ({item.points_per_100_sq_yds.toFixed(1)}/100yd²)
                        </span>
                      </td>
                      <td style={{ padding: "11px 8px" }}>
                        <span
                          className="tabular"
                          style={{
                            ...gradeStyle,
                            display: "inline-block",
                            padding: "3px 10px",
                            borderRadius: 999,
                            border: "1px solid",
                            fontWeight: 700,
                            fontSize: "0.78rem",
                          }}
                        >
                          Grade {item.grade}
                        </span>
                      </td>
                      <td style={{ padding: "11px 8px" }}>
                        {(() => {
                          const status = resolveApprovalStatus(item);
                          return (
                            <span
                              className={`approval-status-badge status-${status}`}
                            >
                              {status === "approved"
                                ? item.grade === "A"
                                  ? "✓ Auto-Approved"
                                  : "✓ Approved"
                                : status === "declined"
                                  ? "✕ Declined"
                                  : "Pending Review"}
                            </span>
                          );
                        })()}
                      </td>
                      <td
                        style={{
                          padding: "11px 8px",
                          textAlign: "right",
                          whiteSpace: "nowrap",
                        }}
                      >
                        <div
                          style={{
                            display: "inline-flex",
                            gap: 8,
                            justifyContent: "flex-end",
                            alignItems: "center",
                          }}
                        >
                          {item.grade !== "A" && (
                            <>
                              <button
                                type="button"
                                className={`action-btn ${resolveApprovalStatus(item) === "approved" ? "is-verified" : "is-primary-outline"}`}
                                style={{ padding: "5px 10px", fontSize: "12px" }}
                                disabled={
                                  decisionBusyId === item.analysis_id ||
                                  resolveApprovalStatus(item) === "approved"
                                }
                                onClick={() => {
                                  void handleHistoryDecision(item, "approved");
                                }}
                              >
                                Approve Roll
                              </button>
                              <button
                                type="button"
                                className={`action-btn ${resolveApprovalStatus(item) === "declined" ? "is-declined" : "is-decline-outline"}`}
                                style={{ padding: "5px 10px", fontSize: "12px" }}
                                disabled={
                                  decisionBusyId === item.analysis_id ||
                                  resolveApprovalStatus(item) === "declined"
                                }
                                onClick={() => {
                                  void handleHistoryDecision(item, "declined");
                                }}
                              >
                                Decline Roll
                              </button>
                            </>
                          )}
                          <button
                            type="button"
                            className="action-btn"
                            disabled={detailLoading}
                            onClick={() => handleOpenDetails(item)}
                          >
                            View Details
                          </button>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}

        {/* Pagination */}
        {historyData && historyData.total_pages > 1 && (
          <div
            style={{
              display: "flex",
              justifyContent: "space-between",
              alignItems: "center",
              marginTop: 14,
              fontSize: "0.84rem",
              color: "var(--text-muted)",
            }}
          >
            <span className="tabular">
              Page {historyData.page} of {historyData.total_pages} (
              {historyData.total} rolls)
            </span>
            <div style={{ display: "flex", gap: 8 }}>
              <button
                type="button"
                className="action-btn"
                disabled={page <= 1}
                onClick={() => setPage((p) => Math.max(1, p - 1))}
              >
                Previous
              </button>
              <button
                type="button"
                className="action-btn"
                disabled={page >= historyData.total_pages}
                onClick={() =>
                  setPage((p) => Math.min(historyData.total_pages, p + 1))
                }
              >
                Next
              </button>
            </div>
          </div>
        )}
      </section>

      {/* Detail Modal */}
      {selectedDetail && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label={`Inspection details for ${selectedDetail.roll_id}`}
          style={{
            position: "fixed",
            inset: 0,
            background: "rgba(22, 24, 29, 0.55)",
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            padding: 16,
            zIndex: 60,
          }}
          onClick={() => setSelectedDetail(null)}
        >
          <div
            className="card-panel"
            style={{
              maxWidth: 680,
              width: "100%",
              maxHeight: "88vh",
              overflowY: "auto",
            }}
            onClick={(e) => e.stopPropagation()}
          >
            <div className="card-header" style={{ alignItems: "flex-start" }}>
              <div>
                <div
                  style={{
                    display: "flex",
                    alignItems: "center",
                    gap: 10,
                    flexWrap: "wrap",
                  }}
                >
                  <h2 style={{ margin: 0, fontSize: "1.1rem", fontWeight: 700 }}>
                    {selectedDetail.roll_id} · Grade {selectedDetail.grade}
                  </h2>
                  {(() => {
                    const status = resolveApprovalStatus(selectedDetail);
                    return (
                      <span
                        className={`approval-status-badge status-${status}`}
                      >
                        {status === "approved"
                          ? selectedDetail.grade === "A"
                            ? "✓ Auto-Approved"
                            : "✓ Approved"
                          : status === "declined"
                            ? "✕ Declined"
                            : "Pending Review"}
                      </span>
                    );
                  })()}
                </div>
                <p
                  style={{
                    margin: "4px 0 0",
                    fontSize: "0.8rem",
                    color: "var(--text-muted)",
                  }}
                >
                  {formatHistoryTimestamp(selectedDetail.timestamp)} ·{" "}
                  {selectedDetail.machine_id} · {selectedDetail.shift} ·{" "}
                  {selectedDetail.inspected_by}
                </p>
              </div>
              <button
                type="button"
                className="modal-icon-close-btn"
                aria-label="Close"
                title="Close"
                onClick={() => setSelectedDetail(null)}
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

            <div
              style={{
                display: "grid",
                gridTemplateColumns: "repeat(auto-fit, minmax(140px, 1fr))",
                gap: 10,
                marginTop: 12,
              }}
            >
              <div className="metric-card">
                <span className="metric-label">PENALTY POINTS</span>
                <strong className="tabular">{selectedDetail.total_points} pts</strong>
              </div>
              <div className="metric-card">
                <span className="metric-label">PTS / 100 SQ. YDS</span>
                <strong className="tabular">
                  {selectedDetail.points_per_100_sq_yds.toFixed(2)}
                </strong>
              </div>
              <div className="metric-card">
                <span className="metric-label">CLEAN YIELD</span>
                <strong className="tabular">
                  {selectedDetail.clean_yield_percent.toFixed(1)}%
                </strong>
              </div>
              <div className="metric-card">
                <span className="metric-label">DEFECTS / FRAMES</span>
                <strong className="tabular">
                  {selectedDetail.defect_count} / {selectedDetail.frames_processed}
                </strong>
              </div>
            </div>

            <div style={{ marginTop: 14 }}>
              <strong style={{ fontSize: "0.85rem" }}>
                Defect Breakdown by Class
              </strong>
              {Object.keys(selectedDetail.defect_breakdown_by_class).length ===
              0 ? (
                <p
                  style={{
                    fontSize: "0.83rem",
                    color: "var(--text-muted)",
                    marginTop: 6,
                  }}
                >
                  No active defects recorded.
                </p>
              ) : (
                <div
                  style={{
                    display: "flex",
                    flexWrap: "wrap",
                    gap: 8,
                    marginTop: 8,
                  }}
                >
                  {Object.entries(selectedDetail.defect_breakdown_by_class).map(
                    ([cls, entry]) => (
                      <span
                        key={cls}
                        className="defect-pill severity-medium tabular"
                      >
                        {formatDefectLabel(cls, entry.count)}: {entry.count} (
                        {entry.points} pts)
                      </span>
                    ),
                  )}
                </div>
              )}
            </div>

            {selectedDetail.grade !== "A" && (
              <div
                style={{
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "flex-end",
                  gap: 10,
                  marginTop: 16,
                  paddingTop: 14,
                  borderTop: "1px solid var(--border-subtle)",
                }}
              >
                <button
                  type="button"
                  className={`action-btn ${resolveApprovalStatus(selectedDetail) === "approved" ? "is-verified" : "is-primary-outline"}`}
                  disabled={
                    decisionBusyId === selectedDetail.analysis_id ||
                    resolveApprovalStatus(selectedDetail) === "approved"
                  }
                  onClick={() => {
                    void handleHistoryDecision(selectedDetail, "approved");
                  }}
                >
                  Approve Roll
                </button>
                <button
                  type="button"
                  className={`action-btn ${resolveApprovalStatus(selectedDetail) === "declined" ? "is-declined" : "is-decline-outline"}`}
                  disabled={
                    decisionBusyId === selectedDetail.analysis_id ||
                    resolveApprovalStatus(selectedDetail) === "declined"
                  }
                  onClick={() => {
                    void handleHistoryDecision(selectedDetail, "declined");
                  }}
                >
                  Decline Roll
                </button>
              </div>
            )}
          </div>
        </div>
      )}
    </main>
  );
}
