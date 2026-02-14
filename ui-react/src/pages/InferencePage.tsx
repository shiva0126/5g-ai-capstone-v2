import { useEffect, useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  createRunFromDataset,
  createRunUpload,
  getJob,
  getRun,
  getModels,
  listDatasets,
  queuePredictDataset,
  queuePredictPath,
  queuePredictUpload,
} from "../api/client";
import { JobStatusCard } from "../components/JobStatusCard";

type Mode = "single" | "all";
type Source = "upload" | "dataset" | "server";

function clampInt(s: string, fallback: number) {
  const n = Number(s);
  if (!Number.isFinite(n)) return fallback;
  return Math.max(1, Math.floor(n));
}

function riskColor(risk: number) {
  if (risk >= 70) return "var(--bad)";
  if (risk >= 35) return "var(--warn)";
  return "var(--good)";
}

function safeNumber(v: any) {
  const n = Number(v);
  return Number.isFinite(n) ? n : 0;
}

export function InferencePage() {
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
        if (!file) throw new Error("Select a CSV file");
        return await createRunUpload(file, mode, mode === "single" ? model || undefined : undefined);
      }
      if (source === "server") {
        throw new Error("Server path supports async jobs only (use Queue).");
      }
      const id = clampInt(datasetId, 0);
      if (!id) throw new Error("Select a dataset");
      return await createRunFromDataset(id, mode, mode === "single" ? model || undefined : undefined);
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
        if (!file) throw new Error("Select a CSV file");
        return await queuePredictUpload(file, mode, mode === "single" ? model || undefined : undefined);
      }
      if (source === "server") {
        if (!serverPath.trim()) throw new Error("Enter a server path");
        return await queuePredictPath(serverPath.trim(), mode, mode === "single" ? model || undefined : undefined);
      }
      const id = clampInt(datasetId, 0);
      if (!id) throw new Error("Select a dataset");
      return await queuePredictDataset(id, mode, mode === "single" ? model || undefined : undefined);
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

  const classDist = useMemo(() => {
    const cc = payload?.class_counts ?? {};
    return Object.keys(cc).map((k) => ({ name: k, value: safeNumber(cc[k]) }));
  }, [payload]);

  const allRows = useMemo(() => {
    const m = payload?.models ?? {};
    return Object.keys(m).map((name) => ({
      model: name,
      risk_score: safeNumber(m[name]?.risk_score),
      malicious_rows: safeNumber(m[name]?.malicious_rows),
      benign_rows: safeNumber(m[name]?.benign_rows),
      macro_f1: safeNumber(m[name]?.metrics?.macro_f1 ?? m[name]?.macro_f1),
      attack_recall: safeNumber(m[name]?.metrics?.attack_recall ?? m[name]?.attack_recall),
    }));
  }, [payload]);

  const risk = safeNumber(payload?.risk_score);
  const riskPct = Math.max(0, Math.min(100, risk));

  return (
    <>
      <div className="card">
        <div className="cardTitle">Run Controls</div>
        <div className="row">
          <select className="select" value={source} onChange={(e) => setSource(e.target.value as Source)}>
            <option value="dataset">Dataset (SQLite index)</option>
            <option value="upload">Upload CSV (browser)</option>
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
            <input
              className="input"
              type="file"
              accept=".csv"
              onChange={(e) => setFile(e.target.files?.[0] ?? null)}
            />
            <span className="sub">
              Browser upload is for smaller files. For GB-scale CSVs, register as dataset or use server path jobs.
            </span>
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
              {datasetId
                ? String(datasets.find((x: any) => String(x.dataset_id) === datasetId)?.path ?? "")
                : "Register datasets first from Datasets page."}
            </span>
          </div>
        ) : null}

        {source === "server" ? (
          <div className="row">
            <input
              className="input"
              value={serverPath}
              onChange={(e) => setServerPath(e.target.value)}
              placeholder="5GDatasets/csv/005-icmp-flood.csv"
            />
            <span className="sub">Path relative to API-2 raw dir (default `/app/data/raw`).</span>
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
          <JobStatusCard job={qjob.data} title="Inference Job" />
          <div style={{ height: 14 }} />
        </>
      ) : null}

      {!payload ? (
        <div className="card">
          <div className="cardTitle">Results</div>
          <div className="sub">Run a job to see predictions, risk score, and model comparisons.</div>
        </div>
      ) : null}

      {single ? (
        <>
          <div className="grid4">
            <div className="card">
              <div className="cardTitle">Rows</div>
              <div className="metric">{payload.total_rows ?? "-"}</div>
              <div className="sub">Total processed rows</div>
            </div>
            <div className="card">
              <div className="cardTitle">Malicious</div>
              <div className="metric">{payload.malicious_rows ?? "-"}</div>
              <div className="sub">Predicted attack rows</div>
            </div>
            <div className="card">
              <div className="cardTitle">Benign</div>
              <div className="metric">{payload.benign_rows ?? "-"}</div>
              <div className="sub">Predicted benign rows</div>
            </div>
            <div className="card">
              <div className="cardTitle">Risk Score</div>
              <div className="metric" style={{ color: riskColor(riskPct) }}>
                {riskPct.toFixed(1)}%
              </div>
              <div className="sub mono">{payload.model_name ?? "-"}</div>
            </div>
          </div>

          <div style={{ height: 14 }} />

          <div className="grid2">
            <div className="card">
              <div className="cardTitle">Risk Gauge</div>
              <div style={{ height: 280 }}>
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie
                      data={[
                        { name: "risk", value: riskPct },
                        { name: "rest", value: 100 - riskPct },
                      ]}
                      dataKey="value"
                      innerRadius={70}
                      outerRadius={110}
                      startAngle={180}
                      endAngle={0}
                      paddingAngle={1}
                      stroke="rgba(255,255,255,0.10)"
                    >
                      <Cell fill={riskColor(riskPct)} />
                      <Cell fill="rgba(255,255,255,0.06)" />
                    </Pie>
                    <Tooltip />
                  </PieChart>
                </ResponsiveContainer>
              </div>
              <div className="metric" style={{ fontSize: 22, marginTop: 2, color: riskColor(riskPct) }}>
                {riskPct.toFixed(1)}%
              </div>
              <div className="sub">
                This is the model-level “risk score” produced from predicted class counts.
              </div>
            </div>

            <div className="card">
              <div className="cardTitle">Class Distribution</div>
              <div style={{ height: 280 }}>
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={classDist}>
                    <CartesianGrid stroke="rgba(255,255,255,0.08)" />
                    <XAxis dataKey="name" tick={{ fill: "rgba(255,255,255,0.65)", fontSize: 11 }} />
                    <YAxis tick={{ fill: "rgba(255,255,255,0.65)", fontSize: 11 }} />
                    <Tooltip contentStyle={{ background: "rgba(10,14,18,0.96)", border: "1px solid rgba(255,255,255,0.14)" }} />
                    <Bar dataKey="value" fill="rgba(119,182,255,0.75)" />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>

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
            <div className="cardTitle">All Models Comparison</div>
            <div style={{ height: 320 }}>
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={allRows}>
                  <CartesianGrid stroke="rgba(255,255,255,0.08)" />
                  <XAxis dataKey="model" tick={{ fill: "rgba(255,255,255,0.65)", fontSize: 11 }} interval={0} angle={-18} height={56} />
                  <YAxis tick={{ fill: "rgba(255,255,255,0.65)", fontSize: 11 }} />
                  <Tooltip contentStyle={{ background: "rgba(10,14,18,0.96)", border: "1px solid rgba(255,255,255,0.14)" }} />
                  <Legend />
                  <Bar dataKey="risk_score" fill="rgba(126,240,255,0.70)" name="Risk (%)" />
                </BarChart>
              </ResponsiveContainer>
            </div>
            <div className="sub">Risk score by model (higher means more predicted attack activity).</div>
          </div>

          <div style={{ height: 14 }} />

          <div className="card">
            <div className="cardTitle">Model Table</div>
            <table className="table">
              <thead>
                <tr>
                  <th>Model</th>
                  <th>Risk</th>
                  <th>Malicious</th>
                  <th>Benign</th>
                  <th>Macro F1</th>
                  <th>Attack Recall</th>
                </tr>
              </thead>
              <tbody>
                {allRows
                  .slice()
                  .sort((a, b) => (b.macro_f1 + b.attack_recall) - (a.macro_f1 + a.attack_recall))
                  .map((r) => (
                    <tr key={r.model}>
                      <td className="mono">{r.model}</td>
                      <td className="mono">{r.risk_score.toFixed(2)}%</td>
                      <td className="mono">{r.malicious_rows}</td>
                      <td className="mono">{r.benign_rows}</td>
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
