import axios, { AxiosInstance } from "axios";

const BASE_URL = import.meta.env.VITE_API_URL || "";

const api: AxiosInstance = axios.create({
  baseURL: `${BASE_URL}/api/v1`,
  headers: { "Content-Type": "application/json" },
});

api.interceptors.request.use((config) => {
  const token = localStorage.getItem("fs_token");
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

api.interceptors.response.use(
  (res) => res,
  (err) => {
    if (err.response?.status === 401) {
      localStorage.removeItem("fs_token");
      localStorage.removeItem("fs_user");
      window.location.href = "/community";
    }
    return Promise.reject(err);
  }
);

export const authApi = {
  login: (email: string, password: string) =>
    api.post("/auth/login", { email, password }),
  register: (data: { email: string; password: string; full_name: string }) =>
    api.post("/auth/register", data),
  me: () => api.get("/auth/me"),
};

export const transactionsApi = {
  list: (params?: { skip?: number; limit?: number; risk_level?: string; status?: string }) =>
    api.get("/transactions", { params }),
  get: (id: string) => api.get(`/transactions/${id}`),
  score: (tx: Record<string, unknown>) => api.post("/transactions/score", tx),
  batchScore: (transactions: Record<string, unknown>[]) =>
    api.post("/transactions/batch", { transactions }),
};

export const alertsApi = {
  list: (params?: { skip?: number; limit?: number; status?: string; min_score?: number }) =>
    api.get("/alerts", { params }),
  get: (id: string) => api.get(`/alerts/${id}`),
  resolve: (id: string, data: { status: string; resolution_note?: string; is_fraud_confirmed?: boolean }) =>
    api.post(`/alerts/${id}/resolve`, data),
  stats: () => api.get("/alerts/stats/summary"),
};

export const casesApi = {
  list: (params?: { skip?: number; limit?: number; status?: string; priority?: string }) =>
    api.get("/cases", { params }),
  get: (id: string) => api.get(`/cases/${id}`),
  create: (data: Record<string, unknown>) => api.post("/cases", data),
  update: (id: string, data: Record<string, unknown>) => api.patch(`/cases/${id}`, data),
  addNote: (id: string, content: string) => api.post(`/cases/${id}/notes`, { content }),
  stats: () => api.get("/cases/stats/summary"),
  analyse: (id: string) => api.post(`/cases/${id}/analyse`),
};

export const dashboardApi = {
  overview: () => api.get("/dashboard/overview"),
  fraudTrend: (days?: number) => api.get("/dashboard/fraud-trend", { params: { days } }),
  riskDistribution: () => api.get("/dashboard/risk-distribution"),
  topMerchants: () => api.get("/dashboard/top-merchants"),
  recentActivity: (limit?: number) => api.get("/dashboard/recent-activity", { params: { limit } }),
};

export const modelsApi = {
  performance: () => api.get("/models/performance"),
  featureImportance: () => api.get("/models/feature-importance"),
  retrain: () => api.post("/models/retrain"),
};

export const entitiesApi = {
  list: (params?: { skip?: number; limit?: number; entity_type?: string; flagged_only?: boolean }) =>
    api.get("/entities", { params }),
  get: (id: string) => api.get(`/entities/${id}`),
  network: (id: string, depth?: number) => api.get(`/entities/${id}/network`, { params: { depth } }),
  relationships: (id: string) => api.get(`/entities/${id}/relationships`),
};

export const usersApi = {
  list: () => api.get("/users"),
  get: (id: string) => api.get(`/users/${id}`),
  create: (data: { email: string; password: string; full_name: string; role: string; tenant_id?: string }) =>
    api.post("/users", data),
  update: (id: string, data: Record<string, unknown>) => api.patch(`/users/${id}`, data),
};

export const communityApi = {
  stats: () => api.get("/community/stats"),
  listReports: (params?: { skip?: number; limit?: number; category?: string }) =>
    api.get("/community/reports", { params }),
  submitReport: (data: Record<string, unknown>) => api.post("/community/reports", data),
  uploadEvidence: (reportId: string, file: File) => {
    const fd = new FormData();
    fd.append("file", file);
    return api.post(`/community/reports/${reportId}/upload`, fd, {
      headers: { "Content-Type": "multipart/form-data" },
    });
  },
  upvote: (reportId: string) => api.post(`/community/reports/${reportId}/upvote`),
  lookup: (phoneNumber: string) => api.get(`/community/lookup/${encodeURIComponent(phoneNumber)}`),
  createApiKey: (data: { name: string; email: string; tier: string }) =>
    api.post("/community/keys", data),
  myKeyUsage: (apiKey: string) =>
    api.get("/community/keys/me", { headers: { "X-API-Key": apiKey } }),
  moderationStats: () => api.get("/community/moderation/stats"),
  moderationReports: (params?: { skip?: number; limit?: number; status?: string }) =>
    api.get("/community/moderation/reports", { params }),
  reviewReport: (id: string, data: { status: string; review_notes?: string }) =>
    api.patch(`/community/moderation/reports/${id}`, data),
  listKeys: () => api.get("/community/moderation/keys"),
  updateKey: (id: string, data: { is_active?: boolean; tier?: string; daily_limit?: number }) =>
    api.patch(`/community/moderation/keys/${id}`, data),
};

export default api;
