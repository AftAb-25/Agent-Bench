import type {
  BenchmarkReport,
  BenchmarkRun,
  BenchmarkTask,
  ComparisonData,
  FailureAnalysisData,
  ModelConfig,
  ModelValidationResult,
  OverviewData,
  RuntimeSettings,
  TaskExecution,
  TrajectoryDetail,
  UploadedDocument,
} from "./types";

export const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE_URL}/api/v1${path}`, {
    ...init,
    headers: {
      ...(init?.body instanceof FormData ? {} : { "Content-Type": "application/json" }),
      ...(init?.headers || {}),
    },
    cache: "no-store",
  });
  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const body = await res.json();
      if (body?.detail) detail = typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail);
    } catch {
      // ignore json parse error
    }
    throw new Error(detail);
  }
  if (res.status === 204) return undefined as T;
  return res.json() as Promise<T>;
}

export const api = {
  // Health & Settings
  getHealth: () => request<{ status: string; app: string; env: string; database_dialect: string }>("/health"),
  getSettings: () => request<RuntimeSettings>("/settings"),

  // Models
  listModels: () => request<ModelConfig[]>("/models"),
  createModel: (payload: Record<string, unknown>) =>
    request<ModelConfig>("/models", { method: "POST", body: JSON.stringify(payload) }),
  updateModel: (id: string, payload: Record<string, unknown>) =>
    request<ModelConfig>(`/models/${id}`, { method: "PATCH", body: JSON.stringify(payload) }),
  deleteModel: (id: string) =>
    request<void>(`/models/${id}`, { method: "DELETE" }),
  validateModel: (id: string) =>
    request<ModelValidationResult>(`/models/${id}/validate`, { method: "POST" }),

  // Tasks
  listTasks: () => request<BenchmarkTask[]>("/tasks"),
  createTask: (payload: Record<string, unknown>) =>
    request<BenchmarkTask>("/tasks", { method: "POST", body: JSON.stringify(payload) }),
  deleteTask: (id: string) =>
    request<void>(`/tasks/${id}`, { method: "DELETE" }),

  // Documents
  listDocuments: () => request<UploadedDocument[]>("/documents"),
  uploadDocument: (file: File) => {
    const formData = new FormData();
    formData.append("file", file);
    return request<UploadedDocument>("/documents/upload", {
      method: "POST",
      body: formData,
    });
  },
  loadSampleDocuments: () =>
    request<UploadedDocument[]>("/documents/load-samples", { method: "POST" }),
  deleteDocument: (id: string) =>
    request<void>(`/documents/${id}`, { method: "DELETE" }),

  // Benchmarks
  listRuns: () => request<BenchmarkRun[]>("/benchmarks"),
  getRun: (id: string) => request<BenchmarkRun>(`/benchmarks/${id}`),
  createRun: (payload: Record<string, unknown>) =>
    request<BenchmarkRun>("/benchmarks", { method: "POST", body: JSON.stringify(payload) }),
  stopRun: (id: string) =>
    request<{ run_id: string; cancellation_requested: boolean }>(`/benchmarks/${id}/stop`, {
      method: "POST",
    }),
  getStreamUrl: (runId: string) => `${API_BASE_URL}/api/v1/benchmarks/${runId}/stream`,

  // Trajectories
  listExecutions: (params?: Record<string, string>) => {
    const qs = params ? "?" + new URLSearchParams(params).toString() : "";
    return request<TaskExecution[]>(`/trajectories${qs}`);
  },
  getTrajectory: (executionId: string) =>
    request<TrajectoryDetail>(`/trajectories/${executionId}`),

  // Analytics
  getOverview: () => request<OverviewData>("/analytics/overview"),
  getComparison: (params?: Record<string, string>) => {
    const clean = Object.fromEntries(Object.entries(params || {}).filter(([, v]) => Boolean(v)));
    const qs = Object.keys(clean).length ? "?" + new URLSearchParams(clean).toString() : "";
    return request<ComparisonData>(`/analytics/comparison${qs}`);
  },
  getFailures: (params?: Record<string, string>) => {
    const clean = Object.fromEntries(Object.entries(params || {}).filter(([, v]) => Boolean(v)));
    const qs = Object.keys(clean).length ? "?" + new URLSearchParams(clean).toString() : "";
    return request<FailureAnalysisData>(`/analytics/failures${qs}`);
  },

  // Reports
  listReports: () => request<BenchmarkReport[]>("/reports"),
  generateReport: (runId: string, format: "csv" | "json" | "pdf") =>
    request<BenchmarkReport>(`/reports/runs/${runId}/generate?report_format=${format}`, {
      method: "POST",
    }),
  getReportDownloadUrl: (reportId: string) =>
    `${API_BASE_URL}/api/v1/reports/${reportId}/download`,
};
