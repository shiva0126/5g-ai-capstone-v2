import { useMemo } from "react";
import { useQuery } from "@tanstack/react-query";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { listDatasets, listJobs, listRuns } from "../api/client";

function bytesToMB(n: number) {
  return Math.round((n / 1e6) * 10) / 10;
}

export function DashboardPage() {
  const qds = useQuery({ queryKey: ["datasets", 1000], queryFn: () => listDatasets(1000) });
  const qjobs = useQuery({ queryKey: ["jobs"], queryFn: listJobs, refetchInterval: 5_000 });
  const qruns = useQuery({ queryKey: ["runs"], queryFn: listRuns, refetchInterval: 10_000 });

  const ds = qds.data ?? [];
  const jobs = qjobs.data ?? [];
  const runs = qruns.data ?? [];

  const totals = useMemo(() => {
    const totalBytes = ds.reduce((acc: number, d: any) => acc + (Number(d.bytes) || 0), 0);
    const running = jobs.filter((j: any) => j.status === "running").length;
    const failed = jobs.filter((j: any) => j.status === "failed").length;
    return { totalBytes, running, failed };
  }, [ds, jobs]);

  const hist = useMemo(() => {
    const buckets = [0, 1, 5, 20, 100, 500, 1500, 5000, 15000]; // MB
    const counts = new Array(buckets.length - 1).fill(0);
    for (const d of ds) {
      const mb = bytesToMB(Number(d.bytes) || 0);
      for (let i = 0; i < buckets.length - 1; i++) {
        if (mb >= buckets[i] && mb < buckets[i + 1]) {
          counts[i] += 1;
          break;
        }
      }
    }
    return counts.map((c, i) => ({ bucket: `${buckets[i]}-${buckets[i + 1]}MB`, count: c }));
  }, [ds]);

  return (
    <>
      <div className="grid4">
        <div className="card">
          <div className="cardTitle">Datasets Registered</div>
          <div className="metric">{ds.length}</div>
          <div className="sub">SQLite-backed index via API-2</div>
        </div>
        <div className="card">
          <div className="cardTitle">Total Dataset Size</div>
          <div className="metric">{bytesToMB(totals.totalBytes)} MB</div>
          <div className="sub">Sum of registered CSV byte sizes</div>
        </div>
        <div className="card">
          <div className="cardTitle">Jobs Running</div>
          <div className="metric">{totals.running}</div>
          <div className="sub">Training, dataset build, inference</div>
        </div>
        <div className="card">
          <div className="cardTitle">Jobs Failed</div>
          <div className="metric" style={{ color: totals.failed ? "var(--bad)" : "var(--text)" }}>
            {totals.failed}
          </div>
          <div className="sub">Inspect details in Jobs</div>
        </div>
      </div>

      <div style={{ height: 14 }} />

      <div className="grid2">
        <div className="card">
          <div className="cardTitle">Dataset Size Histogram</div>
          <div style={{ height: 280 }}>
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={hist}>
                <CartesianGrid stroke="rgba(255,255,255,0.08)" />
                <XAxis dataKey="bucket" tick={{ fill: "rgba(255,255,255,0.65)", fontSize: 11 }} interval={0} angle={-18} height={56} />
                <YAxis tick={{ fill: "rgba(255,255,255,0.65)", fontSize: 11 }} />
                <Tooltip contentStyle={{ background: "rgba(10,14,18,0.96)", border: "1px solid rgba(255,255,255,0.14)" }} />
                <Bar dataKey="count" fill="rgba(119,182,255,0.75)" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="card">
          <div className="cardTitle">Recent Runs</div>
          <table className="table">
            <thead>
              <tr>
                <th>Run</th>
                <th>Status</th>
                <th>File</th>
                <th>Kind</th>
              </tr>
            </thead>
            <tbody>
              {runs.slice(0, 8).map((r: any) => (
                <tr key={r.run_id}>
                  <td className="mono">{String(r.run_id).slice(0, 10)}</td>
                  <td style={{ color: r.status === "completed" ? "var(--good)" : r.status === "failed" ? "var(--bad)" : "var(--muted)" }}>
                    {r.status}
                  </td>
                  <td title={r.source_filename}>{r.source_filename}</td>
                  <td className="mono">{r.summary?.kind ?? "-"}</td>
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
      </div>
    </>
  );
}

