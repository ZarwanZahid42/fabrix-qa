// Industrial Yield & Quality Analytics Portal (/analytics) in Warm Linen & Terracotta theme.
"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { WorkspaceHeader } from "../../components/WorkspaceHeader";
import { useWorkspace } from "../../components/WorkspaceProvider";
import {
  API_BASE,
  fetchYieldAnalytics,
  formatDefectLabel,
  type AnalyticsResponse,
} from "../../lib/analysis";

export default function YieldAnalyticsPage() {
  const { role, setBackendOnline } = useWorkspace();

  const [analytics, setAnalytics] = useState<AnalyticsResponse | null>(null);
  const [hasLoaded, setHasLoaded] = useState<boolean>(false);
  const [fetchError, setFetchError] = useState<string>("");
  const [refreshTick, setRefreshTick] = useState<number>(0);

  useEffect(() => {
    const controller = new AbortController();
    let active = true;

    const loadAnalytics = async () => {
      try {
        const res = await fetchYieldAnalytics(role, controller.signal);
        if (!active) return;
        setAnalytics(res);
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
            ? `Cannot reach the backend at ${API_BASE}. Start FastAPI to load yield analytics.`
            : failure instanceof Error
              ? failure.message
              : "Could not load yield analytics.",
        );
        setHasLoaded(true);
      }
    };

    void loadAnalytics();
    return () => {
      active = false;
      controller.abort();
    };
  }, [role, refreshTick, setBackendOnline]);

  const trend = analytics?.yield_trend ?? [];
  const maxDefectCount = Math.max(
    1,
    ...(analytics?.defect_breakdown.map((d) => d.count) ?? [1]),
  );

  // Build SVG polyline points for Yield % trend
  const svgW = 560;
  const svgH = 160;
  const padX = 28;
  const padY = 18;
  const plotW = svgW - padX * 2;
  const plotH = svgH - padY * 2;

  const trendCoords = trend.map((pt, idx) => {
    const x =
      trend.length <= 1
        ? padX + plotW / 2
        : padX + (idx / (trend.length - 1)) * plotW;
    const clampedYield = Math.max(0, Math.min(100, pt.clean_yield_percent));
    const y = padY + (1 - clampedYield / 100) * plotH;
    return { x, y, pt };
  });

  const polylinePoints = trendCoords
    .map((c) => `${c.x.toFixed(1)},${c.y.toFixed(1)}`)
    .join(" ");

  return (
    <main className="workspace-shell">
      <WorkspaceHeader />

      {/* Header + KPI Summary */}
      <section className="card-panel" style={{ marginBottom: 18 }}>
        <div className="card-header" style={{ flexWrap: "wrap", gap: 12 }}>
          <div>
            <h1 style={{ fontSize: "1.28rem", fontWeight: 700, margin: 0 }}>
              Industrial Yield &amp; Defect Analytics
            </h1>
            <p
              style={{
                margin: "4px 0 0",
                fontSize: "0.86rem",
                color: "var(--text-muted)",
              }}
            >
              Aggregate ASTM D5430-13 yield, grade distribution, defect class
              frequencies, and historical benchmarking across all inspected rolls.
            </p>
          </div>
          <div style={{ display: "flex", gap: 10 }}>
            <button
              type="button"
              className="action-btn"
              onClick={() => setRefreshTick((t) => t + 1)}
            >
              Refresh
            </button>
            <Link href="/history" className="action-btn">
              View Roll Ledger
            </Link>
          </div>
        </div>

        {fetchError && (
          <div className="error-callout" role="alert" style={{ marginTop: 12 }}>
            {fetchError}
          </div>
        )}

        <div
          style={{
            display: "grid",
            gridTemplateColumns: "repeat(auto-fit, minmax(175px, 1fr))",
            gap: 12,
            marginTop: 14,
          }}
        >
          <div className="metric-card">
            <span className="metric-label">TOTAL ROLLS INSPECTED</span>
            <strong className="points-value tabular">
              {analytics ? analytics.total_rolls_inspected : "—"}
            </strong>
            <span className="metric-subcopy tabular">
              {analytics
                ? `${analytics.total_sq_yds_inspected.toFixed(1)} sq. yds · ${analytics.total_frames_inspected} frames`
                : "Total inspected area & frames"}
            </span>
          </div>

          <div className="metric-card">
            <span className="metric-label">AVERAGE CLEAN YIELD</span>
            <strong className="points-value tabular">
              {analytics ? `${analytics.average_yield_percent.toFixed(1)}%` : "—"}
            </strong>
            <span className="metric-subcopy">Mean roll clean yield</span>
          </div>

          <div className="metric-card">
            <span className="metric-label">PASS RATE (GRADE A %)</span>
            <strong
              className="points-value tabular"
              style={{ color: "var(--sage-text)" }}
            >
              {analytics ? `${analytics.pass_rate_percent.toFixed(1)}%` : "—"}
            </strong>
            <span className="metric-subcopy">Rolls meeting Grade A band</span>
          </div>

          <div className="metric-card">
            <span className="metric-label">TOP RECURRING DEFECT</span>
            <strong
              className="points-value"
              style={{ fontSize: "1.12rem", color: "var(--coral-text)" }}
            >
              {analytics?.top_recurring_defect
                ? formatDefectLabel(
                    analytics.top_recurring_defect,
                    analytics.top_recurring_defect_count,
                  )
                : "None"}
            </strong>
            <span className="metric-subcopy tabular">
              {analytics
                ? `${analytics.top_recurring_defect_count} occurrences (${analytics.total_defects_detected} total defects)`
                : "Most frequent defect class"}
            </span>
          </div>
        </div>
      </section>

      {!hasLoaded ? (
        <section className="card-panel">
          <p className="session-empty-copy">Loading yield analytics…</p>
        </section>
      ) : (
        <>
          {/* Grade Distribution + Defect Class Breakdown */}
          <div
            style={{
              display: "grid",
              gridTemplateColumns: "repeat(auto-fit, minmax(300px, 1fr))",
              gap: 18,
              marginBottom: 18,
            }}
          >
            {/* Grade Distribution */}
            <section className="card-panel">
              <div className="card-header">
                <h2 style={{ margin: 0, fontSize: "1rem", fontWeight: 700 }}>
                  Grade A / B / C Distribution
                </h2>
              </div>
              <div
                style={{
                  display: "flex",
                  flexDirection: "column",
                  gap: 12,
                  marginTop: 12,
                }}
              >
                {(analytics?.grade_distribution ?? []).map((item) => {
                  const barColor =
                    item.grade === "A"
                      ? "var(--sage-text)"
                      : item.grade === "B"
                        ? "var(--amber-text)"
                        : "var(--coral-text)";
                  return (
                    <div key={item.grade}>
                      <div
                        className="tabular"
                        style={{
                          display: "flex",
                          justifyContent: "space-between",
                          fontSize: "0.84rem",
                          marginBottom: 4,
                        }}
                      >
                        <span style={{ fontWeight: 600 }}>
                          Grade {item.grade}
                        </span>
                        <span style={{ color: "var(--text-muted)" }}>
                          {item.count} rolls ({item.percentage.toFixed(1)}%)
                        </span>
                      </div>
                      <div
                        style={{
                          height: 10,
                          borderRadius: 999,
                          background: "var(--bg-sub)",
                          overflow: "hidden",
                        }}
                      >
                        <div
                          style={{
                            width: `${Math.min(100, item.percentage)}%`,
                            height: "100%",
                            background: barColor,
                            borderRadius: 999,
                          }}
                        />
                      </div>
                    </div>
                  );
                })}
              </div>
            </section>

            {/* Defect Class Breakdown */}
            <section className="card-panel">
              <div className="card-header">
                <h2 style={{ margin: 0, fontSize: "1rem", fontWeight: 700 }}>
                  Defect Frequency &amp; Penalty Points
                </h2>
              </div>
              {!analytics || analytics.defect_breakdown.length === 0 ? (
                <p
                  style={{
                    fontSize: "0.84rem",
                    color: "var(--text-muted)",
                    marginTop: 12,
                  }}
                >
                  No defects recorded yet across inspected rolls.
                </p>
              ) : (
                <div
                  style={{
                    display: "flex",
                    flexDirection: "column",
                    gap: 10,
                    marginTop: 12,
                  }}
                >
                  {analytics.defect_breakdown.map((d) => {
                    const widthPct = Math.round(
                      (d.count / maxDefectCount) * 100,
                    );
                    return (
                      <div key={d.class_name}>
                        <div
                          className="tabular"
                          style={{
                            display: "flex",
                            justifyContent: "space-between",
                            fontSize: "0.83rem",
                            marginBottom: 4,
                          }}
                        >
                          <span style={{ fontWeight: 600 }}>
                            {formatDefectLabel(d.class_name, d.count)}
                          </span>
                          <span style={{ color: "var(--text-muted)" }}>
                            {d.count} obs · {d.points} pts ({d.percentage.toFixed(1)}%)
                          </span>
                        </div>
                        <div
                          style={{
                            height: 9,
                            borderRadius: 999,
                            background: "var(--bg-sub)",
                            overflow: "hidden",
                          }}
                        >
                          <div
                            style={{
                              width: `${Math.min(100, widthPct)}%`,
                              height: "100%",
                              background: "var(--cta-bg)",
                              borderRadius: 999,
                            }}
                          />
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}
            </section>
          </div>

          {/* Yield Trend Chart + Recurring Alerts */}
          <div
            style={{
              display: "grid",
              gridTemplateColumns: "repeat(auto-fit, minmax(320px, 1fr))",
              gap: 18,
            }}
          >
            <section className="card-panel">
              <div className="card-header">
                <h2 style={{ margin: 0, fontSize: "1rem", fontWeight: 700 }}>
                  Clean Yield % Trend (Recent Rolls)
                </h2>
              </div>
              {trend.length === 0 ? (
                <p
                  style={{
                    fontSize: "0.84rem",
                    color: "var(--text-muted)",
                    marginTop: 12,
                  }}
                >
                  Inspect at least one roll to plot yield &amp; defect rate
                  trends over time.
                </p>
              ) : (
                <div style={{ marginTop: 12 }}>
                  <svg
                    viewBox={`0 0 ${svgW} ${svgH}`}
                    role="img"
                    aria-label="Clean yield percentage trend across inspected rolls"
                    style={{
                      width: "100%",
                      height: "auto",
                      background: "var(--bg-sub)",
                      borderRadius: 12,
                    }}
                  >
                    {[25, 50, 75, 100].map((pct) => {
                      const gy = padY + (1 - pct / 100) * plotH;
                      return (
                        <g key={pct}>
                          <line
                            x1={padX}
                            y1={gy}
                            x2={svgW - padX}
                            y2={gy}
                            stroke="currentColor"
                            strokeOpacity="0.1"
                          />
                          <text
                            x={6}
                            y={gy + 3}
                            fontSize="9"
                            fill="currentColor"
                            opacity="0.55"
                          >
                            {pct}%
                          </text>
                        </g>
                      );
                    })}
                    {trendCoords.length > 1 && (
                      <polyline
                        fill="none"
                        stroke="#D97757"
                        strokeWidth="2.4"
                        points={polylinePoints}
                      />
                    )}
                    {trendCoords.map(({ x, y, pt }) => {
                      const dotColor =
                        pt.grade === "A"
                          ? "#3A7D63"
                          : pt.grade === "B"
                            ? "#A66E14"
                            : "#C04A3A";
                      return (
                        <circle
                          key={pt.analysis_id}
                          cx={x}
                          cy={y}
                          r="4.5"
                          fill={dotColor}
                          stroke="#FFFFFF"
                          strokeWidth="1.5"
                        >
                          <title>
                            {`${pt.roll_id} (${pt.machine_id}): ${pt.clean_yield_percent.toFixed(1)}% Yield · Grade ${pt.grade} · ${pt.total_points} pts`}
                          </title>
                        </circle>
                      );
                    })}
                  </svg>
                  <div
                    className="tabular"
                    style={{
                      display: "flex",
                      justifyContent: "space-between",
                      fontSize: "0.75rem",
                      color: "var(--text-muted)",
                      marginTop: 6,
                    }}
                  >
                    <span>Oldest: {trend[0].roll_id}</span>
                    <span>
                      Latest: {trend[trend.length - 1].roll_id} (
                      {trend[trend.length - 1].clean_yield_percent.toFixed(1)}%)
                    </span>
                  </div>
                </div>
              )}
            </section>

            <section className="card-panel">
              <div className="card-header">
                <h2 style={{ margin: 0, fontSize: "1rem", fontWeight: 700 }}>
                  Recurring Defect &amp; Benchmarking Alerts
                </h2>
              </div>
              {!analytics || analytics.recurring_defect_alerts.length === 0 ? (
                <p
                  style={{
                    fontSize: "0.84rem",
                    color: "var(--text-muted)",
                    marginTop: 12,
                  }}
                >
                  No recurring defect or alignment alerts triggered across the
                  current roll population.
                </p>
              ) : (
                <ul className="cautions-list" style={{ marginTop: 12 }}>
                  {analytics.recurring_defect_alerts.map((msg) => (
                    <li key={msg}>{msg}</li>
                  ))}
                </ul>
              )}
            </section>
          </div>
        </>
      )}
    </main>
  );
}
