import { AxiosInstance } from "axios";

export function createAuthApi(api: AxiosInstance) {
  return {
    login: (email: string, password: string) => api.post("/auth/login", { email, password }),
    register: (data: { email: string; password: string; full_name: string }) =>
      api.post("/auth/register", data),
    me: () => api.get("/auth/me"),
  };
}

export function createTransactionsApi(api: AxiosInstance) {
  return {
    list: (params?: { skip?: number; limit?: number; risk_level?: string; status?: string }) =>
      api.get("/transactions", { params }),
    get: (id: string) => api.get(`/transactions/${id}`),
    score: (tx: Record<string, unknown>) => api.post("/transactions/score", tx),
    batchScore: (transactions: Record<string, unknown>[]) =>
      api.post("/transactions/batch", { transactions }),
  };
}

export function createAlertsApi(api: AxiosInstance) {
  return {
    list: (params?: { skip?: number; limit?: number; status?: string; min_score?: number }) =>
      api.get("/alerts", { params }),
    get: (id: string) => api.get(`/alerts/${id}`),
    resolve: (id: string, data: { status: string; resolution_note?: string; is_fraud_confirmed?: boolean }) =>
      api.post(`/alerts/${id}/resolve`, data),
    stats: () => api.get("/alerts/stats/summary"),
  };
}

export function createCasesApi(api: AxiosInstance) {
  return {
    list: (params?: { skip?: number; limit?: number; status?: string; priority?: string }) =>
      api.get("/cases", { params }),
    get: (id: string) => api.get(`/cases/${id}`),
    create: (data: Record<string, unknown>) => api.post("/cases", data),
    update: (id: string, data: Record<string, unknown>) => api.patch(`/cases/${id}`, data),
    addNote: (id: string, content: string) => api.post(`/cases/${id}/notes`, { content }),
    stats: () => api.get("/cases/stats/summary"),
    analyse: (id: string) => api.post(`/cases/${id}/analyse`),
  };
}

export function createDashboardApi(api: AxiosInstance) {
  return {
    overview: () => api.get("/dashboard/overview"),
    fraudTrend: (days?: number) => api.get("/dashboard/fraud-trend", { params: { days } }),
    riskDistribution: () => api.get("/dashboard/risk-distribution"),
    topMerchants: () => api.get("/dashboard/top-merchants"),
    recentActivity: (limit?: number) => api.get("/dashboard/recent-activity", { params: { limit } }),
  };
}

export function createModelsApi(api: AxiosInstance) {
  return {
    performance: () => api.get("/models/performance"),
    featureImportance: () => api.get("/models/feature-importance"),
    retrain: () => api.post("/models/retrain"),
    history: () => api.get("/models/history"),
    rollback: (versionTag: string) => api.post(`/models/rollback/${versionTag}`),
    evaluationBundles: () => api.get("/models/evaluation/bundles"),
    evaluate: (file: File, bundlePaths: string[], sample?: number, topN: number = 20) => {
      const fd = new FormData();
      fd.append("file", file);
      bundlePaths.forEach((path) => fd.append("bundle_paths", path));
      if (sample) {
        fd.append("sample", String(sample));
      }
      fd.append("top_n", String(topN));
      return api.post("/models/evaluation/run", fd, {
        headers: { "Content-Type": "multipart/form-data" },
      });
    },
  };
}

export function createEntitiesApi(api: AxiosInstance) {
  return {
    list: (params?: { skip?: number; limit?: number; entity_type?: string; flagged_only?: boolean }) =>
      api.get("/entities", { params }),
    get: (id: string) => api.get(`/entities/${id}`),
    network: (id: string, depth?: number) => api.get(`/entities/${id}/network`, { params: { depth } }),
    relationships: (id: string) => api.get(`/entities/${id}/relationships`),
  };
}

export function createUsersApi(api: AxiosInstance) {
  return {
    list: () => api.get("/users"),
    get: (id: string) => api.get(`/users/${id}`),
    create: (data: { email: string; password: string; full_name: string; role: string; tenant_id?: string }) =>
      api.post("/users", data),
    update: (id: string, data: Record<string, unknown>) => api.patch(`/users/${id}`, data),
  };
}

export function createCommunityApi(api: AxiosInstance) {
  return {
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
}

export function createResearchApi(api: AxiosInstance) {
  return {
    matrix: () => api.get("/research/matrix"),
    tactics: () => api.get("/research/tactics"),
    technique: (id: string) => api.get(`/research/techniques/${id}`),
  };
}

export function createBillingApi(api: AxiosInstance) {
  return {
    plans: () => api.get("/billing/plans"),
    subscription: () => api.get("/billing/subscription"),
    checkout: (tier: string) => api.post("/billing/checkout", { tier }),
    portal: () => api.post("/billing/portal"),
    updateBillingInfo: (data: { billing_email: string }) => api.patch("/billing/billing-info", data),
    cancel: () => api.post("/billing/cancel"),
  };
}

export function createTrainingApi(api: AxiosInstance) {
  return {
    overview: () => api.get("/training/overview"),
    upload: (file: File) => {
      const fd = new FormData();
      fd.append("file", file);
      return api.post("/training/upload", fd, {
        headers: { "Content-Type": "multipart/form-data" },
      });
    },
    confirm: (batchId: string, data: { column_mapping: Record<string, string>; trigger_retrain?: boolean }) =>
      api.post(`/training/${batchId}/confirm`, data),
    batches: (params?: { skip?: number; limit?: number }) =>
      api.get("/training/batches", { params }),
    getBatch: (batchId: string) => api.get(`/training/batches/${batchId}`),
    downloadSample: () => `${import.meta.env.VITE_API_URL || ""}/api/v1/training/sample`,
  };
}

export function createIntelligenceApi(api: AxiosInstance) {
  return {
    kgStats: () => api.get("/intelligence/knowledge-graph/stats"),
    kgNetwork: (entityId: string, depth?: number) =>
      api.get(`/intelligence/knowledge-graph/network/${encodeURIComponent(entityId)}`, { params: { depth } }),
    kgPaths: (source: string, target: string, maxDepth?: number) =>
      api.get("/intelligence/knowledge-graph/paths", { params: { source, target, max_depth: maxDepth } }),
    communities: (minSize?: number, algorithm?: string) =>
      api.get("/intelligence/communities", { params: { min_size: minSize, algorithm } }),
    fraudRings: (minSize?: number) =>
      api.get("/intelligence/fraud-rings", { params: { min_size: minSize } }),
    similar: (entityId: string, topK?: number) =>
      api.get(`/intelligence/similar/${encodeURIComponent(entityId)}`, { params: { top_k: topK } }),
    osintEnrich: (entityType: string, entityValue: string) =>
      api.post("/intelligence/osint/enrich", null, { params: { entity_type: entityType, entity_value: entityValue } }),
    osintFindings: (entityType?: string, entityValue?: string) =>
      api.get("/intelligence/osint/findings", { params: { entity_type: entityType, entity_value: entityValue } }),
    campaigns: (minConfidence?: number, maxAgeHours?: number, limit?: number) =>
      api.get("/intelligence/campaigns", { params: { min_confidence: minConfidence, max_age_hours: maxAgeHours, limit } }),
    campaignSummary: () => api.get("/intelligence/campaigns/summary"),
    detectCampaigns: () => api.get("/intelligence/campaigns/detect"),
    leads: (entityId: string, limit?: number) =>
      api.get("/intelligence/leads", { params: { entity_id: entityId, limit } }),
    generateLeads: (entityId: string, entityType?: string) =>
      api.post("/intelligence/leads/generate", null, { params: { entity_id: entityId, entity_type: entityType } }),
  };
}

export function createFloraApi(api: AxiosInstance) {
  return {
    status: () => api.get("/flora/status"),
    deployments: () => api.get("/flora/deployments"),
    enrollments: () => api.get("/flora/enrollments"),
    agents: () => api.get("/flora/agents"),
    policies: () => api.get("/flora/policies"),
    signals: () => api.get("/flora/signals"),
    actions: () => api.get("/flora/actions"),
    audits: () => api.get("/flora/audits"),
    registerAgent: (data: Record<string, unknown>) => api.post("/flora/agents/register", data),
    heartbeat: (agentId: string, data: Record<string, unknown>) => api.post(`/flora/agents/${agentId}/heartbeat`, data),
    ingestSignal: (data: Record<string, unknown>) => api.post("/flora/signals", data),
    createEnrollment: (data: Record<string, unknown>) => api.post("/flora/enrollments", data),
    redeemEnrollment: (data: Record<string, unknown>) => api.post("/flora/enrollments/redeem", data),
    createPolicy: (data: Record<string, unknown>) => api.post("/flora/policies", data),
    updatePolicy: (policyId: string, data: Record<string, unknown>) => api.patch(`/flora/policies/${policyId}`, data),
    addPolicyVersion: (policyId: string, data: Record<string, unknown>) =>
      api.post(`/flora/policies/${policyId}/versions`, data),
    revokeEnrollment: (enrollmentId: string, data?: Record<string, unknown>) =>
      api.post(`/flora/enrollments/${enrollmentId}/revoke`, data || {}),
    getEnrollmentAudit: (enrollmentId: string) =>
      api.get(`/flora/enrollments/${enrollmentId}/audit`),
    agentAuth: (data: Record<string, unknown>) => api.post("/flora/agents/auth", data),
    rotateAgentSecret: (data: Record<string, unknown>) => api.post("/flora/agents/rotate-secret", data),
    disconnectAgent: (agentId: string) => api.post(`/flora/agents/${agentId}/disconnect`),
    // Device endpoints
    listDevices: (params?: Record<string, string>) => api.get("/flora/devices", { params }),
    getDevice: (id: string) => api.get(`/flora/devices/${id}`),
    createDevice: (data: Record<string, unknown>) => api.post("/flora/devices", data),
    updateDevice: (id: string, data: Record<string, unknown>) => api.patch(`/flora/devices/${id}`, data),
    deleteDevice: (id: string) => api.delete(`/flora/devices/${id}`),
    getDeviceHeartbeats: (id: string, limit?: number) => api.get(`/flora/devices/${id}/heartbeats`, { params: { limit } }),
    assignDevicePolicy: (id: string, policy_id: string) => api.post(`/flora/devices/${id}/assign-policy`, { policy_id }),
    // Group endpoints
    listGroups: () => api.get("/flora/groups"),
    getGroup: (id: string) => api.get(`/flora/groups/${id}`),
    createGroup: (data: Record<string, unknown>) => api.post("/flora/groups", data),
    updateGroup: (id: string, data: Record<string, unknown>) => api.patch(`/flora/groups/${id}`, data),
    deleteGroup: (id: string) => api.delete(`/flora/groups/${id}`),
    listGroupMembers: (groupId: string) => api.get(`/flora/groups/${groupId}/members`),
    addGroupMember: (groupId: string, data: Record<string, unknown>) => api.post(`/flora/groups/${groupId}/members`, data),
    removeGroupMember: (groupId: string, memberId: string) => api.delete(`/flora/groups/${groupId}/members/${memberId}`),
    assignGroupPolicy: (groupId: string, policy_id: string) => api.patch(`/flora/groups/${groupId}/policy`, { policy_id }),
  };
}

export function createLeadsApi(api: AxiosInstance) {
  return {
    investigate: (inputType: string, inputValue: string) =>
      api.post("/leads/investigate", null, { params: { input_type: inputType, input_value: inputValue } }),
    verifyBorrower: (data: Record<string, unknown>) => {
      const fd = new FormData();
      for (const [key, value] of Object.entries(data)) {
        if (value instanceof File) {
          fd.append(key, value);
        } else if (value !== undefined && value !== null) {
          fd.append(key, String(value));
        }
      }
      return api.post("/leads/borrower-verification", fd, { headers: { "Content-Type": "multipart/form-data" } });
    },
    deepSearch: (data: { full_name: string; phone: string; photo?: File }) => {
      const fd = new FormData();
      fd.append("full_name", data.full_name);
      fd.append("phone", data.phone);
      if (data.photo) fd.append("photo", data.photo);
      return api.post("/leads/deep-search", fd, { headers: { "Content-Type": "multipart/form-data" } });
    },
    getDeepSearchStatus: (id: string) => api.get(`/leads/deep-search/${id}`),
    list: (params?: { skip?: number; limit?: number; input_type?: string; risk_level?: string }) =>
      api.get("/leads/investigations", { params }),
    get: (id: string) => api.get(`/leads/investigations/${id}`),
  };
}

export function createScreenshotsApi(api: AxiosInstance) {
  return {
    upload: (file: File, notes?: string) => {
      const fd = new FormData();
      fd.append("file", file);
      if (notes) {
        fd.append("notes", notes);
      }
      return api.post("/screenshots/upload", fd, {
        headers: { "Content-Type": "multipart/form-data" },
      });
    },
    pending: (params?: { skip?: number; limit?: number; status_filter?: string }) =>
      api.get("/screenshots/pending", { params }),
    stats: () => api.get("/screenshots/stats"),
    get: (id: string) => api.get(`/screenshots/${id}`),
    annotate: (id: string, fields: Record<string, unknown>) =>
      api.post(`/screenshots/${id}/annotate`, fields),
    reject: (id: string, reason?: string) =>
      api.post(`/screenshots/${id}/reject`, { reason }),
  };
}
