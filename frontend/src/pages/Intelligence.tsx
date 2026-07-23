import { useEffect, useState } from "react";
import { intelligenceApi } from "../services/api";
import { Header } from "../components/Layout/Header";
import { NetworkGraph } from "../components/NetworkGraph";
import { PageLoader } from "../components/Common/Spinner";
import { Search, GitBranch, Users, Globe, AlertTriangle } from "lucide-react";
import clsx from "clsx";

interface GraphNode {
  id: string;
  label?: string;
  type?: string;
  risk_score?: number;
  is_center?: boolean;
  degree?: number;
}

interface GraphEdge {
  source: string;
  target: string;
  relationship?: string;
  weight?: number;
}

export function Intelligence() {
  const [entityId, setEntityId] = useState("");
  const [network, setNetwork] = useState<{ nodes: GraphNode[]; edges: GraphEdge[] } | null>(null);
  const [loading, setLoading] = useState(false);
  const [kgStats, setKgStats] = useState<Record<string, unknown> | null>(null);
  const [activeTab, setActiveTab] = useState<"graph" | "community" | "osint" | "leads">("graph");
  const [osintQuery, setOsintQuery] = useState("");
  const [osintResult, setOsintResult] = useState<Record<string, unknown> | null>(null);
  const [osintType, setOsintType] = useState("phone_number");
  const [leads, setLeads] = useState<Record<string, unknown>[]>([]);
  const [communities, setCommunities] = useState<Record<string, unknown>[]>([]);

  useEffect(() => {
    fetchKgStats();
    fetchCommunities();
  }, []);

  async function fetchKgStats() {
    try {
      const res = await intelligenceApi.kgStats();
      setKgStats(res.data);
    } catch { /* ignore */ }
  }

  async function fetchNetwork() {
    if (!entityId.trim()) return;
    setLoading(true);
    try {
      const res = await intelligenceApi.kgNetwork(entityId.trim(), 2);
      setNetwork(res.data);
    } catch {
      setNetwork(null);
    } finally {
      setLoading(false);
    }
  }

  async function fetchCommunities() {
    try {
      const res = await intelligenceApi.communities(3);
      setCommunities(res.data);
    } catch { /* ignore */ }
  }

  async function runOsint() {
    if (!osintQuery.trim()) return;
    setLoading(true);
    try {
      const res = await intelligenceApi.osintEnrich(osintType, osintQuery.trim());
      setOsintResult(res.data);
    } catch {
      setOsintResult(null);
    } finally {
      setLoading(false);
    }
  }

  async function fetchLeads() {
    if (!entityId.trim()) return;
    try {
      const res = await intelligenceApi.leads(entityId.trim());
      setLeads(res.data);
    } catch { /* ignore */ }
  }

  return (
    <div className="fade-in">
      <Header title="Intelligence" subtitle="OSINT, knowledge graph & community detection" />

      <div className="flex gap-1 flex-wrap mb-6">
        {(["graph", "community", "osint", "leads"] as const).map((tab) => (
          <button
            key={tab}
            onClick={() => setActiveTab(tab)}
            className={clsx(
              "px-4 py-2 text-xs font-semibold uppercase tracking-wider transition-colors",
              activeTab === tab ? "bg-fraud text-white" : "bg-elevated text-text-muted hover:text-text-primary"
            )}
          >
            {tab === "graph" ? "Knowledge Graph" : tab === "community" ? "Communities" : tab === "osint" ? "OSINT" : "Leads"}
          </button>
        ))}
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-[300px_minmax(0,1fr)] gap-4">
        <div className="space-y-4">
          {kgStats && (
            <div className="intel-card p-4">
              <p className="intel-label mb-3">Graph Stats</p>
              <div className="space-y-2 text-sm">
                <div className="flex justify-between">
                  <span className="text-text-muted">Nodes</span>
                  <span className="text-text-primary font-semibold">{(kgStats as Record<string, number>).total_nodes || 0}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-text-muted">Edges</span>
                  <span className="text-text-primary font-semibold">{(kgStats as Record<string, number>).total_edges || 0}</span>
                </div>
              </div>
            </div>
          )}

          <div className="intel-card p-4">
            <p className="intel-label mb-3">Network Lookup</p>
            <input
              value={entityId}
              onChange={(e) => setEntityId(e.target.value)}
              placeholder="Entity ID or external ID"
              className="w-full bg-elevated text-text-primary text-sm px-3 py-2 outline-none focus:ring-1 focus:ring-fraud placeholder:text-text-muted mb-3"
            />
            <div className="flex gap-2">
              <button
                onClick={fetchNetwork}
                className="flex-1 px-3 py-2 bg-fraud text-white text-xs font-semibold hover:bg-fraud/90 transition-colors"
              >
                <Search size={12} className="inline mr-1" /> Search
              </button>
              <button
                onClick={fetchLeads}
                className="px-3 py-2 bg-elevated text-text-muted text-xs font-semibold hover:text-text-primary transition-colors"
              >
                Leads
              </button>
            </div>
          </div>

          {communities.length > 0 && (
            <div className="intel-card p-4">
              <p className="intel-label mb-3">Suspicious Communities</p>
              <div className="space-y-2 max-h-60 overflow-y-auto">
                {communities.slice(0, 10).map((c, i) => (
                  <div key={i} className="px-3 py-2 border border-border">
                    <div className="flex justify-between mb-1">
                      <span className="text-xs text-text-muted font-mono">
                        ID: {String((c as Record<string, unknown>).community_id ?? "")}
                      </span>
                      <span className="text-xs text-fraud font-bold">
                        {((Number((c as Record<string, unknown>).fraud_score) || 0) * 100).toFixed(0)}%
                      </span>
                    </div>
                    <p className="text-xs text-text-secondary">
                      {String((c as Record<string, unknown>).size ?? "")} entities
                    </p>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>

        <div>
          {activeTab === "graph" && (
            <div className="intel-card p-0 overflow-hidden">
              <p className="intel-label p-4 pb-0">Network Visualization</p>
              <div className="w-full" style={{ height: 500 }}>
                {loading ? (
                  <PageLoader />
                ) : network ? (
                  <NetworkGraph
                    nodes={network.nodes}
                    edges={network.edges.map((e) => ({
                      source: e.source,
                      target: e.target,
                      relationship: e.relationship,
                      weight: e.weight,
                    }))}
                  />
                ) : (
                  <div className="flex items-center justify-center h-full text-text-muted text-sm">
                    Search for an entity to visualize its network
                  </div>
                )}
              </div>
            </div>
          )}

          {activeTab === "community" && (
            <div className="intel-card p-4">
              <p className="intel-label mb-3">Community Intelligence</p>
              {communities.length === 0 ? (
                <p className="text-text-muted text-sm">No communities detected yet.</p>
              ) : (
                <div className="space-y-3 max-h-96 overflow-y-auto">
                  {communities.map((c, i) => {
                    const comm = c as Record<string, unknown>;
                    return (
                      <div key={i} className="border border-border p-4">
                        <div className="flex justify-between items-start mb-2">
                          <div>
                            <h3 className="text-text-primary font-semibold text-sm">
                              Community {String((comm as Record<string, unknown>).community_id ?? "")}
                            </h3>
                            <p className="text-xs text-text-muted mt-1">
                              Type: {String(comm.type || "unknown").replace(/_/g, " ")}
                            </p>
                          </div>
                          <span className={clsx(
                            "px-2 py-1 text-xs font-bold",
                            (Number(comm.confidence) || 0) > 0.7 ? "bg-fraud text-white" :
                            (Number(comm.confidence) || 0) > 0.4 ? "bg-warning text-black" : "bg-elevated text-text-muted"
                          )}>
                            {((Number(comm.confidence) || 0) * 100).toFixed(0)}%
                          </span>
                        </div>
                        <div className="grid grid-cols-3 gap-2 text-xs text-text-secondary">
                          <span>Size: {comm.size as number}</span>
                          <span>Fraud: {((comm.fraud_score || 0) as number * 100).toFixed(0)}%</span>
                          <span>Ent types: {Object.keys((comm.entity_types || {}) as Record<string, unknown>).length}</span>
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}
            </div>
          )}

          {activeTab === "osint" && (
            <div className="space-y-4">
              <div className="intel-card p-4">
                <p className="intel-label mb-3">OSINT Harvester</p>
                <div className="flex gap-2 mb-3">
                  <select
                    value={osintType}
                    onChange={(e) => setOsintType(e.target.value)}
                    className="bg-elevated text-text-primary text-xs px-3 py-2 outline-none focus:ring-1 focus:ring-fraud"
                  >
                    <option value="phone_number">Phone Number</option>
                    <option value="website">Website</option>
                    <option value="ip_address">IP Address</option>
                    <option value="social_media">Social Media</option>
                    <option value="email">Email</option>
                    <option value="crypto_wallet">Crypto Wallet</option>
                  </select>
                  <input
                    value={osintQuery}
                    onChange={(e) => setOsintQuery(e.target.value)}
                    placeholder="Search value..."
                    className="flex-1 bg-elevated text-text-primary text-sm px-3 py-2 outline-none focus:ring-1 focus:ring-fraud placeholder:text-text-muted"
                  />
                  <button
                    onClick={runOsint}
                    disabled={loading}
                    className="px-4 py-2 bg-fraud text-white text-xs font-semibold hover:bg-fraud/90 transition-colors"
                  >
                    Enrich
                  </button>
                </div>

                {osintResult && (
                  <div className="border border-border p-3 mt-3">
                    <p className="text-xs text-text-muted font-mono mb-2">
                      {osintResult.cached ? "Cached result" : "Fresh harvest"}
                    </p>
                    <pre className="text-xs text-text-secondary overflow-auto max-h-60">
                      {JSON.stringify(osintResult, null, 2)}
                    </pre>
                  </div>
                )}
              </div>
            </div>
          )}

          {activeTab === "leads" && (
            <div className="intel-card p-4">
              <p className="intel-label mb-3">Investigation Leads</p>
              {!entityId ? (
                <p className="text-text-muted text-sm">Enter an entity ID in the search box and click "Leads".</p>
              ) : leads.length === 0 ? (
                <p className="text-text-muted text-sm">No investigation leads generated for this entity.</p>
              ) : (
                <div className="space-y-3 max-h-96 overflow-y-auto">
                  {leads.map((lead, i) => {
                    const l = lead as Record<string, unknown>;
                    return (
                      <div key={i} className="border border-border p-3">
                        <div className="flex items-start justify-between gap-3 mb-1">
                          <h3 className="text-sm text-text-primary font-semibold">{l.title as string}</h3>
                          <span className={clsx(
                            "text-[10px] font-bold px-1.5 py-0.5",
                            l.priority === "HIGH" ? "bg-fraud text-white" :
                            l.priority === "MEDIUM" ? "bg-warning text-black" : "bg-elevated text-text-muted"
                          )}>
                            {l.priority as string}
                          </span>
                        </div>
                        <p className="text-xs text-text-secondary mt-1">{l.description as string}</p>
                        <div className="flex items-center gap-2 mt-2">
                          <span className="text-[10px] text-text-muted">Confidence: {((l.confidence || 0) as number * 100).toFixed(0)}%</span>
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
