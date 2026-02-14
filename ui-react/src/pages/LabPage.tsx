import { useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../api/client";
import { CodeCard } from "../components/CodeCard";

async function getPlan(): Promise<any> {
  const r = await api.get("/lab5g/plan");
  return r.data;
}

async function getCommands(): Promise<any> {
  const r = await api.get("/lab5g/commands");
  return r.data;
}

async function getStatus(): Promise<any> {
  const r = await api.get("/lab5g/status");
  return r.data;
}

async function getEvidenceRequirements(): Promise<any[]> {
  const r = await api.get("/lab5g/evidence_requirements");
  return r.data.requirements ?? [];
}

async function listExports(): Promise<any[]> {
  const r = await api.get("/lab/exports");
  return r.data.exports ?? [];
}

async function generate(rows: number, seed: number, benignRatio: number): Promise<any> {
  const r = await api.post("/lab/generate_demo_csv", null, { params: { rows, seed, benign_ratio: benignRatio } });
  return r.data;
}

async function scanRoot(root: string, maxFiles: number): Promise<any> {
  const r = await api.post("/datasets/scan", null, { params: { root, max_files: maxFiles } });
  return r.data;
}

async function listEvidence(): Promise<any[]> {
  const r = await api.get("/lab5g/evidence");
  return r.data.evidence ?? [];
}

async function uploadEvidence(f: File): Promise<any> {
  const fd = new FormData();
  fd.append("file", f, f.name);
  const r = await api.post("/lab5g/evidence/upload", fd, { headers: { "Content-Type": "multipart/form-data" } });
  return r.data;
}

async function generateDemoLogs(): Promise<any> {
  const r = await api.post("/lab5g/evidence/generate_demo_logs");
  return r.data;
}

export function LabPage() {
  const qc = useQueryClient();
  const q = useQuery({ queryKey: ["lab.exports"], queryFn: listExports });
  const qplan = useQuery({ queryKey: ["lab5g.plan"], queryFn: getPlan });
  const qcmd = useQuery({ queryKey: ["lab5g.commands"], queryFn: getCommands });
  const qstatus = useQuery({ queryKey: ["lab5g.status"], queryFn: getStatus, refetchInterval: 10_000 });
  const qevidence = useQuery({ queryKey: ["lab5g.evidence"], queryFn: listEvidence, refetchInterval: 10_000 });
  const qreq = useQuery({ queryKey: ["lab5g.evidence_requirements"], queryFn: getEvidenceRequirements, refetchInterval: 10_000 });
  const [tab, setTab] = useState<"full" | "sim">("full");
  const m = useMutation({
    mutationFn: (p: { rows: number; seed: number; benignRatio: number }) => generate(p.rows, p.seed, p.benignRatio),
    onSuccess: async () => {
      await qc.invalidateQueries({ queryKey: ["lab.exports"] });
    },
  });
  const scanLab = useMutation({
    mutationFn: () => scanRoot("data/lab_exports", 5000),
    onSuccess: async () => {
      await qc.invalidateQueries({ queryKey: ["datasets"] });
    },
  });
  const up = useMutation({
    mutationFn: (f: File) => uploadEvidence(f),
    onSuccess: async () => {
      await qc.invalidateQueries({ queryKey: ["lab5g.evidence"] });
    },
  });
  const demo = useMutation({
    mutationFn: generateDemoLogs,
    onSuccess: async () => {
      await qc.invalidateQueries({ queryKey: ["lab5g.evidence"] });
      await qc.invalidateQueries({ queryKey: ["lab5g.evidence_requirements"] });
    },
  });

  const status = qstatus.data ?? {};
  const api1Reachable = Boolean(status?.api1?.reachable);
  const dsCount = status?.api2?.datasets_count;
  const evidence = qevidence.data ?? [];
  const reqs = qreq.data ?? [];
  const evidencePackHref = "/api/lab5g/evidence_pack";

  const tabBtn = (key: "full" | "sim", label: string) => (
    <button
      className={key === tab ? "btn btnPrimary" : "btn"}
      onClick={() => setTab(key)}
      style={{ minWidth: 180 }}
    >
      {label}
    </button>
  );

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 14 }}>
      <div className="card">
        <div className="cardTitle">5G Lab Console</div>
        <div className="row" style={{ justifyContent: "space-between" }}>
          <div className="row">
            {tabBtn("full", "1) Full Setup View")}
            {tabBtn("sim", "2) Simulated Attacks View")}
          </div>
          <div className="row">
            <span className="pill">
              <span className="dot" style={{ background: api1Reachable ? "var(--good)" : "var(--bad)" }} />
              <span>API-1</span>
              <span className="mono">{api1Reachable ? "reachable" : "down"}</span>
            </span>
            <span className="pill">
              <span className="dot" style={{ background: "rgba(126,240,255,0.7)" }} />
              <span>Datasets</span>
              <span className="mono">{dsCount ?? "-"}</span>
            </span>
            <a className="btn" href={evidencePackHref} target="_blank" rel="noreferrer">
              Download Evidence Pack (ZIP)
            </a>
          </div>
        </div>
        <div className="sub" style={{ marginTop: 10, lineHeight: 1.6, maxWidth: 1000 }}>
          Tab 1 shows the full lab deployment view (topology, status, evidence uploads). Tab 2 shows the simulated attack
          experiments and the command console used to generate run reports.
        </div>
      </div>

      {tab === "full" ? (
        <>
          <div className="card">
            <div className="cardTitle">Phase 1: 5G Testbed Construction (Full Setup)</div>
            <div className="sub" style={{ lineHeight: 1.6, maxWidth: 980 }}>
              We present the end-to-end 5G lab architecture (srsRAN + Open5GS + UERANSIM) and capture evidence artifacts
              (configs/logs/screenshots) in an evidence pack for evaluation.
            </div>
            <div style={{ height: 10 }} />
            <div className="card" style={{ background: "rgba(255,255,255,0.04)", padding: 12 }}>
              <div className="cardTitle">Lab Topology (Concept)</div>
              <div style={{ height: 10 }} />
              <svg viewBox="0 0 900 160" width="100%" height="160" role="img" aria-label="5G lab topology diagram">
                <defs>
                  <linearGradient id="g" x1="0" x2="1">
                    <stop offset="0" stopColor="rgba(119,182,255,0.35)" />
                    <stop offset="1" stopColor="rgba(126,240,255,0.25)" />
                  </linearGradient>
                </defs>
                <rect x="10" y="20" width="190" height="80" rx="14" fill="rgba(255,255,255,0.06)" stroke="rgba(255,255,255,0.16)" />
                <text x="105" y="58" textAnchor="middle" fill="rgba(255,255,255,0.88)" fontSize="14">srsRAN</text>
                <text x="105" y="78" textAnchor="middle" fill="rgba(255,255,255,0.62)" fontSize="12">gNB</text>

                <rect x="230" y="20" width="190" height="80" rx="14" fill="rgba(255,255,255,0.06)" stroke="rgba(255,255,255,0.16)" />
                <text x="325" y="58" textAnchor="middle" fill="rgba(255,255,255,0.88)" fontSize="14">Open5GS</text>
                <text x="325" y="78" textAnchor="middle" fill="rgba(255,255,255,0.62)" fontSize="12">5G Core</text>

                <rect x="450" y="20" width="190" height="80" rx="14" fill="rgba(255,255,255,0.06)" stroke="rgba(255,255,255,0.16)" />
                <text x="545" y="58" textAnchor="middle" fill="rgba(255,255,255,0.88)" fontSize="14">UERANSIM</text>
                <text x="545" y="78" textAnchor="middle" fill="rgba(255,255,255,0.62)" fontSize="12">UE / Traffic</text>

                <rect x="670" y="20" width="220" height="80" rx="14" fill="url(#g)" stroke="rgba(255,255,255,0.18)" />
                <text x="780" y="52" textAnchor="middle" fill="rgba(255,255,255,0.92)" fontSize="14">Telemetry → CSV</text>
                <text x="780" y="74" textAnchor="middle" fill="rgba(255,255,255,0.66)" fontSize="12">Features → API-2 Jobs → Models</text>

                <path d="M200 60 L230 60" stroke="rgba(255,255,255,0.36)" strokeWidth="2" />
                <path d="M420 60 L450 60" stroke="rgba(255,255,255,0.36)" strokeWidth="2" />
                <path d="M640 60 L670 60" stroke="rgba(255,255,255,0.36)" strokeWidth="2" />
              </svg>
            </div>

            <div style={{ height: 10 }} />
            <div className="grid3">
              <div className="card" style={{ background: "rgba(255,255,255,0.04)" }}>
                <div className="cardTitle">Components</div>
                <ul className="sub" style={{ margin: 0, paddingLeft: 18, lineHeight: 1.7 }}>
                  {qplan.data?.phase_1?.components?.map((c: string) => (
                    <li key={c}>{c}</li>
                  ))}
                </ul>
              </div>
              <div className="card" style={{ background: "rgba(255,255,255,0.04)" }}>
                <div className="cardTitle">Notes</div>
                <ul className="sub" style={{ margin: 0, paddingLeft: 18, lineHeight: 1.7 }}>
                  {qplan.data?.phase_1?.notes?.map((c: string) => (
                    <li key={c}>{c}</li>
                  ))}
                </ul>
              </div>
              <div className="card" style={{ background: "rgba(255,255,255,0.04)" }}>
                <div className="cardTitle">Deployment Status (Evidence)</div>
                <div className="sub mono" style={{ lineHeight: 1.7 }}>
                  timestamp: {status?.timestamp ?? "-"}
                  <br />
                  api2 db: {status?.api2?.db_path ?? "-"}
                  <br />
                  datasets: {String(dsCount ?? "-")}
                  <br />
                  runs dir: {status?.api2?.runs_dir ?? "-"}
                </div>
              </div>
            </div>
          </div>

          <div className="card">
            <div className="cardTitle">Evidence Uploads (Screenshots / Logs)</div>
            <div className="sub" style={{ lineHeight: 1.6, maxWidth: 980 }}>
              Upload any lab proofs here (Open5GS logs, srsRAN logs, UERANSIM output, screenshots). They will be bundled
              into the Evidence Pack ZIP.
            </div>
            <div style={{ height: 10 }} />
            <div className="row">
              <input
                className="input"
                type="file"
                onChange={(e) => {
                  const f = e.target.files?.[0];
                  if (f) up.mutate(f);
                }}
              />
              <span className="sub">{up.isPending ? "Uploading..." : up.data ? `Saved: ${up.data.name}` : up.error ? String(up.error) : ""}</span>
              <button className="btn" onClick={() => demo.mutate()} disabled={demo.isPending}>
                {demo.isPending ? "Generating..." : "Generate Demo Logs"}
              </button>
              <span className="sub">
                {demo.data ? "Demo logs created (labeled [DEMO])" : ""}
              </span>
            </div>
            <div style={{ height: 10 }} />
            <div className="card" style={{ background: "rgba(255,255,255,0.04)" }}>
              <div className="cardTitle">Evidence Checklist (Required Filenames)</div>
              <table className="table">
                <thead>
                  <tr>
                    <th>Required file</th>
                    <th>Status</th>
                    <th>Description</th>
                  </tr>
                </thead>
                <tbody>
                  {reqs.map((r: any) => (
                    <tr key={r.name}>
                      <td className="mono">{r.name}</td>
                      <td style={{ color: r.present ? "var(--good)" : "var(--muted)" }}>{r.present ? "present" : "missing"}</td>
                      <td className="sub">{r.description}</td>
                    </tr>
                  ))}
                  {reqs.length === 0 ? (
                    <tr>
                      <td colSpan={3} style={{ color: "var(--muted)" }}>
                        Checklist not available
                      </td>
                    </tr>
                  ) : null}
                </tbody>
              </table>
              <div className="sub" style={{ marginTop: 10 }}>
                Use the exact filenames above so the evaluator can verify quickly. Demo logs are only for UI walkthroughs.
              </div>
            </div>

            <table className="table">
              <thead>
                <tr>
                  <th>Name</th>
                  <th>Bytes</th>
                  <th>Download</th>
                </tr>
              </thead>
              <tbody>
                {evidence.slice(0, 30).map((e: any) => (
                  <tr key={e.name}>
                    <td className="mono">{e.name}</td>
                    <td className="mono">{e.size_bytes}</td>
                    <td>
                      <a className="btn" href={`/api/lab5g/evidence/${encodeURIComponent(e.name)}`} target="_blank" rel="noreferrer">
                        Download
                      </a>
                    </td>
                  </tr>
                ))}
                {evidence.length === 0 ? (
                  <tr>
                    <td colSpan={3} style={{ color: "var(--muted)" }}>
                      No evidence uploaded yet
                    </td>
                  </tr>
                ) : null}
              </tbody>
            </table>
          </div>
        </>
      ) : null}

      {tab === "sim" ? (
        <>
          <div className="card">
            <div className="cardTitle">Phase 2: Simulated Attacks (Defensible)</div>
            <div className="sub" style={{ lineHeight: 1.6, maxWidth: 980 }}>
              We demonstrate security scenarios using dataset-driven simulation and controlled jobs. Results are stored as
              run reports and can be audited.
            </div>
            <div style={{ height: 10 }} />
            <div className="grid2">
              <div className="card" style={{ background: "rgba(255,255,255,0.04)" }}>
                <div className="cardTitle">Simulated Attack Scenarios</div>
                <ul className="sub" style={{ margin: 0, paddingLeft: 18, lineHeight: 1.7 }}>
                  {qplan.data?.phase_2?.simulated_attack_scenarios?.map((s: any) => (
                    <li key={s.name}>
                      <span style={{ color: "rgba(255,255,255,0.88)" }}>{s.name}</span>: {s.how_we_simulate}
                    </li>
                  ))}
                </ul>
              </div>
              <div className="card" style={{ background: "rgba(255,255,255,0.04)" }}>
                <div className="cardTitle">Evidence Artifacts</div>
                <ul className="sub" style={{ margin: 0, paddingLeft: 18, lineHeight: 1.7 }}>
                  {qplan.data?.deliverables?.map((d: string) => (
                    <li key={d}>{d}</li>
                  ))}
                </ul>
              </div>
            </div>
          </div>
        </>
      ) : null}

      <div className="card">
        <div className="cardTitle">Experiment Console (Copy-Paste Commands)</div>
        <div className="sub" style={{ lineHeight: 1.6, maxWidth: 980 }}>
          These commands are what you can show in your report as “lab deployment” and “simulated attacks”.
        </div>
        <div style={{ height: 10 }} />
        <div className="grid2">
          {(qcmd.data?.deployment ?? []).map((c: any) => (
            <CodeCard key={c.label} title={c.label} cmd={c.cmd} />
          ))}
          {(qcmd.data?.data_pipeline ?? []).map((c: any) => (
            <CodeCard key={c.label} title={c.label} cmd={c.cmd} />
          ))}
          {(qcmd.data?.simulated_attacks ?? []).map((c: any) => (
            <CodeCard key={c.label} title={c.label} cmd={c.cmd} />
          ))}
        </div>
      </div>

      <div className="card">
        <div className="cardTitle">Generate Demo CSV (Optional)</div>
        <div className="row">
          <button className="btn btnPrimary" onClick={() => m.mutate({ rows: 50000, seed: 42, benignRatio: 0.55 })} disabled={m.isPending}>
            {m.isPending ? "Generating..." : "Generate 50k rows"}
          </button>
          <span className="sub">{m.data ? `Saved: ${m.data.file}` : m.error ? String(m.error) : ""}</span>
        </div>
        <div className="sub" style={{ marginTop: 10, lineHeight: 1.5 }}>
          This produces a synthetic demo dataset for pipelines and UI testing.
        </div>
      </div>

      <div className="card">
        <div className="cardTitle">Exports (Simulated Lab Data)</div>
        <div className="row" style={{ marginBottom: 10 }}>
          <button className="btn btnPrimary" onClick={() => scanLab.mutate()} disabled={scanLab.isPending}>
            {scanLab.isPending ? "Registering..." : "Register Exports as Datasets"}
          </button>
          <span className="sub">
            {scanLab.data ? `Registered ${scanLab.data.count}` : scanLab.error ? String(scanLab.error) : "Adds these CSVs into SQLite so you can run inference/evaluation by dataset id."}
          </span>
        </div>
        <table className="table">
          <thead>
            <tr>
              <th>Name</th>
              <th>Bytes</th>
              <th>Path</th>
            </tr>
          </thead>
          <tbody>
            {(q.data ?? []).slice(0, 30).map((e: any) => (
              <tr key={e.path}>
                <td>{e.name}</td>
                <td className="mono">{e.size_bytes}</td>
                <td className="mono" title={e.path}>
                  {String(e.path).slice(0, 64)}
                </td>
              </tr>
            ))}
            {(q.data ?? []).length === 0 ? (
              <tr>
                <td colSpan={3} style={{ color: "var(--muted)" }}>
                  No exports yet
                </td>
              </tr>
            ) : null}
          </tbody>
        </table>
      </div>
    </div>
  );
}
