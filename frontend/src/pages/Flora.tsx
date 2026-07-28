import { useEffect, useState } from "react";
import { Activity, Radar, ShieldAlert, Sprout, UserCheck, Server, RefreshCw, Plus, KeyRound, XCircle, History, Monitor, Layers, MonitorDown, Smartphone, Globe, HardDrive, Wifi, MapPin, Trash2, Edit3 } from "lucide-react";
import { Header } from "../components/Layout/Header";
import { PageLoader } from "../components/Common/Spinner";
import { floraApi } from "../services/api";
import { FloraAgentRegisterResponse, FloraDashboard, FloraEnrollmentToken, FloraEnrollmentAudit, FloraDevice, FloraGroup, FloraGroupMember } from "../types";

type TabId = "dashboard" | "devices" | "agents" | "groups";

const TABS: { id: TabId; label: string; icon: typeof Monitor }[] = [
  { id: "dashboard", label: "Dashboard", icon: Monitor },
  { id: "devices", label: "Devices", icon: MonitorDown },
  { id: "agents", label: "Agents", icon: Radar },
  { id: "groups", label: "Groups", icon: Layers },
];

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

const EMPTY_DEVICE = {
  device_name: "",
  device_type: "desktop",
  os: "",
  os_version: "",
  ip_address: "",
};

const EMPTY_GROUP = {
  name: "",
  description: "",
};

function DeviceIcon({ type }: { type: string }) {
  switch (type) {
    case "mobile": return <Smartphone size={14} className="text-safe" />;
    case "server": return <Server size={14} className="text-warning" />;
    case "pos": case "atm": return <Monitor size={14} className="text-fraud" />;
    default: return <MonitorDown size={14} className="text-text-primary" />;
  }
}

export function Flora() {
  const [activeTab, setActiveTab] = useState<TabId>("dashboard");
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

  const [deviceForm, setDeviceForm] = useState(EMPTY_DEVICE);
  const [devices, setDevices] = useState<FloraDevice[]>([]);
  const [deviceMsg, setDeviceMsg] = useState("");

  const [groupForm, setGroupForm] = useState(EMPTY_GROUP);
  const [groups, setGroups] = useState<FloraGroup[]>([]);
  const [groupMsg, setGroupMsg] = useState("");
  const [groupMembers, setGroupMembers] = useState<Record<string, FloraGroupMember[]>>({});
  const [expandedGroup, setExpandedGroup] = useState<string | null>(null);
  const [addMemberForm, setAddMemberForm] = useState<Record<string, { agent_id: string; device_id: string }>>({});

  const [selectedDevice, setSelectedDevice] = useState<FloraDevice | null>(null);
  const [deviceHeartbeats, setDeviceHeartbeats] = useState<Record<string, unknown>[]>([]);

  async function fetchData(silent = false) {
    if (!silent) setLoading(true);
    try {
      const res = await floraApi.status();
      setData(res.data);
      const enrollmentRes = await floraApi.enrollments();
      setEnrollments(enrollmentRes.data);
      const devicesRes = await floraApi.listDevices();
      setDevices(devicesRes.data);
      const groupsRes = await floraApi.listGroups();
      setGroups(groupsRes.data);
    } catch (err) {
      setError("Failed to load Flora.");
    } finally {
      if (!silent) setLoading(false);
    }
  }

  useEffect(() => { fetchData(); }, []);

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
    } catch { setPolicyMsg("Policy creation failed."); }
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
    } catch { setAgentMsg("Agent registration failed."); }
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
    } catch { setEnrollmentMsg("Enrollment token creation failed."); }
  }

  async function revokeEnrollment(id: string) {
    setRevokingId(id);
    try {
      await floraApi.revokeEnrollment(id, { reason: "Revoked from UI" });
      setEnrollmentMsg("Enrollment token revoked.");
      await refresh();
    } catch { setEnrollmentMsg("Revocation failed."); }
    finally { setRevokingId(null); }
  }

  async function toggleAudit(enrollmentId: string) {
    if (expandedAudit === enrollmentId) { setExpandedAudit(null); return; }
    try {
      const res = await floraApi.getEnrollmentAudit(enrollmentId);
      setAuditTrails((p) => ({ ...p, [enrollmentId]: res.data }));
      setExpandedAudit(enrollmentId);
    } catch { setEnrollmentMsg("Failed to load audit trail."); }
  }

  async function sendHeartbeat(agentId: string) {
    try {
      await floraApi.heartbeat(agentId, {
        status: "online", health_score: 1,
        details: { source: "flora-ui", note: "manual heartbeat" },
      });
      setHeartbeatMsg("Heartbeat sent.");
      await refresh();
    } catch { setHeartbeatMsg("Heartbeat failed."); }
  }

  async function createDevice() {
    try {
      await floraApi.createDevice(deviceForm);
      setDeviceMsg("Device registered.");
      setDeviceForm(EMPTY_DEVICE);
      await refresh();
    } catch { setDeviceMsg("Device registration failed."); }
  }

  async function deleteDevice(id: string) {
    try {
      await floraApi.deleteDevice(id);
      setDeviceMsg("Device removed.");
      await refresh();
    } catch { setDeviceMsg("Failed to remove device."); }
  }

  async function viewDevice(id: string) {
    try {
      const res = await floraApi.getDevice(id);
      setSelectedDevice(res.data);
      const hb = await floraApi.getDeviceHeartbeats(id, 20);
      setDeviceHeartbeats(hb.data);
    } catch { setDeviceMsg("Failed to load device."); }
  }

  async function createGroup() {
    try {
      await floraApi.createGroup(groupForm);
      setGroupMsg("Group created.");
      setGroupForm(EMPTY_GROUP);
      await refresh();
    } catch { setGroupMsg("Group creation failed."); }
  }

  async function deleteGroup(id: string) {
    try {
      await floraApi.deleteGroup(id);
      setGroupMsg("Group deleted.");
      await refresh();
    } catch { setGroupMsg("Failed to delete group."); }
  }

  async function toggleGroupMembers(groupId: string) {
    if (expandedGroup === groupId) { setExpandedGroup(null); return; }
    try {
      const res = await floraApi.listGroupMembers(groupId);
      setGroupMembers((p) => ({ ...p, [groupId]: res.data }));
      setExpandedGroup(groupId);
    } catch { setGroupMsg("Failed to load members."); }
  }

  async function addMember(groupId: string) {
    const form = addMemberForm[groupId] || { agent_id: "", device_id: "" };
    const data: Record<string, string> = {};
    if (form.agent_id) data.agent_id = form.agent_id;
    if (form.device_id) data.device_id = form.device_id;
    if (!Object.keys(data).length) return;
    try {
      await floraApi.addGroupMember(groupId, data);
      setGroupMsg("Member added.");
      setAddMemberForm((p) => ({ ...p, [groupId]: { agent_id: "", device_id: "" } }));
      await toggleGroupMembers(groupId);
    } catch { setGroupMsg("Failed to add member."); }
  }

  async function removeMember(groupId: string, memberId: string) {
    try {
      await floraApi.removeGroupMember(groupId, memberId);
      setGroupMsg("Member removed.");
      await toggleGroupMembers(groupId);
    } catch { setGroupMsg("Failed to remove member."); }
  }

  const statusColor = data?.status === "healthy" ? "text-safe" : data?.status === "degraded" ? "text-warning" : "text-fraud";

  return (
    <div className="fade-in pb-10">
      <Header
        title={<span><img src="/flora-logo.png" alt="Flora" className="h-7 w-7 inline object-contain mr-2 -mt-1" />Flora</span>}
        subtitle="FraudSense control plane — device management, agents, policies, and deployment orchestration"
        action={
          <button onClick={refresh}
            className="inline-flex items-center gap-2 border border-border px-3 py-2 text-xs uppercase tracking-[0.2em] text-text-primary hover:bg-elevated"
          >
            <RefreshCw size={14} className={refreshing ? "animate-spin" : ""} />
            Refresh
          </button>
        }
      />

      <div className="px-6 py-4 border-b border-border flex gap-6">
        {TABS.map((tab) => (
          <button key={tab.id} onClick={() => setActiveTab(tab.id)}
            className={`flex items-center gap-2 text-xs uppercase tracking-[0.2em] pb-2 border-b-2 transition-colors ${
              activeTab === tab.id
                ? "border-fraud text-text-primary"
                : "border-transparent text-text-muted hover:text-text-secondary"
            }`}
          >
            <tab.icon size={14} />
            {tab.label}
          </button>
        ))}
      </div>

      {loading ? <PageLoader /> : (
        <div className="px-6 py-6 space-y-6">
          {error && <div className="border border-fraud text-fraud px-4 py-3 text-sm">{error}</div>}

          {activeTab === "dashboard" && (
            <>
              <div className="grid grid-cols-1 md:grid-cols-7 gap-3">
                {[
                  { label: "Deployments", value: data?.counters.deployments ?? 0, icon: Server },
                  { label: "Devices", value: data?.counters.devices ?? 0, icon: MonitorDown },
                  { label: "Online Devices", value: data?.counters.online_devices ?? 0, icon: Wifi },
                  { label: "Agents", value: data?.counters.agents ?? 0, icon: Radar },
                  { label: "Online Agents", value: data?.counters.online_agents ?? 0, icon: UserCheck },
                  { label: "Groups", value: data?.counters.groups ?? 0, icon: Layers },
                  { label: "Signals 24h", value: data?.counters.signals_24h ?? 0, icon: Activity },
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
                    Control plane for device groups, agent orchestration, and policy routing.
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
                      <Plus size={14} /> Create Token
                    </button>
                    {enrollmentMsg && <p className="text-xs text-text-secondary">{enrollmentMsg}</p>}
                  </div>
                </section>

                <section className="xl:col-span-1 border border-border bg-surface p-5">
                  <div className="flex items-center gap-2 mb-4">
                    <Layers size={16} className="text-fraud" />
                    <h3 className="text-xs uppercase tracking-[0.24em] text-text-muted">Policy Studio</h3>
                  </div>
                  <div className="space-y-3">
                    <input className="w-full border border-border bg-transparent px-3 py-2 text-sm" placeholder="Policy name" value={policyForm.name} onChange={(e) => setPolicyForm((p) => ({ ...p, name: e.target.value }))} />
                    <textarea className="w-full border border-border bg-transparent px-3 py-2 text-sm min-h-[72px]" placeholder="Description" value={policyForm.description} onChange={(e) => setPolicyForm((p) => ({ ...p, description: e.target.value }))} />
                    <textarea className="w-full border border-border bg-transparent px-3 py-2 text-xs font-mono min-h-[72px]" placeholder="Scope JSON" value={policyForm.scope} onChange={(e) => setPolicyForm((p) => ({ ...p, scope: e.target.value }))} />
                    <textarea className="w-full border border-border bg-transparent px-3 py-2 text-xs font-mono min-h-[72px]" placeholder="Initial rules JSON" value={policyForm.initial_rules} onChange={(e) => setPolicyForm((p) => ({ ...p, initial_rules: e.target.value }))} />
                    <textarea className="w-full border border-border bg-transparent px-3 py-2 text-xs font-mono min-h-[72px]" placeholder="Thresholds JSON" value={policyForm.thresholds} onChange={(e) => setPolicyForm((p) => ({ ...p, thresholds: e.target.value }))} />
                    <button onClick={createPolicy} className="inline-flex items-center gap-2 border border-border px-3 py-2 text-xs uppercase tracking-[0.2em] hover:bg-elevated">
                      <Plus size={14} /> Create Policy
                    </button>
                    {policyMsg && <p className="text-xs text-text-secondary">{policyMsg}</p>}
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
                          <button onClick={() => revokeEnrollment(enrollment.id)} disabled={revokingId === enrollment.id}
                            className="inline-flex items-center gap-1 border border-fraud text-fraud px-2 py-1 text-[10px] uppercase tracking-[0.2em] hover:bg-fraud/10"
                          >
                            <XCircle size={12} /> {revokingId === enrollment.id ? "Revoking..." : "Revoke"}
                          </button>
                        )}
                        <button onClick={() => toggleAudit(enrollment.id)}
                          className="inline-flex items-center gap-1 border border-border px-2 py-1 text-[10px] uppercase tracking-[0.2em] hover:bg-elevated"
                        >
                          <History size={12} /> Audit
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
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              </section>
            </>
          )}

          {activeTab === "devices" && (
            <>
              {deviceMsg && <p className="text-xs text-text-secondary border border-border px-3 py-2">{deviceMsg}</p>}
              <div className="grid grid-cols-1 xl:grid-cols-3 gap-6">
                <section className="xl:col-span-1 border border-border bg-surface p-5">
                  <div className="flex items-center gap-2 mb-4">
                    <Plus size={16} className="text-safe" />
                    <h3 className="text-xs uppercase tracking-[0.24em] text-text-muted">Register Device</h3>
                  </div>
                  <div className="space-y-3">
                    <input className="w-full border border-border bg-transparent px-3 py-2 text-sm" placeholder="Device name" value={deviceForm.device_name} onChange={(e) => setDeviceForm((p) => ({ ...p, device_name: e.target.value }))} />
                    <select className="w-full border border-border bg-transparent px-3 py-2 text-sm" value={deviceForm.device_type} onChange={(e) => setDeviceForm((p) => ({ ...p, device_type: e.target.value }))}>
                      <option value="desktop">Desktop</option>
                      <option value="mobile">Mobile</option>
                      <option value="server">Server</option>
                      <option value="edge">Edge</option>
                      <option value="pos">POS Terminal</option>
                      <option value="atm">ATM</option>
                    </select>
                    <input className="w-full border border-border bg-transparent px-3 py-2 text-sm" placeholder="OS (e.g. Windows 11, Android 14)" value={deviceForm.os} onChange={(e) => setDeviceForm((p) => ({ ...p, os: e.target.value }))} />
                    <input className="w-full border border-border bg-transparent px-3 py-2 text-sm" placeholder="OS version" value={deviceForm.os_version} onChange={(e) => setDeviceForm((p) => ({ ...p, os_version: e.target.value }))} />
                    <input className="w-full border border-border bg-transparent px-3 py-2 text-sm" placeholder="IP address" value={deviceForm.ip_address} onChange={(e) => setDeviceForm((p) => ({ ...p, ip_address: e.target.value }))} />
                    <button onClick={createDevice} className="inline-flex items-center gap-2 border border-border px-3 py-2 text-xs uppercase tracking-[0.2em] hover:bg-elevated">
                      <Plus size={14} /> Register Device
                    </button>
                  </div>
                </section>

                <section className="xl:col-span-2 border border-border bg-surface p-5">
                  <h3 className="text-xs uppercase tracking-[0.24em] text-text-muted mb-4">Devices ({devices.length})</h3>
                  <div className="space-y-3 max-h-[600px] overflow-y-auto">
                    {devices.map((device) => (
                      <div key={device.id} className="border border-border p-3">
                        <div className="flex items-center justify-between">
                          <div className="flex items-center gap-2">
                            <DeviceIcon type={device.device_type} />
                            <div>
                              <p className="text-sm font-semibold text-text-primary">{device.device_name}</p>
                              <p className="text-[10px] text-text-muted">{device.device_type}{device.os ? ` · ${device.os}` : ""}{device.os_version ? ` ${device.os_version}` : ""}</p>
                            </div>
                          </div>
                          <div className="flex items-center gap-2">
                            <span className={`text-[10px] px-2 py-0.5 rounded-full ${
                              device.is_active ? "bg-safe/10 text-safe" : "bg-fraud/10 text-fraud"
                            }`}>
                              {device.is_active ? "active" : "inactive"}
                            </span>
                            <button onClick={() => viewDevice(device.id)}
                              className="text-[10px] uppercase tracking-[0.2em] text-safe hover:underline">
                              View
                            </button>
                            <button onClick={() => deleteDevice(device.id)}
                              className="text-[10px] uppercase tracking-[0.2em] text-fraud hover:underline">
                              <Trash2 size={12} />
                            </button>
                          </div>
                        </div>
                        <div className="mt-2 flex flex-wrap gap-3 text-[10px] text-text-muted">
                          {device.ip_address && <span className="flex items-center gap-1"><Wifi size={10} />{device.ip_address}</span>}
                          {device.last_location && <span className="flex items-center gap-1"><MapPin size={10} />{device.last_location}</span>}
                          <span>Registered: {new Date(device.registered_at).toLocaleDateString()}</span>
                          {device.last_seen_at && <span>Last seen: {new Date(device.last_seen_at).toLocaleString()}</span>}
                        </div>
                      </div>
                    ))}
                  </div>
                </section>
              </div>

              {selectedDevice && (
                <div className="border border-border bg-surface p-5">
                  <div className="flex items-center justify-between mb-4">
                    <h3 className="text-xs uppercase tracking-[0.24em] text-text-muted">Device Detail: {selectedDevice.device_name}</h3>
                    <button onClick={() => setSelectedDevice(null)} className="text-[10px] uppercase text-fraud hover:underline">Close</button>
                  </div>
                  <div className="grid grid-cols-2 lg:grid-cols-4 gap-4 text-sm">
                    <div><p className="text-text-muted text-[10px] uppercase">Type</p><p className="text-text-primary">{selectedDevice.device_type}</p></div>
                    <div><p className="text-text-muted text-[10px] uppercase">OS</p><p className="text-text-primary">{selectedDevice.os || "—"} {selectedDevice.os_version || ""}</p></div>
                    <div><p className="text-text-muted text-[10px] uppercase">IP</p><p className="text-text-primary">{selectedDevice.ip_address || "—"}</p></div>
                    <div><p className="text-text-muted text-[10px] uppercase">Location</p><p className="text-text-primary">{selectedDevice.last_location || "—"}</p></div>
                    <div><p className="text-text-muted text-[10px] uppercase">Status</p><p className={selectedDevice.is_active ? "text-safe" : "text-fraud"}>{selectedDevice.is_active ? "Active" : "Inactive"}</p></div>
                    <div><p className="text-text-muted text-[10px] uppercase">Registered</p><p className="text-text-primary">{new Date(selectedDevice.registered_at).toLocaleString()}</p></div>
                    <div><p className="text-text-muted text-[10px] uppercase">Last Seen</p><p className="text-text-primary">{selectedDevice.last_seen_at ? new Date(selectedDevice.last_seen_at).toLocaleString() : "—"}</p></div>
                  </div>
                  {deviceHeartbeats.length > 0 && (
                    <div className="mt-4">
                      <p className="text-[10px] uppercase tracking-[0.2em] text-text-muted mb-2">Recent Heartbeats</p>
                      <div className="space-y-1 max-h-[200px] overflow-y-auto">
                        {deviceHeartbeats.map((hb: Record<string, unknown>, i) => (
                          <div key={i} className="text-xs text-text-secondary border border-border px-2 py-1 flex justify-between">
                            <span className="text-safe">{String(hb.status)}</span>
                            <span>Health: {Number(hb.health_score).toFixed(2)}</span>
                            <span>{hb.observed_at ? new Date(String(hb.observed_at)).toLocaleString() : ""}</span>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}
                </div>
              )}
            </>
          )}

          {activeTab === "agents" && (
            <>
              <div className="grid grid-cols-1 xl:grid-cols-3 gap-6">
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
                      <Plus size={14} /> Register Agent
                    </button>
                    {agentMsg && <p className="text-xs text-text-secondary">{agentMsg}</p>}
                  </div>
                </section>

                <section className="xl:col-span-2 border border-border bg-surface p-5">
                  <h3 className="text-xs uppercase tracking-[0.24em] text-text-muted mb-4">Agents ({data?.agents.length ?? 0})</h3>
                  <div className="space-y-3 max-h-[600px] overflow-y-auto">
                    {data?.agents.map((agent) => (
                      <div key={agent.id} className="flex items-center justify-between border border-border px-3 py-2">
                        <div>
                          <p className="text-sm text-text-primary font-semibold">{agent.name}</p>
                          <p className="text-xs text-text-secondary">{agent.agent_type}</p>
                          <p className="text-[10px] text-text-muted mt-1">{agent.agent_key}</p>
                          {agent.has_auth_token && <p className="text-[10px] text-safe mt-1">Auth configured</p>}
                          {agent.device_id && <p className="text-[10px] text-text-muted">Device: {agent.device_id}</p>}
                        </div>
                        <div className="text-right space-y-1">
                          <p className="text-xs uppercase tracking-[0.2em] text-text-muted">{agent.status}</p>
                          <p className="text-[10px] text-text-secondary">Health {(agent.health_score * 100).toFixed(0)}%</p>
                          <button onClick={() => sendHeartbeat(agent.id)} className="text-[10px] uppercase tracking-[0.2em] text-safe hover:underline">Heartbeat</button>
                        </div>
                      </div>
                    ))}
                  </div>
                  {heartbeatMsg && <p className="text-xs text-text-secondary mt-3">{heartbeatMsg}</p>}
                </section>
              </div>
            </>
          )}

          {activeTab === "groups" && (
            <>
              {groupMsg && <p className="text-xs text-text-secondary border border-border px-3 py-2">{groupMsg}</p>}
              <div className="grid grid-cols-1 xl:grid-cols-3 gap-6">
                <section className="xl:col-span-1 border border-border bg-surface p-5">
                  <div className="flex items-center gap-2 mb-4">
                    <Plus size={16} className="text-safe" />
                    <h3 className="text-xs uppercase tracking-[0.24em] text-text-muted">Create Group</h3>
                  </div>
                  <div className="space-y-3">
                    <input className="w-full border border-border bg-transparent px-3 py-2 text-sm" placeholder="Group name" value={groupForm.name} onChange={(e) => setGroupForm((p) => ({ ...p, name: e.target.value }))} />
                    <textarea className="w-full border border-border bg-transparent px-3 py-2 text-sm min-h-[72px]" placeholder="Description" value={groupForm.description} onChange={(e) => setGroupForm((p) => ({ ...p, description: e.target.value }))} />
                    <button onClick={createGroup} className="inline-flex items-center gap-2 border border-border px-3 py-2 text-xs uppercase tracking-[0.2em] hover:bg-elevated">
                      <Plus size={14} /> Create Group
                    </button>
                  </div>
                </section>

                <section className="xl:col-span-2 border border-border bg-surface p-5">
                  <h3 className="text-xs uppercase tracking-[0.24em] text-text-muted mb-4">Groups ({groups.length})</h3>
                  <div className="space-y-3 max-h-[600px] overflow-y-auto">
                    {groups.map((group) => (
                      <div key={group.id} className="border border-border p-3">
                        <div className="flex items-center justify-between">
                          <div>
                            <p className="text-sm font-semibold text-text-primary">{group.name}</p>
                            {group.description && <p className="text-xs text-text-secondary mt-1">{group.description}</p>}
                          </div>
                          <div className="flex items-center gap-3">
                            <span className="text-[10px] text-text-muted">{group.member_count} members</span>
                            {group.policy_id && <span className="text-[10px] text-safe">Policy assigned</span>}
                            <button onClick={() => toggleGroupMembers(group.id)}
                              className="text-[10px] uppercase tracking-[0.2em] text-safe hover:underline">
                              {expandedGroup === group.id ? "Close" : "Members"}
                            </button>
                            <button onClick={() => deleteGroup(group.id)}
                              className="text-[10px] uppercase tracking-[0.2em] text-fraud hover:underline">
                              <Trash2 size={12} />
                            </button>
                          </div>
                        </div>
                        {expandedGroup === group.id && (
                          <div className="mt-3 border-t border-border pt-3">
                            <div className="flex gap-2 mb-3">
                              <input className="flex-1 border border-border bg-transparent px-2 py-1 text-xs" placeholder="Agent ID"
                                value={(addMemberForm[group.id]?.agent_id || "")}
                                onChange={(e) => setAddMemberForm((p) => ({ ...p, [group.id]: { ...p[group.id], agent_id: e.target.value, device_id: p[group.id]?.device_id || "" } }))} />
                              <input className="flex-1 border border-border bg-transparent px-2 py-1 text-xs" placeholder="Device ID"
                                value={(addMemberForm[group.id]?.device_id || "")}
                                onChange={(e) => setAddMemberForm((p) => ({ ...p, [group.id]: { ...p[group.id], device_id: e.target.value, agent_id: p[group.id]?.agent_id || "" } }))} />
                              <button onClick={() => addMember(group.id)}
                                className="border border-border px-2 py-1 text-[10px] uppercase tracking-[0.2em] hover:bg-elevated">
                                Add
                              </button>
                            </div>
                            <div className="space-y-1">
                              {(groupMembers[group.id] || []).map((member) => (
                                <div key={member.id} className="flex items-center justify-between border border-border px-2 py-1 text-xs">
                                  <span className="text-text-secondary">
                                    {member.agent_id ? `Agent: ${member.agent_id}` : ""}
                                    {member.device_id ? `Device: ${member.device_id}` : ""}
                                  </span>
                                  <button onClick={() => removeMember(group.id, member.id)}
                                    className="text-fraud hover:underline text-[10px]">Remove</button>
                                </div>
                              ))}
                              {!(groupMembers[group.id] || []).length && (
                                <p className="text-xs text-text-muted">No members. Add an agent or device by ID above.</p>
                              )}
                            </div>
                          </div>
                        )}
                      </div>
                    ))}
                  </div>
                </section>
              </div>
            </>
          )}
        </div>
      )}
    </div>
  );
}