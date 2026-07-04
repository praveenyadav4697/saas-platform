// Thin API client. Every method returns JSON; the caller decides what to do on error.

const BASE = process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const r = await fetch(`${BASE}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers || {}),
    },
    cache: "no-store",
  });
  if (!r.ok) {
    const text = await r.text().catch(() => "");
    throw new Error(`${r.status} ${r.statusText}: ${text}`);
  }
  return r.json();
}

export const api = {
  base: BASE,

  // meta
  settings: () => request<any>("/api/settings"),
  health: () => request<any>("/health"),

  // profile
  getProfile: () => request<any>("/api/profile"),
  updatePreferences: (p: any) =>
    request<any>("/api/profile/preferences", { method: "PATCH", body: JSON.stringify(p) }),

  // resume
  uploadResume: async (file: File) => {
    const fd = new FormData();
    fd.append("file", file);
    const r = await fetch(`${BASE}/api/resume/upload`, { method: "POST", body: fd });
    if (!r.ok) throw new Error(await r.text());
    return r.json();
  },
  listResumeVersions: (jobId?: string) =>
    request<any[]>(`/api/resume/versions${jobId ? `?job_id=${jobId}` : ""}`),

  // sources
  listSources: (enabledOnly = false) =>
    request<any[]>(`/api/sources${enabledOnly ? "?enabled_only=true" : ""}`),
  createSource: (s: any) => request<any>("/api/sources", { method: "POST", body: JSON.stringify(s) }),
  updateSource: (id: string, s: any) =>
    request<any>(`/api/sources/${id}`, { method: "PATCH", body: JSON.stringify(s) }),
  deleteSource: (id: string) => request<any>(`/api/sources/${id}`, { method: "DELETE" }),
  pollSource: (id: string) => request<any>(`/api/sources/${id}/poll`, { method: "POST" }),

  // jobs
  listJobs: (params: { min_overall?: number; priority?: string; limit?: number; offset?: number } = {}) => {
    const qs = new URLSearchParams();
    if (params.min_overall !== undefined) qs.set("min_overall", String(params.min_overall));
    if (params.priority) qs.set("priority", params.priority);
    if (params.limit) qs.set("limit", String(params.limit));
    if (params.offset) qs.set("offset", String(params.offset));
    return request<{ items: any[]; total: number }>(`/api/jobs?${qs}`);
  },
  ingestJob: (body: { url?: string; description?: string; company?: string; title?: string; location?: string }) =>
    request<any>("/api/jobs/ingest", { method: "POST", body: JSON.stringify(body) }),
  getJob: (id: string) => request<any>(`/api/jobs/${id}`),
  rematchJob: (id: string) => request<any>(`/api/jobs/${id}/rematch`, { method: "POST" }),
  tailorJob: (id: string) => request<any>(`/api/jobs/${id}/tailor`, { method: "POST" }),
  coverLetterJob: (id: string, style = "formal") =>
    request<any>(`/api/jobs/${id}/cover-letter?style=${style}`, { method: "POST" }),

  // applications
  listApplications: () => request<any[]>("/api/applications"),
  createApplication: (job_id: string) =>
    request<any>("/api/applications", { method: "POST", body: JSON.stringify({ job_id }) }),
  patchApplication: (id: string, patch: any) =>
    request<any>(`/api/applications/${id}`, { method: "PATCH", body: JSON.stringify(patch) }),
  applicationEvents: (id: string) => request<any[]>(`/api/applications/${id}/events`),
  prepareApplication: (id: string) => request<any>(`/api/applications/${id}/prepare`, { method: "POST" }),
  submitApplication: (id: string) => request<any>(`/api/applications/${id}/submit`, { method: "POST" }),

  // interview
  getInterviewPrep: (appId: string) => request<any>(`/api/interview/${appId}`),

  // dashboard
  dashboardSummary: () => request<any>("/api/dashboard/summary"),
};
