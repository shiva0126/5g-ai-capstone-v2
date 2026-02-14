import { useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { listDatasets, queueBuildMasterDataset, queueTrainModelZoo, scanDatasets } from "../api/client";

function clampInt(s: string, fallback: number) {
  const n = Number(s);
  if (!Number.isFinite(n)) return fallback;
  return Math.max(1, Math.floor(n));
}

export function DatasetsPage() {
  const qc = useQueryClient();
  const [root, setRoot] = useState("data/external");
  const [maxFiles, setMaxFiles] = useState("5000");
  const [q, setQ] = useState("");

  const qds = useQuery({ queryKey: ["datasets", 1000], queryFn: () => listDatasets(1000) });
  const ds = qds.data ?? [];

  const filtered = useMemo(() => {
    const term = q.trim().toLowerCase();
    if (!term) return ds;
    return ds.filter((d: any) => String(d.filename ?? "").toLowerCase().includes(term) || String(d.path ?? "").toLowerCase().includes(term));
  }, [ds, q]);

  const scan = useMutation({
    mutationFn: async () => scanDatasets(root, clampInt(maxFiles, 5000)),
    onSuccess: async () => {
      await qc.invalidateQueries({ queryKey: ["datasets"] });
    },
  });

  const build = useMutation({ mutationFn: queueBuildMasterDataset });
  const train = useMutation({ mutationFn: () => queueTrainModelZoo(120000, 42) });

  return (
    <>
      <div className="card">
        <div className="cardTitle">Register CSVs (SQLite index)</div>
        <div className="row">
          <input className="input" value={root} onChange={(e) => setRoot(e.target.value)} placeholder="data/external" />
          <input className="input" value={maxFiles} onChange={(e) => setMaxFiles(e.target.value)} placeholder="5000" />
          <button className="btn btnPrimary" onClick={() => scan.mutate()} disabled={scan.isPending}>
            {scan.isPending ? "Scanning..." : "Scan & Register"}
          </button>
          <span className="sub">{scan.error ? String(scan.error) : scan.data ? `Registered ${scan.data.count}` : ""}</span>
        </div>
      </div>

      <div style={{ height: 14 }} />

      <div className="grid2">
        <div className="card">
          <div className="cardTitle">Training Pipeline</div>
          <div className="row">
            <button className="btn btnPrimary" onClick={() => build.mutate()} disabled={build.isPending}>
              {build.isPending ? "Queued..." : "Queue Build master_dataset.parquet"}
            </button>
            <button className="btn" onClick={() => train.mutate()} disabled={train.isPending}>
              {train.isPending ? "Queued..." : "Queue Train model zoo"}
            </button>
          </div>
          <div className="sub" style={{ marginTop: 10, lineHeight: 1.5 }}>
            Build uses `src/pipeline/dataset_builder.py` on `data/external/`, producing `data/raw/master_dataset.parquet`. Train uses
            `src/training/train_model_zoo.py` and writes to `models/zoo/`.
          </div>
          <div className="sub" style={{ marginTop: 10 }}>
            Build job: <span className="mono">{build.data?.job_id ?? "-"}</span> | Train job:{" "}
            <span className="mono">{train.data?.job_id ?? "-"}</span>
          </div>
        </div>

        <div className="card">
          <div className="cardTitle">Search</div>
          <div className="row">
            <input className="input" value={q} onChange={(e) => setQ(e.target.value)} placeholder="filter by filename or path..." />
            <span className="sub">
              Showing {filtered.length} / {ds.length}
            </span>
          </div>
        </div>
      </div>

      <div style={{ height: 14 }} />

      <div className="card">
        <div className="cardTitle">Datasets</div>
        <table className="table">
          <thead>
            <tr>
              <th>ID</th>
              <th>Filename</th>
              <th>Bytes</th>
              <th>SHA256</th>
              <th>Path</th>
            </tr>
          </thead>
          <tbody>
            {filtered.slice(0, 250).map((d: any) => (
              <tr key={d.dataset_id}>
                <td className="mono">{d.dataset_id}</td>
                <td>{d.filename}</td>
                <td className="mono">{d.bytes}</td>
                <td className="mono" title={d.sha256}>
                  {String(d.sha256).slice(0, 12)}
                </td>
                <td className="mono" title={d.path}>
                  {String(d.path).slice(0, 72)}
                </td>
              </tr>
            ))}
            {filtered.length === 0 ? (
              <tr>
                <td colSpan={5} style={{ color: "var(--muted)" }}>
                  No datasets matched
                </td>
              </tr>
            ) : null}
          </tbody>
        </table>
        <div className="sub" style={{ marginTop: 10 }}>
          Showing first 250 rows for performance.
        </div>
      </div>
    </>
  );
}

