import { useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { getRun, listRuns } from "../api/client";

export function RunsPage() {
  const [selected, setSelected] = useState<string>("");
  const q = useQuery({ queryKey: ["runs"], queryFn: listRuns, refetchInterval: 5_000 });
  const runs = q.data ?? [];

  const selectedId = useMemo(() => (selected ? selected : runs[0]?.run_id), [selected, runs]);
  const qd = useQuery({ queryKey: ["run", selectedId], queryFn: () => getRun(selectedId), enabled: Boolean(selectedId) });

  return (
    <div className="grid2">
      <div className="card">
        <div className="cardTitle">Runs</div>
        <table className="table">
          <thead>
            <tr>
              <th>Run</th>
              <th>Status</th>
              <th>Kind</th>
              <th>File</th>
            </tr>
          </thead>
          <tbody>
            {runs.slice(0, 50).map((r: any) => (
              <tr
                key={r.run_id}
                style={{ cursor: "pointer", background: selectedId === r.run_id ? "rgba(119,182,255,0.08)" : undefined }}
                onClick={() => setSelected(r.run_id)}
              >
                <td className="mono">{String(r.run_id).slice(0, 10)}</td>
                <td style={{ color: r.status === "completed" ? "var(--good)" : r.status === "failed" ? "var(--bad)" : "var(--muted)" }}>
                  {r.status}
                </td>
                <td className="mono">{r.summary?.kind ?? "-"}</td>
                <td title={r.source_filename}>{r.source_filename}</td>
              </tr>
            ))}
            {runs.length === 0 ? (
              <tr>
                <td colSpan={4} style={{ color: "var(--muted)" }}>
                  No runs yet
                </td>
              </tr>
            ) : null}
          </tbody>
        </table>
      </div>

      <div className="card">
        <div className="cardTitle">Report</div>
        {!selectedId ? (
          <div className="sub">Select a run</div>
        ) : qd.isLoading ? (
          <div className="sub">Loading...</div>
        ) : qd.error ? (
          <div className="sub" style={{ color: "var(--bad)" }}>
            {String(qd.error)}
          </div>
        ) : (
          <pre style={{ whiteSpace: "pre-wrap", color: "var(--muted)", fontSize: 12, margin: 0 }}>
            {JSON.stringify(qd.data, null, 2)}
          </pre>
        )}
      </div>
    </div>
  );
}

