import { useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { getJob, listJobs } from "../api/client";
import { formatDistanceToNowStrict } from "date-fns";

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

export function JobsPage() {
  const [selected, setSelected] = useState<string>("");
  const q = useQuery({ queryKey: ["jobs"], queryFn: listJobs, refetchInterval: 2_000 });
  const jobs = q.data ?? [];

  const selectedId = useMemo(() => (selected ? selected : jobs[0]?.job_id), [selected, jobs]);
  const qd = useQuery({
    queryKey: ["job", selectedId],
    queryFn: () => getJob(selectedId),
    enabled: Boolean(selectedId),
    refetchInterval: 2_000,
  });

  return (
    <div className="grid2">
      <div className="card">
        <div className="cardTitle">Queue</div>
        <table className="table">
          <thead>
            <tr>
              <th>Job</th>
              <th>Type</th>
              <th>Status</th>
              <th>Progress</th>
            </tr>
          </thead>
          <tbody>
            {jobs.slice(0, 40).map((j: any) => (
              <tr
                key={j.job_id}
                style={{ cursor: "pointer", background: selectedId === j.job_id ? "rgba(119,182,255,0.08)" : undefined }}
                onClick={() => setSelected(j.job_id)}
                title={j.message}
              >
                <td className="mono">{String(j.job_id).slice(0, 10)}</td>
                <td className="mono">{j.job_type}</td>
                <td style={{ color: j.status === "completed" ? "var(--good)" : j.status === "failed" ? "var(--bad)" : "var(--muted)" }}>
                  {j.status}
                </td>
                <td style={{ minWidth: 140 }}>
                  <div className="progress">
                    <div style={{ width: `${pct(j.progress) * 100}%` }} />
                  </div>
                </td>
              </tr>
            ))}
            {jobs.length === 0 ? (
              <tr>
                <td colSpan={4} style={{ color: "var(--muted)" }}>
                  No jobs yet
                </td>
              </tr>
            ) : null}
          </tbody>
        </table>
      </div>

      <div className="card">
        <div className="cardTitle">Details</div>
        {!selectedId ? (
          <div className="sub">Select a job</div>
        ) : qd.isLoading ? (
          <div className="sub">Loading...</div>
        ) : qd.error ? (
          <div className="sub" style={{ color: "var(--bad)" }}>
            {String(qd.error)}
          </div>
        ) : (
          <>
            <div className="grid3">
              <div>
                <div className="sub">Status</div>
                <div className="metric" style={{ fontSize: 22 }}>
                  {qd.data.status}
                </div>
              </div>
              <div>
                <div className="sub">Stage</div>
                <div className="metric" style={{ fontSize: 22 }}>
                  {qd.data.stage ?? "-"}
                </div>
              </div>
              <div>
                <div className="sub">ETA</div>
                <div className="metric" style={{ fontSize: 22 }}>
                  {fmtEta(qd.data.eta_seconds)}
                </div>
              </div>
            </div>

            <div style={{ height: 12 }} />
            <div className="progress">
              <div style={{ width: `${pct(qd.data.progress) * 100}%` }} />
            </div>
            <div className="sub" style={{ marginTop: 10 }}>
              {qd.data.message}
            </div>

            <div style={{ height: 12 }} />
            <div className="sub">
              Created{" "}
              <span className="mono">
                {qd.data.created_at ? formatDistanceToNowStrict(new Date(qd.data.created_at), { addSuffix: true }) : "-"}
              </span>
            </div>
            <div className="sub">
              Run id: <span className="mono">{qd.data.result?.run_id ?? "-"}</span>
            </div>

            <div style={{ height: 12 }} />
            <details>
              <summary className="sub" style={{ cursor: "pointer" }}>
                stdout tail
              </summary>
              <pre style={{ marginTop: 10, whiteSpace: "pre-wrap", color: "var(--muted)", fontSize: 12 }}>
                {qd.data.stdout_tail ?? ""}
              </pre>
            </details>
            <details style={{ marginTop: 10 }}>
              <summary className="sub" style={{ cursor: "pointer" }}>
                stderr tail
              </summary>
              <pre style={{ marginTop: 10, whiteSpace: "pre-wrap", color: "var(--muted)", fontSize: 12 }}>
                {qd.data.stderr_tail ?? ""}
              </pre>
            </details>
          </>
        )}
      </div>
    </div>
  );
}

