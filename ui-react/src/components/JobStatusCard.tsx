import { Link } from "react-router-dom";

function pct(x: any) {
  const v = Number(x);
  if (!Number.isFinite(v)) return 0;
  return Math.max(0, Math.min(1, v));
}

function fmtEta(sec: any) {
  const s = Number(sec);
  if (!Number.isFinite(s) || s <= 0) return "-";
  if (s < 90) return `${s.toFixed(0)}s`;
  const m = Math.round(s / 60);
  return `${m}m`;
}

function fmtBytes(n: any) {
  const v = Number(n);
  if (!Number.isFinite(v) || v < 0) return "-";
  if (v < 1e6) return `${Math.round(v / 1e3)} KB`;
  if (v < 1e9) return `${(v / 1e6).toFixed(1)} MB`;
  return `${(v / 1e9).toFixed(2)} GB`;
}

export function JobStatusCard(props: { job: any; title?: string }) {
  const j = props.job;
  const status = String(j?.status ?? "");
  const stage = String(j?.stage ?? "-");
  const message = String(j?.message ?? "");
  const p = pct(j?.progress);

  const statusColor =
    status === "completed" ? "var(--good)" : status === "failed" ? "var(--bad)" : status === "running" ? "var(--warn)" : "var(--muted)";

  return (
    <div className="card">
      <div className="cardTitle">{props.title ?? "Async Job"}</div>
      <div className="row" style={{ justifyContent: "space-between" }}>
        <div className="row">
          <span className="pill">
            <span className="dot" style={{ background: statusColor }} />
            <span>Status</span>
            <span className="mono">{status || "-"}</span>
          </span>
          <span className="pill">
            <span className="dot" style={{ background: "var(--accent2)" }} />
            <span>Stage</span>
            <span className="mono">{stage}</span>
          </span>
          <span className="pill">
            <span className="dot" style={{ background: "rgba(255,255,255,0.28)" }} />
            <span>ETA</span>
            <span className="mono">{fmtEta(j?.eta_seconds)}</span>
          </span>
        </div>
        <div className="row">
          <Link className="btn" to="/jobs">
            Open Jobs
          </Link>
        </div>
      </div>

      <div style={{ height: 10 }} />
      <div className="progress">
        <div style={{ width: `${p * 100}%` }} />
      </div>
      <div className="sub" style={{ marginTop: 10 }}>
        {message}
      </div>

      <div className="row" style={{ marginTop: 10 }}>
        <span className="sub">
          Job id: <span className="mono">{String(j?.job_id ?? "")}</span>
        </span>
        <span className="sub">
          Uploaded: <span className="mono">{fmtBytes(j?.bytes_done)}</span> / <span className="mono">{fmtBytes(j?.bytes_total)}</span>
        </span>
        {j?.result?.run_id ? (
          <span className="sub">
            Run id: <span className="mono">{String(j.result.run_id)}</span>
          </span>
        ) : null}
      </div>
    </div>
  );
}

