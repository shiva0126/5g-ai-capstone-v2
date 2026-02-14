import axios from "axios";

const API_BASE = import.meta.env.VITE_API_BASE ?? "/api";

export const api = axios.create({
  baseURL: API_BASE,
  timeout: 60_000,
});

export type Health = { status?: string; service?: string } & Record<string, unknown>;

export async function getHealth(): Promise<Health> {
  const r = await api.get("/health");
  return r.data;
}

export async function getApi1Health(): Promise<any> {
  const r = await api.get("/api1/health");
  return r.data;
}

export async function getModels(): Promise<any> {
  const r = await api.get("/api1/models");
  return r.data;
}

export async function getTrainingSummary(): Promise<any> {
  const r = await api.get("/training/summary");
  return r.data;
}

export async function listTrainingRuns(limit = 20): Promise<any[]> {
  const r = await api.get("/evidence/training_runs", { params: { limit } });
  return r.data.runs ?? [];
}

export async function listJobs(): Promise<any[]> {
  const r = await api.get("/jobs");
  return r.data.jobs ?? [];
}

export async function getJob(jobId: string): Promise<any> {
  const r = await api.get(`/jobs/${jobId}`);
  return r.data;
}

export async function listRuns(): Promise<any[]> {
  const r = await api.get("/runs");
  return r.data.runs ?? [];
}

export async function getRun(runId: string): Promise<any> {
  const r = await api.get(`/runs/${runId}`);
  return r.data;
}

export async function listDatasets(limit = 500): Promise<any[]> {
  const r = await api.get("/datasets", { params: { limit } });
  return r.data.datasets ?? [];
}

export async function scanDatasets(root: string, maxFiles: number): Promise<any> {
  const r = await api.post("/datasets/scan", null, { params: { root, max_files: maxFiles } });
  return r.data;
}

export async function queueBuildMasterDataset(): Promise<any> {
  const r = await api.post("/jobs/build_master_dataset", null, {
    params: { external_dir: "data/external", out: "data/raw/master_dataset.parquet" },
  });
  return r.data;
}

export async function queueTrainModelZoo(maxLabeled = 120000, seed = 42): Promise<any> {
  const r = await api.post("/jobs/train_model_zoo", null, { params: { max_labeled: maxLabeled, seed } });
  return r.data;
}

export async function queuePredictDataset(datasetId: number, mode: "single" | "all", model?: string): Promise<any> {
  const r = await api.post(`/jobs/predict_dataset/${datasetId}`, null, { params: { mode, model } });
  return r.data;
}

export async function queueEvaluateDataset(datasetId: number, mode: "single" | "all", model?: string): Promise<any> {
  const r = await api.post(`/jobs/evaluate_dataset/${datasetId}`, null, { params: { mode, model } });
  return r.data;
}

export async function createRunFromDataset(datasetId: number, mode: "single" | "all", model?: string): Promise<any> {
  const r = await api.post(`/runs/from_dataset/${datasetId}`, null, { params: { mode, model } });
  return r.data;
}

export async function createEvalRunFromDataset(datasetId: number, mode: "single" | "all", model?: string): Promise<any> {
  const r = await api.post(`/runs/evaluate/from_dataset/${datasetId}`, null, { params: { mode, model } });
  return r.data;
}

export async function createRunUpload(file: File, mode: "single" | "all", model?: string): Promise<any> {
  const fd = new FormData();
  fd.append("file", file, file.name);
  const r = await api.post(`/runs`, fd, {
    params: { mode, model },
    headers: { "Content-Type": "multipart/form-data" },
    timeout: 60 * 60 * 1000,
  });
  return r.data;
}

export async function createEvalRunUpload(file: File, mode: "single" | "all", model?: string): Promise<any> {
  const fd = new FormData();
  fd.append("file", file, file.name);
  const r = await api.post(`/runs/evaluate`, fd, {
    params: { mode, model },
    headers: { "Content-Type": "multipart/form-data" },
    timeout: 60 * 60 * 1000,
  });
  return r.data;
}

export async function queuePredictUpload(file: File, mode: "single" | "all", model?: string): Promise<any> {
  const fd = new FormData();
  fd.append("file", file, file.name);
  const r = await api.post(`/jobs/predict`, fd, {
    params: { mode, model },
    headers: { "Content-Type": "multipart/form-data" },
    timeout: 10 * 60 * 1000,
  });
  return r.data;
}

export async function queueEvaluateUpload(file: File, mode: "single" | "all", model?: string): Promise<any> {
  const fd = new FormData();
  fd.append("file", file, file.name);
  const r = await api.post(`/jobs/evaluate`, fd, {
    params: { mode, model },
    headers: { "Content-Type": "multipart/form-data" },
    timeout: 10 * 60 * 1000,
  });
  return r.data;
}

export async function queuePredictPath(path: string, mode: "single" | "all", model?: string): Promise<any> {
  const r = await api.post(`/jobs/predict_path`, { path }, { params: { mode, model } });
  return r.data;
}

export async function queueEvaluatePath(path: string, mode: "single" | "all", model?: string): Promise<any> {
  const r = await api.post(`/jobs/evaluate_path`, { path }, { params: { mode, model } });
  return r.data;
}
