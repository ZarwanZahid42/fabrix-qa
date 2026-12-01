// One-screen local prototype: real upload, detection evidence, provisional grading.
"use client";

import { useRef, useState } from "react";
import Link from "next/link";
import { API_BASE, analyzeFile, type Analysis } from "../lib/analysis";

export default function HomePage() {
  const [file, setFile] = useState<File | null>(null);
  const [result, setResult] = useState<Analysis | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [mediaError, setMediaError] = useState(false);
  const [visibleRows, setVisibleRows] = useState(50);
  const input = useRef<HTMLInputElement>(null);
  const inFlight = useRef(false);

  function selectFile(next: File | null) {
    if (input.current) input.current.value = "";
    setResult(null); setError(""); setMediaError(false); setVisibleRows(50);
    if (next && next.size > 25 * 1024 * 1024) {
      setFile(null); setError("Choose a file smaller than 25 MiB."); return;
    }
    setFile(next);
  }
  async function analyze() {
    if (!file || busy || inFlight.current) return;
    inFlight.current = true;
    setBusy(true); setError(""); setResult(null); setMediaError(false);
    const controller = new AbortController();
    const timeout = window.setTimeout(() => controller.abort(), 150_000);
    try { setResult(await analyzeFile(file, controller.signal)); }
    catch (failure) {
      setError(failure instanceof Error && failure.name === "AbortError" ? "Request timed out. Try a shorter clip." :
        failure instanceof TypeError ? `Cannot reach the backend at ${API_BASE}. Start FastAPI and check CORS/configuration.` :
        failure instanceof Error ? failure.message : "Could not analyze this file.");
    } finally { window.clearTimeout(timeout); inFlight.current = false; setBusy(false); }
  }
  const mediaUrl = result ? `${API_BASE}${result.annotated_url}` : "";
  return (
    <main className="workspace">
      <header className="masthead">
        <Link className="brand" href="/" aria-label="FabriX-QA home"><span className="brand-icon">F<span>×</span></span><span>FabriX<span className="brand-accent">—QA</span></span></Link>
        <span className="prototype-badge"><span className="status-dot" /> LOCAL PROTOTYPE <span className="badge-version">/ V2</span></span>
      </header>
      <section className="intro">
        <p className="eyebrow">FABRIC INTELLIGENCE / INSPECTION WORKSPACE</p>
        <h1>See the defect.<br /><span>Understand the result.</span></h1>
        <p className="intro-copy">From fabric sample to visible evidence. Run the trained detector, review its observations, and explore a provisional quality grade.</p>
      </section>
      <div className="demo-notice"><span className="notice-mark">!</span><p><strong>Demonstration, not certification.</strong> Grading uses illustrative rules, not a validated international four-point standard. No authentication—keep this demo local.</p></div>
      <div className="inspection-grid">
        <section className="panel upload-panel" aria-labelledby="upload-title">
          <div className="panel-heading"><span className="step">01</span><h2 id="upload-title">Choose a sample</h2></div>
          <label className={`upload-zone ${busy ? "is-disabled" : ""}`}>
            <input ref={input} type="file" accept=".png,.jpg,.jpeg,.mp4,.avi,.mov,.webm" disabled={busy} onChange={(event) => { const chosen = event.currentTarget.files?.[0] ?? null; event.currentTarget.value = ""; selectFile(chosen); }} aria-label="Choose fabric image or video" />
            <span className="upload-symbol" aria-hidden="true">↑</span>
            <strong>{file ? file.name : "Select fabric image or video"}</strong>
            <span>{file ? `${(file.size / 1024 / 1024).toFixed(2)} MiB · click to replace` : "Browse files on your computer"}</span>
            <span className="file-formats">PNG · JPEG · MP4 · AVI · MOV · WEBM</span>
          </label>
          <p className="limits">Up to 25 MiB. Images ≤16 MP. Video ≤30 seconds, 300 frames and 1080p pixel budget.</p>
          <button type="button" className="analyze-button" disabled={!file || busy} onClick={analyze}>{busy ? <><span className="spinner" /> Analyzing sample…</> : <>Analyze sample <span aria-hidden="true">↗</span></>}</button>
          <p className="status-copy" role="status" aria-live="polite">{busy ? "Running real YOLOv8 inference. Short clips can take up to two minutes." : result ? `Analysis complete · ${result.frames_processed} frame${result.frames_processed === 1 ? "" : "s"} processed` : "Select a file to begin. Nothing is analyzed until you choose."}</p>
          {error && <div className="error-box" role="alert">{error}</div>}
          <div className="model-note"><span className="tiny-label">DETECTION MODEL</span><div><strong>YOLOv8n</strong><span>Baseline v2</span></div><p>7 trained defect classes · 2 reserved IDs<br />Confidence threshold: 25%</p></div>
        </section>
        <section className="panel evidence-panel" aria-labelledby="evidence-title">
          <div className="panel-heading"><span className="step">02</span><h2 id="evidence-title">Detection evidence</h2><span className="panel-tag">{result ? "ANNOTATED OUTPUT" : "AWAITING SAMPLE"}</span></div>
          <div className={`evidence-stage ${result ? "has-result" : ""}`} aria-busy={busy}>
            {result ? result.media_type === "image" ?
              // Real analysis media is served by FastAPI, not Next's image optimizer.
              // eslint-disable-next-line @next/next/no-img-element
              <img src={mediaUrl} alt="Fabric sample with detected defect boxes, class names and confidence scores" onError={() => setMediaError(true)} /> :
              <video key={mediaUrl} src={mediaUrl} controls preload="metadata" aria-label="Annotated fabric inspection video" onError={() => setMediaError(true)} /> :
              <div className="empty-evidence"><div className={`scan-frame ${busy ? "scanning" : ""}`}><span /><span /><span /><span /><div className="fabric-lines" /></div><h3>{busy ? "Inspecting your sample" : "Your sample, made visible"}</h3><p>{busy ? "Detection → provisional grading → annotated result" : "Annotated imagery and defect locations will appear here after analysis."}</p></div>}
          </div>
          <div className="evidence-footer"><span>{result ? "Boxes use original-frame coordinates." : "Real model output. No simulated detections."}</span>{result && <a href={mediaUrl} target="_blank" rel="noreferrer">Open result ↗</a>}</div>
          {mediaError && <p className="error-box" role="alert">The annotated media could not be displayed. Try opening the result directly.</p>}
        </section>
      </div>
      <section className="results-section" aria-labelledby="results-title">
        <div className="section-title"><div><p className="eyebrow">03 / REVIEW</p><h2 id="results-title">Inspection summary</h2></div><span className="provisional-tag">PROVISIONAL GRADING</span></div>
        <div className="summary-grid">
          <div className="grade-card"><span className="tiny-label">DEMO GRADE</span><strong className={`grade grade-${result?.grade ?? "empty"}`}>{result?.grade ?? "—"}</strong><p>{result ? "Illustrative policy · demo-v1" : "Waiting for analysis"}</p></div>
          <div className="summary-card"><span className="tiny-label">PENALTY POINTS</span><strong className="metric">{result?.total_points ?? "—"}</strong><p>Class-based severity proxy</p></div>
          <div className="summary-card"><span className="tiny-label">DETECTED OBSERVATIONS</span><strong className="metric">{result?.defect_count ?? "—"}</strong><p>{result?.media_type === "video" ? "Repeated across frames · not unique defects" : "At confidence ≥25%"}</p></div>
          <div className="policy-card"><span className="tiny-label">ILLUSTRATIVE GRADE BANDS</span><div className="grade-bands"><span>A <b>0–4</b></span><span>B <b>5–9</b></span><span>C <b>10–19</b></span><span>D <b>20+</b></span></div><p>Points: weave / crease 1; stain / foreign object / pattern 2; unmapped 3; hole / edge damage 4.</p></div>
        </div>
        {result && <>
          <div className="result-cautions">{result.warnings.map((warning) => <p key={warning}>{warning}</p>)}</div>
          {result.defect_count === 0 ? <div className="no-defects">No observations above the threshold. Grade A follows the demo rule only; this does not certify defect-free fabric.</div> : <>
            <div className="class-chips">{Object.entries(result.defect_breakdown_by_class).map(([name, breakdown]) => <span key={name}>{name.replaceAll("_", " ")} <b>{breakdown.count}</b> · {breakdown.points} pts</span>)}</div>
            <div className="table-container"><table><caption>Detected observations · {result.counting_basis}</caption><thead><tr><th>Defect class</th><th>Confidence</th><th>Box (x1, y1, x2, y2)</th>{result.media_type === "video" && <th>Frame / time</th>}<th>Points</th></tr></thead><tbody>{result.detections.slice(0, visibleRows).map((d, index) => <tr key={index}><td>{d.class_name.replaceAll("_", " ")}</td><td><span className="confidence-meter"><span style={{ width: `${d.confidence * 100}%` }} /></span>{(d.confidence * 100).toFixed(1)}%</td><td className="coordinates">{d.xyxy.map((value) => value.toFixed(0)).join(", ")}</td>{result.media_type === "video" && <td>{d.frame_index} / {d.time_seconds?.toFixed(2)}s</td>}<td>{d.penalty_points}</td></tr>)}</tbody></table></div>
            {visibleRows < result.detections.length && <button className="more-button" onClick={() => setVisibleRows(visibleRows + 50)}>Show next 50 ({visibleRows} of {result.detections.length})</button>}
          </>}
          <p className="provenance">Analysis {result.analysis_id} · Model SHA-256 {result.model_sha256}</p>
        </>}
      </section>
      <footer className="page-footer"><span>FABRIX-QA / FINAL YEAR PROJECT</span><span>Evidence first. Human review always.</span></footer>
    </main>
  );
}
