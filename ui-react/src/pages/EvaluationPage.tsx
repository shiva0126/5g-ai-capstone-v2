import { useEffect, useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import {
  createEvalRunFromDataset,
  createEvalRunUpload,
  getJob,
  getModels,
  getRun,
  listDatasets,
  queueEvaluateDataset,
  queueEvaluatePath,
  queueEvaluateUpload,
} from "../api/client";
import { HeatmapTable } from "../components/HeatmapTable";
import { JobStatusCard } from "../components/JobStatusCard";

type Mode = "single" | "all";
type Source = "upload" | "dataset" | "server";

function clampInt(s: string, fallback: number) {
  const n = Number(s);
  if (!Number.isFinite(n)) return fallback;
  return Math.max(1, Math.floor(n));
}

function safeNumber(v: any) {
  const n = Number(v);
  return Number.isFinite(n) ? n : 0;
}

export function EvaluationPage() {
  const qc = useQueryClient();

  const [mode, setMode] = useState<Mode>("single");
  const [source, setSource] = useState<Source>("dataset");
  const [model, setModel] = useState<string>("");
  const [datasetId, setDatasetId] = useState<string>("");
  const [serverPath, setServerPath] = useState<string>("5GDatasets/csv/005-icmp-flood.csv");
  const [file, setFile] = useState<File | null>(null);

  const [lastRunId, setLastRunId] = useState<string>("");
  const [lastJobId, setLastJobId] = useState<string>("");

  const qmodels = useQuery({ queryKey: ["api1.models"], queryFn: getModels, refetchInterval: 20_000 });
  const modelNames = useMemo(() => ((qmodels.data as any)?.models ?? []).map((m: any) => m.model_name), [qmodels.data]);

  const qds = useQuery({ queryKey: ["datasets", 500], queryFn: () => listDatasets(500) });
  const datasets = qds.data ?? [];

  const run = useMutation({
    mutationFn: async () => {
      setLastJobId("");
      if (source === "upload") {
        if (!file) throw new Error("Select a labeled CSV file");
        return await createEvalRunUpload(file, mode, mode === "single" ? model || undefined : undefined);
      }
      if (source === "server") {
        throw new Error("Server path supports async jobs only (use Queue).");
      }
      const id = clampInt(datasetId, 0);
      if (!id) throw new Error("Select a dataset");
      return await createEvalRunFromDataset(id, mode, mode === "single" ? model || undefined : undefined);
    },
    onSuccess: async (data: any) => {
      setLastRunId(data.run_id);
      await qc.invalidateQueries({ queryKey: ["runs"] });
    },
  });

  const queue = useMutation({
    mutationFn: async () => {
      setLastRunId("");
      if (source === "upload") {
        if (!file) throw new Error("Select a labeled CSV file");
        return await queueEvaluateUpload(file, mode, mode === "single" ? model || undefined : undefined);
      }
      if (source === "server") {
        if (!serverPath.trim()) throw new Error("Enter a server path");
        return await queueEvaluatePath(serverPath.trim(), mode, mode === "single" ? model || undefined : undefined);
      }
      const id = clampInt(datasetId, 0);
      if (!id) throw new Error("Select a dataset");
      return await queueEvaluateDataset(id, mode, mode === "single" ? model || undefined : undefined);
    },
    onSuccess: (data: any) => {
      setLastJobId(data.job_id);
    },
  });

  const qjob = useQuery({
    queryKey: ["job", lastJobId],
    queryFn: () => getJob(lastJobId),
    enabled: Boolean(lastJobId),
    refetchInterval: 1500,
  });

  useEffect(() => {
    const j: any = qjob.data;
    const rid = j?.result?.run_id;
    if (j?.status === "completed" && rid && rid !== lastRunId) {
      setLastRunId(String(rid));
      qc.invalidateQueries({ queryKey: ["runs"] });
    }
  }, [qjob.data, lastRunId, qc]);

  const qrun = useQuery({
    queryKey: ["run", lastRunId],
    queryFn: () => getRun(lastRunId),
    enabled: Boolean(lastRunId),
    refetchInterval: 5_000,
  });

  const payload = (qrun.data as any)?.api1_response ?? null;
  const single = payload && !payload.models;
  const all = payload && payload.models;

  const allRows = useMemo(() => {
    const m = payload?.models ?? {};
    return Object.keys(m).map((name) => ({
      model: name,
      accuracy: safeNumber(m[name]?.accuracy),
      macro_f1: safeNumber(m[name]?.macro_f1),
      attack_recall: safeNumber(m[name]?.attack_recall),
    }));
  }, [payload]);

  const labels = (payload?.labels ?? []).map((x: any) => String(x));
  const cm = payload?.confusion_matrix ?? [];

  return (
    <>
      <div className="card">
        <div className="cardTitle">Evaluation Controls</div>
        <div className="row">
          <select className="select" value={source} onChange={(e) => setSource(e.target.value as Source)}>
            <option value="dataset">Dataset (SQLite index)</option>
            <option value="upload">Upload labeled CSV (browser)</option>
            <option value="server">Server file (mounted path)</option>
          </select>
          <select className="select" value={mode} onChange={(e) => setMode(e.target.value as Mode)}>
            <option value="single">Single model</option>
            <option value="all">All models</option>
          </select>

          {mode === "single" ? (
            <select className="select" value={model} onChange={(e) => setModel(e.target.value)}>
              <option value="">Champion (default)</option>
              {modelNames.map((m: string) => (
                <option key={m} value={m}>
                  {m}
                </option>
              ))}
            </select>
          ) : null}
        </div>

        <div style={{ height: 10 }} />

        {source === "upload" ? (
          <div className="row">
            <input className="input" type="file" accept=".csv" onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
            <span className="sub">Evaluation requires a `label` column in the CSV.</span>
          </div>
        ) : null}

        {source === "dataset" ? (
          <div className="row">
            <select className="select" value={datasetId} onChange={(e) => setDatasetId(e.target.value)}>
              <option value="">Select dataset…</option>
              {datasets.map((d: any) => (
                <option key={d.dataset_id} value={String(d.dataset_id)}>
                  {d.dataset_id} | {d.filename}
                </option>
              ))}
            </select>
            <span className="sub mono">
              {datasetId ? String(datasets.find((x: any) => String(x.dataset_id) === datasetId)?.path ?? "") : ""}
            </span>
          </div>
        ) : null}

        {source === "server" ? (
          <div className="row">
            <input className="input" value={serverPath} onChange={(e) => setServerPath(e.target.value)} />
            <span className="sub">Async only.</span>
          </div>
        ) : null}

        <div style={{ height: 12 }} />
        <div className="row">
          <button className="btn btnPrimary" onClick={() => run.mutate()} disabled={run.isPending}>
            {run.isPending ? "Running..." : "Run (sync)"}
          </button>
          <button className="btn" onClick={() => queue.mutate()} disabled={queue.isPending}>
            {queue.isPending ? "Queuing..." : "Queue (async job)"}
          </button>
          <span className="sub" style={{ color: run.error || queue.error ? "var(--bad)" : "var(--muted)" }}>
            {String((run.error as any)?.message ?? (queue.error as any)?.message ?? "")}
          </span>
          <span className="sub">
            Run: <span className="mono">{lastRunId ? lastRunId.slice(0, 10) : "-"}</span> | Job:{" "}
            <span className="mono">{lastJobId ? lastJobId.slice(0, 10) : "-"}</span>
          </span>
        </div>
      </div>

      <div style={{ height: 14 }} />

      {lastJobId && qjob.data ? (
        <>
          <JobStatusCard job={qjob.data} title="Evaluation Job" />
          <div style={{ height: 14 }} />
        </>
      ) : null}

      {!payload ? (
        <div className="card">
          <div className="cardTitle">Results</div>
          <div className="sub">Run evaluation to see accuracy, macro-F1, attack recall, and confusion matrices.</div>
        </div>
      ) : null}

      {single ? (
        <>
          <div className="grid3">
            <div className="card">
              <div className="cardTitle">Accuracy</div>
              <div className="metric">{safeNumber(payload.accuracy).toFixed(4)}</div>
              <div className="sub mono">{payload.model_name ?? "-"}</div>
            </div>
            <div className="card">
              <div className="cardTitle">Macro F1</div>
              <div className="metric">{safeNumber(payload.macro_f1).toFixed(4)}</div>
              <div className="sub">Balanced across classes</div>
            </div>
            <div className="card">
              <div className="cardTitle">Attack Recall</div>
              <div className="metric">{safeNumber(payload.attack_recall).toFixed(4)}</div>
              <div className="sub">Average recall over attack classes</div>
            </div>
          </div>

          <div style={{ height: 14 }} />

          {Array.isArray(cm) && cm.length && labels.length ? <HeatmapTable title="Confusion Matrix" labels={labels} matrix={cm} /> : null}

          <div style={{ height: 14 }} />
          <div className="card">
            <div className="cardTitle">Run Report</div>
            <div className="row">
              <a className="btn" href={`/api/runs/${lastRunId}/report`} target="_blank" rel="noreferrer">
                Download JSON report
              </a>
              <span className="sub mono">{lastRunId}</span>
            </div>
          </div>
        </>
      ) : null}

      {all ? (
        <>
          <div className="card">
            <div className="cardTitle">All Models Metrics</div>
            <div style={{ height: 340 }}>
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={allRows}>
                  <CartesianGrid stroke="rgba(255,255,255,0.08)" />
                  <XAxis dataKey="model" tick={{ fill: "rgba(255,255,255,0.65)", fontSize: 11 }} interval={0} angle={-18} height={56} />
                  <YAxis tick={{ fill: "rgba(255,255,255,0.65)", fontSize: 11 }} domain={[0, 1]} />
                  <Tooltip contentStyle={{ background: "rgba(10,14,18,0.96)", border: "1px solid rgba(255,255,255,0.14)" }} />
                  <Legend />
                  <Bar dataKey="accuracy" fill="rgba(126,240,255,0.70)" />
                  <Bar dataKey="macro_f1" fill="rgba(119,182,255,0.70)" />
                  <Bar dataKey="attack_recall" fill="rgba(39,215,160,0.55)" />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div style={{ height: 14 }} />

          <div className="card">
            <div className="cardTitle">Model Table</div>
            <table className="table">
              <thead>
                <tr>
                  <th>Model</th>
                  <th>Accuracy</th>
                  <th>Macro F1</th>
                  <th>Attack Recall</th>
                </tr>
              </thead>
              <tbody>
                {allRows
                  .slice()
                  .sort((a, b) => (b.attack_recall + b.macro_f1) - (a.attack_recall + a.macro_f1))
                  .map((r) => (
                    <tr key={r.model}>
                      <td className="mono">{r.model}</td>
                      <td className="mono">{r.accuracy.toFixed(4)}</td>
                      <td className="mono">{r.macro_f1.toFixed(4)}</td>
                      <td className="mono">{r.attack_recall.toFixed(4)}</td>
                    </tr>
                  ))}
              </tbody>
            </table>
          </div>
        </>
      ) : null}
    </>
  );
}
