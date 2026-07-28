import { useEffect, useState } from "react";
import { Activity, GitBranch, Radar, ShieldAlert, Sprout, UserCheck, Server, RefreshCw, Plus, KeyRound, XCircle, RotateCcw, History } from "lucide-react";
import { Header } from "../components/Layout/Header";
import { PageLoader } from "../components/Common/Spinner";
import { floraApi } from "../services/api";
import { FloraAgentRegisterResponse, FloraDashboard, FloraEnrollmentToken, FloraEnrollmentAudit } from "../types";

const EMPTY_POLICY = {
  name: "",
  description: "",
  scope: '{"deployment":"all"}',
  initial_rules: '{"risk":{"high":0.75,"critical":0.85},"actions":["review","hold","block"]}',
  thresholds: '{"fraud_score_high":0.75,"fraud_score_critical":0.85}',
};

const EMPTY_AGENT = {
  name: "",
  agent_type: "transaction_watcher",
  version: "",
  capabilities: '["transaction_scoring"]',
  config: '{"mode":"watch"}',
};

const EMPTY_ENROLLMENT = {
  label: "",
  deployment_id: "",
  max_uses: "1",
  expires_at: "",
  metadata: '{"channel":"install"}',
};

export function Flora() {
  const [data, setData] = useState<FloraDashboard | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [refreshing, setRefreshing] = useState(false);
  const [policyForm, setPolicyForm] = useState(EMPTY_POLICY);
  const [agentForm, setAgentForm] = useState(EMPTY_AGENT);
  const [policyMsg, setPolicyMsg] = useState("");
  const [agentMsg, setAgentMsg] = useState("");
  const [heartbeatMsg, setHeartbeatMsg] = useState("");
  const [enrollmentForm, setEnrollmentForm] = useState(EMPTY_ENROLLMENT);
  const [enrollmentMsg, setEnrollmentMsg] = useState("");
  const [enrollments, setEnrollments] = useState<FloraEnrollmentToken[]>([]);
  const [revokingId, setRevokingId] = useState<string | null>(null);
  const [auditTrails, setAuditTrails] = useState<Record<string, FloraEnrollmentAudit[]>>({});
  const [expandedAudit, setExpandedAudit] = useState<string | null>(null);

  async function fetchData(silent = false) {
    if (!silent) setLoading(true);
    try {
      const res = await floraApi.status();
      setData(res.data);
      const enrollmentRes = await floraApi.enrollments();
      setEnrollments(enrollmentRes.data);
    } catch (err) {
      setError("Failed to load Flora.");
    } finally {
      if (!silent) setLoading(false);
    }
  }

  useEffect(() => {
    fetchData();
  }, []);

  async function refresh() {
    setRefreshing(true);
    await fetchData(true);
    setRefreshing(false);
  }

  async function createPolicy() {
    try {
      await floraApi.createPolicy({
        name: policyForm.name,
        description: policyForm.description || undefined,
        scope: JSON.parse(policyForm.scope),
        initial_rules: JSON.parse(policyForm.initial_rules),
        thresholds: JSON.parse(policyForm.thresholds),
      });
      setPolicyMsg("Policy created.");
      setPolicyForm(EMPTY_POLICY);
      await refresh();
    } catch (err) {
      setPolicyMsg("Policy creation failed.");
    }
  }

  async function createAgent() {
    try {
      const res = await floraApi.registerAgent({
        name: agentForm.name,
        agent_type: agentForm.agent_type,
        version: agentForm.version || undefined,
        capabilities: JSON.parse(agentForm.capabilities),
        config: JSON.parse(agentForm.config),
      });
      const p = res.data as FloraAgentRegisterResponse;
      setAgentMsg(`Agent registered. Key: ${p.agent_key} | Secret: ${p.agent_secret || "N/A"}`);
      setAgentForm(EMPTY_AGENT);
      await refresh();
    } catch (err) {
      setAgentMsg("Agent registration failed.");
    }
  }

  async function createEnrollment() {
    try {
      await floraApi.createEnrollment({
        label: enrollmentForm.label,
        deployment_id: enrollmentForm.deployment_id || undefined,
        max_uses: parseInt(enrollmentForm.max_uses) || 1,
        expires_at: enrollmentForm.expires_at || undefined,
        metadata: JSON.parse(enrollmentForm.metadata),
      });
      setEnrollmentMsg("Enrollment token created.");
      setEnrollmentForm(EMPTY_ENROLLMENT);
      await refresh();
    } catch (err) {
      setEnrollmentMsg("Enrollment token creation failed.");
    }
  }

  async function revokeEnrollment(id: string) {
    setRevokingId(id);
    try {
      await floraApi.revokeEnrollment(id, { reason: "Revoked from UI" });
      setEnrollmentMsg("Enrollment token revoked.");
      await refresh();
    } catch (err) {
      setEnrollmentMsg("Revocation failed.");
    } finally {
      setRevokingId(null);
    }
  }

  async function toggleAudit(enrollmentId: string) {
    if (expandedAudit === enrollmentId) {
      setExpandedAudit(null);
      return;
    }
    try {
      const res = await floraApi.getEnrollmentAudit(enrollmentId);
      setAuditTrails((p) => ({ ...p, [enrollmentId]: res.data }));
      setExpandedAudit(enrollmentId);
    } catch (err) {
      setEnrollmentMsg("Failed to load audit trail.");
    }
  }

  async function sendHeartbeat(agentId: string) {
    try {
      await floraApi.heartbeat(agentId, {
        status: "online",
        health_score: 1,
        details: { source: "flora-ui", note: "manual heartbeat" },
      });
      setHeartbeatMsg("Heartbeat sent.");
      await refresh();
    } catch (err) {
      setHeartbeatMsg("Heartbeat failed.");
    }
  }

  const statusColor = data?.status === "healthy" ? "text-safe" : data?.status === "degraded" ? "text-warning" : "text-fraud";

  return (
    <div className="fade-in pb-10">
      <Header
        title={<span><img src="/flora-logo.png" alt="Flora" className="h-7 w-7 inline object-contain mr-2 -mt-1" />Flora</span>}
        subtitle="FraudSense control plane — tenant-scoped deployments, policies, agents, and actions"
        action={
          <button
            onClick={refresh}
            className="inline-flex items-center gap-2 border border-border px-3 py-2 text-xs uppercase tracking-[0.2em] text-text-primary hover:bg-elevated"
          >
            <RefreshCw size={14} className={refreshing ? "animate-spin" : ""} />
            Refresh
          </button>
        }
      />
      {loading ? (
        <PageLoader />
      ) : (
        <div className="px-6 py-6 space-y-6">
          {error && <div className="border border-fraud text-fraud px-4 py-3 text-sm">{error}</div>}
          <div className="grid grid-cols-1 md:grid-cols-5 gap-3">
            {[
              { label: "Deployments", value: data?.counters.deployments ?? 0, icon: Server },
              { label: "Agents", value: data?.counters.agents ?? 0, icon: Radar },
              { label: "Online", value: data?.counters.online_agents ?? 0, icon: UserCheck },
              { label: "Signals 24h", value: data?.counters.signals_24h ?? 0, icon: Activity },
              { label: "Actions 24h", value: data?.counters.actions_24h ?? 0, icon: ShieldAlert },
            ].map((card) => (
              <div key={card.label} className="border border-border bg-surface p-4">
                <div className="flex items-center justify-between">
                  <div>
                    <p className="text-[10px] uppercase tracking-[0.24em] text-text-muted">{card.label}</p>
                    <p className="font-display text-2xl text-text-primary mt-1">{card.value}</p>
                  </div>
                  <card.icon size={20} className="text-fraud" />
                </div>
              </div>
            ))}
          </div>

          <div className="grid grid-cols-1 xl:grid-cols-3 gap-6">
            <section className="xl:col-span-1 border border-border bg-surface p-5">
              <div className="flex items-center gap-2 mb-4">
                <Sprout size={16} className={statusColor} />
                <h3 className="text-xs uppercase tracking-[0.24em] text-text-muted">Flora Status</h3>
              </div>
              <p className={`font-display text-2xl ${statusColor}`}>{data?.status || "unknown"}</p>
              <p className="text-sm text-text-secondary mt-2">
                Tenant-scoped control plane that routes policy and actions across deployment methods.
              </p>
              <div className="mt-4 space-y-2 text-sm">
                {data?.deployments.map((deployment) => (
                  <div key={deployment.id} className="flex items-center justify-between border border-border px-3 py-2">
                    <span className="text-text-primary">{deployment.name}</span>
                    <span className="text-text-muted uppercase text-[10px] tracking-[0.2em]">{deployment.deployment_type}</span>
                  </div>
                ))}
              </div>
            </section>

            <section className="xl:col-span-1 border border-border bg-surface p-5">
              <div className="flex items-center gap-2 mb-4">
                <KeyRound size={16} className="text-safe" />
                <h3 className="text-xs uppercase tracking-[0.24em] text-text-muted">Enrollment Studio</h3>
              </div>
              <div className="space-y-3">
                <input className="w-full border border-border bg-transparent px-3 py-2 text-sm" placeholder="Installer label" value={enrollmentForm.label} onChange={(e) => setEnrollmentForm((p) => ({ ...p, label: e.target.value }))} />
                <input className="w-full border border-border bg-transparent px-3 py-2 text-sm" placeholder="Deployment ID optional" value={enrollmentForm.deployment_id} onChange={(e) => setEnrollmentForm((p) => ({ ...p, deployment_id: e.target.value }))} />
                <input className="w-full border border-border bg-transparent px-3 py-2 text-sm" placeholder="Max uses (default 1)" type="number" min="1" value={enrollmentForm.max_uses} onChange={(e) => setEnrollmentForm((p) => ({ ...p, max_uses: e.target.value }))} />
                <input className="w-full border border-border bg-transparent px-3 py-2 text-sm" placeholder="Expires at ISO optional" value={enrollmentForm.expires_at} onChange={(e) => setEnrollmentForm((p) => ({ ...p, expires_at: e.target.value }))} />
                <textarea className="w-full border border-border bg-transparent px-3 py-2 text-xs font-mono min-h-[72px]" placeholder="Metadata JSON" value={enrollmentForm.metadata} onChange={(e) => setEnrollmentForm((p) => ({ ...p, metadata: e.target.value }))} />
                <button onClick={createEnrollment} className="inline-flex items-center gap-2 border border-border px-3 py-2 text-xs uppercase tracking-[0.2em] hover:bg-elevated">
                  <Plus size={14} />
                  Create Token
                </button>
                {enrollmentMsg && <p className="text-xs text-text-secondary">{enrollmentMsg}</p>}
              </div>
            </section>

            <section className="xl:col-span-1 border border-border bg-surface p-5">
              <div className="flex items-center gap-2 mb-4">
                <GitBranch size={16} className="text-fraud" />
                <h3 className="text-xs uppercase tracking-[0.24em] text-text-muted">Policy Studio</h3>
              </div>
              <div className="space-y-3">
                <input className="w-full border border-border bg-transparent px-3 py-2 text-sm" placeholder="Policy name" value={policyForm.name} onChange={(e) => setPolicyForm((p) => ({ ...p, name: e.target.value }))} />
                <textarea className="w-full border border-border bg-transparent px-3 py-2 text-sm min-h-[72px]" placeholder="Description" value={policyForm.description} onChange={(e) => setPolicyForm((p) => ({ ...p, description: e.target.value }))} />
                <textarea className="w-full border border-border bg-transparent px-3 py-2 text-xs font-mono min-h-[72px]" placeholder="Scope JSON" value={policyForm.scope} onChange={(e) => setPolicyForm((p) => ({ ...p, scope: e.target.value }))} />
                <textarea className="w-full border border-border bg-transparent px-3 py-2 text-xs font-mono min-h-[72px]" placeholder="Initial rules JSON" value={policyForm.initial_rules} onChange={(e) => setPolicyForm((p) => ({ ...p, initial_rules: e.target.value }))} />
                <textarea className="w-full border border-border bg-transparent px-3 py-2 text-xs font-mono min-h-[72px]" placeholder="Thresholds JSON" value={policyForm.thresholds} onChange={(e) => setPolicyForm((p) => ({ ...p, thresholds: e.target.value }))} />
                <button onClick={createPolicy} className="inline-flex items-center gap-2 border border-border px-3 py-2 text-xs uppercase tracking-[0.2em] hover:bg-elevated">
                  <Plus size={14} />
                  Create Policy
                </button>
                {policyMsg && <p className="text-xs text-text-secondary">{policyMsg}</p>}
              </div>
            </section>

            <section className="xl:col-span-1 border border-border bg-surface p-5">
              <div className="flex items-center gap-2 mb-4">
                <ShieldAlert size={16} className="text-warning" />
                <h3 className="text-xs uppercase tracking-[0.24em] text-text-muted">Agent Studio</h3>
              </div>
              <div className="space-y-3">
                <input className="w-full border border-border bg-transparent px-3 py-2 text-sm" placeholder="Agent name" value={agentForm.name} onChange={(e) => setAgentForm((p) => ({ ...p, name: e.target.value }))} />
                <input className="w-full border border-border bg-transparent px-3 py-2 text-sm" placeholder="Agent type" value={agentForm.agent_type} onChange={(e) => setAgentForm((p) => ({ ...p, agent_type: e.target.value }))} />
                <input className="w-full border border-border bg-transparent px-3 py-2 text-sm" placeholder="Version" value={agentForm.version} onChange={(e) => setAgentForm((p) => ({ ...p, version: e.target.value }))} />
                <textarea className="w-full border border-border bg-transparent px-3 py-2 text-xs font-mono min-h-[72px]" placeholder="Capabilities JSON" value={agentForm.capabilities} onChange={(e) => setAgentForm((p) => ({ ...p, capabilities: e.target.value }))} />
                <textarea className="w-full border border-border bg-transparent px-3 py-2 text-xs font-mono min-h-[72px]" placeholder="Config JSON" value={agentForm.config} onChange={(e) => setAgentForm((p) => ({ ...p, config: e.target.value }))} />
                <button onClick={createAgent} className="inline-flex items-center gap-2 border border-border px-3 py-2 text-xs uppercase tracking-[0.2em] hover:bg-elevated">
                  <Plus size={14} />
                  Register Agent
                </button>
                {agentMsg && <p className="text-xs text-text-secondary">{agentMsg}</p>}
              </div>
            </section>
          </div>

          <section className="border border-border bg-surface p-5">
            <h3 className="text-xs uppercase tracking-[0.24em] text-text-muted mb-4">Enrollment Tokens</h3>
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-3">
              {enrollments.map((enrollment) => (
                <div key={enrollment.id} className="border border-border p-3">
                  <div className="flex items-center justify-between gap-3">
                    <div>
                      <p className="text-sm font-semibold text-text-primary">{enrollment.label}</p>
                      <p className="text-[10px] text-text-muted mt-1 break-all">{enrollment.token}</p>
                    </div>
                    <span className={`text-[10px] uppercase tracking-[0.2em] ${
                      enrollment.status === "active" ? "text-safe" : enrollment.status === "expired" ? "text-warning" : "text-fraud"
                    }`}>{enrollment.status}</span>
                  </div>
                  <div className="mt-3 text-xs text-text-secondary space-y-1">
                    <p>Tenant: {enrollment.tenant_id ?? "global"}</p>
                    <p>Deployment: {enrollment.deployment_id ?? "default"}</p>
                    <p>Uses: {enrollment.use_count}/{enrollment.max_uses}</p>
                    <p>Redeemed: {enrollment.redeemed_at ? "yes" : "no"}</p>
                    {enrollment.revoked_reason && <p>Reason: {enrollment.revoked_reason}</p>}
                    {enrollment.created_by && <p>Created by: {enrollment.created_by}</p>}
                  </div>
                  <div className="flex gap-2 mt-2">
                    {enrollment.status === "active" && (
                      <button
                        onClick={() => revokeEnrollment(enrollment.id)}
                        disabled={revokingId === enrollment.id}
                        className="inline-flex items-center gap-1 border border-fraud text-fraud px-2 py-1 text-[10px] uppercase tracking-[0.2em] hover:bg-fraud/10"
                      >
                        <XCircle size={12} />
                        {revokingId === enrollment.id ? "Revoking..." : "Revoke"}
                      </button>
                    )}
                    <button
                      onClick={() => toggleAudit(enrollment.id)}
                      className="inline-flex items-center gap-1 border border-border px-2 py-1 text-[10px] uppercase tracking-[0.2em] hover:bg-elevated"
                    >
                      <History size={12} />
                      Audit
                    </button>
                  </div>
                  {expandedAudit === enrollment.id && (
                    <div className="mt-2 border-t border-border pt-2 space-y-1">
                      <p className="text-[10px] uppercase tracking-[0.2em] text-text-muted">Audit Trail</p>
                      {(auditTrails[enrollment.id] || []).map((entry) => (
                        <div key={entry.id} className="text-xs text-text-secondary border border-border px-2 py-1">
                          <span className="text-safe">{entry.action}</span> by {entry.actor}
                          {entry.message && <span> — {entry.message}</span>}
                        </div>
                      ))}
                      {!(auditTrails[enrollment.id] || []).length && (
                        <p className="text-xs text-text-muted">No audit entries.</p>
                      )}
                    </div>
                  )}
                </div>
              ))}
            </div>
          </section>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <section className="border border-border bg-surface p-5">
              <h3 className="text-xs uppercase tracking-[0.24em] text-text-muted mb-4">Agents</h3>
              <div className="space-y-3">
                {data?.agents.map((agent) => (
                  <div key={agent.id} className="flex items-center justify-between border border-border px-3 py-2">
                    <div>
                      <p className="text-sm text-text-primary font-semibold">{agent.name}</p>
                      <p className="text-xs text-text-secondary">{agent.agent_type}</p>
                      <p className="text-[10px] text-text-muted mt-1">{agent.agent_key}</p>
                      {agent.has_auth_token && (
                        <p className="text-[10px] text-safe mt-1">Auth configured</p>
                      )}
                    </div>
                    <div className="text-right space-y-1">
                      <p className="text-xs uppercase tracking-[0.2em] text-text-muted">{agent.status}</p>
                      <p className="text-[10px] text-text-secondary">Health {(agent.health_score * 100).toFixed(0)}%</p>
                      <button onClick={() => sendHeartbeat(agent.id)} className="text-[10px] uppercase tracking-[0.2em] text-safe hover:underline">
                        Heartbeat
                      </button>
                    </div>
                  </div>
                ))}
              </div>
              {heartbeatMsg && <p className="text-xs text-text-secondary mt-3">{heartbeatMsg}</p>}
            </section>

            <section className="border border-border bg-surface p-5">
              <h3 className="text-xs uppercase tracking-[0.24em] text-text-muted mb-4">Recent Actions</h3>
              <div className="space-y-3">
                {data?.recent_actions.map((action) => (
                  <div key={action.id} className="border border-border p-3">
                    <div className="flex items-center justify-between">
                      <p className="text-sm font-semibold text-text-primary">{action.action_type}</p>
                      <p className="text-[10px] uppercase tracking-[0.2em] text-text-muted">{action.status}</p>
                    </div>
                    <p className="text-xs text-text-secondary mt-1">{action.reason}</p>
                  </div>
                ))}
              </div>
            </section>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <section className="border border-border bg-surface p-5">
              <h3 className="text-xs uppercase tracking-[0.24em] text-text-muted mb-4">Recent Signals</h3>
              <div className="space-y-3">
                {data?.recent_signals.map((signal) => (
                  <div key={signal.id} className="border border-border px-3 py-2">
                    <div className="flex items-center justify-between">
                      <p className="text-sm text-text-primary font-semibold">{signal.event_type}</p>
                      <p className="text-xs text-text-muted">{signal.source}</p>
                    </div>
                    <p className="text-xs text-text-secondary mt-1">{signal.risk_score.toFixed(2)} risk score</p>
                  </div>
                ))}
              </div>
            </section>

            <section className="border border-border bg-surface p-5">
              <h3 className="text-xs uppercase tracking-[0.24em] text-text-muted mb-4">Recent Audits</h3>
              <div className="space-y-3">
                {data?.recent_audits.map((audit) => (
                  <div key={audit.id} className="border border-border px-3 py-2">
                    <div className="flex items-center justify-between">
                      <p className="text-sm text-text-primary font-semibold">{audit.actor}</p>
                      <p className="text-xs text-text-muted">{audit.status}</p>
                    </div>
                    <p className="text-xs text-text-secondary mt-1">{audit.message}</p>
                  </div>
                ))}
              </div>
            </section>
          </div>
        </div>
      )}
    </div>
  );
}
