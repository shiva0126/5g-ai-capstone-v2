import { useMemo, useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api, getTrainingSummary, listTrainingRuns } from "../api/client";

function metric(v: any) {
  if (v === null || v === undefined) return "-";
  const n = Number(v);
  if (Number.isFinite(n)) return n.toFixed(4);
  return String(v);
}

export function TrainingPage() {
  const q = useQuery({ queryKey: ["trainingSummary"], queryFn: getTrainingSummary, refetchInterval: 10_000 });
  const qruns = useQuery({ queryKey: ["trainingRuns", 20], queryFn: () => listTrainingRuns(20), refetchInterval: 10_000 });

  const champ = q.data?.champion ?? null;
  const runs = qruns.data ?? [];
  const registry = q.data?.registry ?? null;
  const models = registry?.models ?? [];

  const knownSources = [
    "5GDatasets",
    "Balanced_PFCP_APP_Layer.zip",
    "Balanced_TCP_IP_Layer.zip",
    "NCSRD_5GDDoS",
    "IEEE_DataPort_R7",
    "IEEE_DataPort_R8",
  ];
  const inferred = Object.keys(registry?.data_mix?.dataset_counts ?? {});
  const sourceOptions = Array.from(new Set([...inferred, ...knownSources].filter(Boolean)));

  const [selectedSources, setSelectedSources] = useState<Record<string, boolean>>(() => {
    const obj: Record<string, boolean> = {};
    for (const s of sourceOptions) obj[s] = inferred.includes(s) || s === "5GDatasets";
    return obj;
  });
  const [split, setSplit] = useState<"row" | "group_file">("row");
  const [maxLabeled, setMaxLabeled] = useState<number>(120000);
  const [seed, setSeed] = useState<number>(42);

  const includeDatasetsStr = useMemo(() => {
    return Object.entries(selectedSources)
      .filter(([, v]) => v)
      .map(([k]) => k)
      .join(",");
  }, [selectedSources]);

  const train = useMutation({
    mutationFn: async () => {
      const r = await api.post("/jobs/retrain_pipeline", null, {
        params: {
          external_dir: "data/external",
          out: "data/raw/master_dataset.parquet",
          max_labeled: maxLabeled,
          seed,
          include_datasets: includeDatasetsStr,
          split,
        },
      });
      return r.data;
    },
  });

  const perfRows = useMemo(() => {
    return (models as any[]).map((m) => ({
      model: m.model_name,
      accuracy: Number(m.accuracy) || 0,
      macro_f1: Number(m.macro_f1) || 0,
      attack_recall: Number(m.attack_recall) || 0,
      benign_recall: Number(m.benign_recall) || 0,
      bin_acc: Number(m.binary_accuracy) || 0,
      bin_attack_recall: Number(m.binary_attack_recall) || 0,
      bin_attack_precision: Number(m.binary_attack_precision) || 0,
      bin_benign_recall: Number(m.binary_benign_recall) || 0,
    }));
  }, [models]);

  return (
    <>
      <div className="card">
        <div className="cardTitle">Train Model Zoo</div>
        <div className="sub">Select real dataset sources, run a build+train pipeline job, and track results with evidence logs.</div>
        <div style={{ height: 10 }} />
        <div className="row">
          <label className="sub" style={{ minWidth: 140 }}>
            Split
          </label>
          <select className="select" value={split} onChange={(e) => setSplit(e.target.value as any)}>
            <option value="row">row (fast, evaluator-style)</option>
            <option value="group_file">group_file (new-upload realism)</option>
          </select>
          <label className="sub" style={{ minWidth: 140 }}>
            Max labeled
          </label>
          <input className="input" value={String(maxLabeled)} onChange={(e) => setMaxLabeled(Number(e.target.value) || 0)} />
          <label className="sub" style={{ minWidth: 80 }}>
            Seed
          </label>
          <input className="input" value={String(seed)} onChange={(e) => setSeed(Number(e.target.value) || 0)} />
          <button className="btn btnPrimary" onClick={() => train.mutate()} disabled={train.isPending || includeDatasetsStr.length === 0}>
            {train.isPending ? "Queuing..." : "Queue Build + Train"}
          </button>
        </div>
        <div style={{ height: 10 }} />
        <div className="sub">Included sources: <span className="mono">{includeDatasetsStr || "(none)"}</span></div>
        <div style={{ height: 8 }} />
        <div className="grid2">
          <div className="card" style={{ background: "rgba(255,255,255,0.03)" }}>
            <div className="cardTitle">Dataset Sources</div>
            <div className="sub">Use only real public datasets. IEEE DataPort folders are picked up if you downloaded them.</div>
            <div style={{ height: 10 }} />
            <div style={{ display: "grid", gridTemplateColumns: "repeat(2, minmax(240px, 1fr))", gap: 8 }}>
              {sourceOptions.map((s) => (
                <label key={s} className="sub" style={{ display: "flex", gap: 8, alignItems: "center" }}>
                  <input
                    type="checkbox"
                    checked={Boolean(selectedSources[s])}
                    onChange={(e) => setSelectedSources((prev) => ({ ...prev, [s]: e.target.checked }))}
                  />
                  <span className="mono">{s}</span>
                </label>
              ))}
            </div>
          </div>
          <div className="card" style={{ background: "rgba(255,255,255,0.03)" }}>
            <div className="cardTitle">Job Result</div>
            <div className="sub">A completed training job writes evidence logs under <span className="mono">models/logs/</span>.</div>
            <div style={{ height: 10 }} />
            {train.data?.job_id ? (
              <div className="mono">job_id: {train.data.job_id}</div>
            ) : (
              <div className="sub">Queue a job to get a job_id.</div>
            )}
            {train.isError ? <div className="sub" style={{ color: "var(--bad)" }}>{String(train.error)}</div> : null}
            <div style={{ height: 10 }} />
            {train.data?.job_id ? (
              <div className="row">
                <a className="btn" href={(import.meta.env.VITE_API_BASE ?? "/api") + `/evidence/jobs/${train.data.job_id}/log`} target="_blank" rel="noreferrer">
                  Evidence Log
                </a>
                <a className="btn" href={(import.meta.env.VITE_API_BASE ?? "/api") + `/evidence/jobs/${train.data.job_id}/meta`} target="_blank" rel="noreferrer">
                  Evidence Meta
                </a>
              </div>
            ) : null}
          </div>
        </div>
      </div>

      <div className="grid4">
        <div className="card">
          <div className="cardTitle">Champion</div>
          <div className="metric mono">{champ?.model_name ?? "-"}</div>
          <div className="sub">Current deployed zoo champion</div>
        </div>
        <div className="card">
          <div className="cardTitle">Multi-class Acc</div>
          <div className="metric">{metric(champ?.accuracy)}</div>
          <div className="sub">Evaluator-style metric</div>
        </div>
        <div className="card">
          <div className="cardTitle">Binary Acc</div>
          <div className="metric">{metric(champ?.binary_accuracy)}</div>
          <div className="sub">Benign vs Attack</div>
        </div>
        <div className="card">
          <div className="cardTitle">Attack Recall</div>
          <div className="metric">{metric(champ?.binary_attack_recall)}</div>
          <div className="sub">True positive rate</div>
        </div>
      </div>

      <div style={{ height: 14 }} />

      <div className="grid2">
        <div className="card">
          <div className="cardTitle">Model Accuracy (Multi-class)</div>
          <div style={{ height: 280 }}>
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={perfRows}>
                <CartesianGrid stroke="rgba(255,255,255,0.08)" />
                <XAxis dataKey="model" tick={{ fill: "rgba(255,255,255,0.65)", fontSize: 11 }} />
                <YAxis tick={{ fill: "rgba(255,255,255,0.65)", fontSize: 11 }} domain={[0, 1]} />
                <Tooltip contentStyle={{ background: "rgba(10,14,18,0.96)", border: "1px solid rgba(255,255,255,0.14)" }} />
                <Bar dataKey="accuracy" fill="rgba(119,182,255,0.75)" />
              </BarChart>
            </ResponsiveContainer>
          </div>
          <div className="sub">Target: 0.90 is usually unrealistic for multi-class on noisy public mixes; binary metrics are more stable for IDS.</div>
        </div>

        <div className="card">
          <div className="cardTitle">Binary Accuracy (Benign vs Attack)</div>
          <div style={{ height: 280 }}>
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={perfRows}>
                <CartesianGrid stroke="rgba(255,255,255,0.08)" />
                <XAxis dataKey="model" tick={{ fill: "rgba(255,255,255,0.65)", fontSize: 11 }} />
                <YAxis tick={{ fill: "rgba(255,255,255,0.65)", fontSize: 11 }} domain={[0, 1]} />
                <Tooltip contentStyle={{ background: "rgba(10,14,18,0.96)", border: "1px solid rgba(255,255,255,0.14)" }} />
                <Bar dataKey="bin_acc" fill="rgba(124,244,187,0.55)" />
              </BarChart>
            </ResponsiveContainer>
          </div>
          <div className="sub">This is the most defensible “strong IDS” metric on new uploads (when labels are absent).</div>
        </div>

        <div className="card">
          <div className="cardTitle">Reports</div>
          <div className="sub">Download evidence files for evaluators</div>
          <div style={{ height: 10 }} />
          <div style={{ display: "flex", gap: 10, flexWrap: "wrap" }}>
            <a className="btn" href={(import.meta.env.VITE_API_BASE ?? "/api") + "/evidence/training_report.md"} target="_blank" rel="noreferrer">
              TRAINING_REPORT.md
            </a>
            <a className="btn" href={(import.meta.env.VITE_API_BASE ?? "/api") + "/evidence/training_report.json"} target="_blank" rel="noreferrer">
              TRAINING_REPORT.json
            </a>
          </div>
          <div style={{ height: 14 }} />
          <div className="cardTitle">Data Mix</div>
          <pre className="mono" style={{ whiteSpace: "pre-wrap", color: "var(--muted2)", fontSize: 12 }}>
            {JSON.stringify(registry?.data_mix ?? null, null, 2)}
          </pre>
        </div>

        <div className="card">
          <div className="cardTitle">Training Runs (Evidence Logs)</div>
          <table className="table">
            <thead>
              <tr>
                <th>Run</th>
                <th>Log</th>
                <th>Meta</th>
              </tr>
            </thead>
            <tbody>
              {runs.slice(0, 12).map((r: any) => (
                <tr key={r.run_id}>
                  <td className="mono">{String(r.run_id)}</td>
                  <td>
                    {r.log_path ? (
                      <a className="mono" href={(import.meta.env.VITE_API_BASE ?? "/api") + `/evidence/training_runs/${r.run_id}/log`} target="_blank" rel="noreferrer">
                        log
                      </a>
                    ) : (
                      "-"
                    )}
                  </td>
                  <td>
                    <a className="mono" href={(import.meta.env.VITE_API_BASE ?? "/api") + `/evidence/training_runs/${r.run_id}/meta`} target="_blank" rel="noreferrer">
                      meta
                    </a>
                  </td>
                </tr>
              ))}
              {runs.length === 0 ? (
                <tr>
                  <td colSpan={3} style={{ color: "var(--muted)" }}>
                    No training logs yet. Run `make train-log`.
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
