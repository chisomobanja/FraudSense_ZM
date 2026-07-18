import type { ReactNode } from "react";
import { useEffect, useMemo, useState } from "react";
import { entitiesApi } from "../services/api";
import { Header } from "../components/Layout/Header";
import { ScoreBar } from "../components/Common/ScoreBar";
import { PageLoader } from "../components/Common/Spinner";
import { formatDistanceToNow } from "date-fns";
import { Network, AlertTriangle, GitBranch, Radar, TimerReset } from "lucide-react";
import { NetworkGraph } from "../components/NetworkGraph";
import clsx from "clsx";

type EntityType = "account" | "device" | "ip_address" | "merchant" | "person" | "organization" | "phone";

interface Entity {
  id: string;
  entity_type: EntityType;
  external_id: string;
  display_name?: string;
  risk_score: number;
  is_flagged: boolean;
  transaction_count: number;
  total_volume: number;
  first_seen: string;
  last_seen: string;
}

interface EntityNetwork {
  nodes: Array<{ id?: string; label?: string; type?: string }>;
  edges: Array<{ source?: string; target?: string; relation?: string }>;
}

const TYPE_LABELS: Record<EntityType, string> = {
  account: "Account",
  device: "Device",
  ip_address: "IP Address",
  merchant: "Merchant",
  person: "Person",
  organization: "Organization",
  phone: "Phone",
};

export function Entities() {
  const [entities, setEntities] = useState<Entity[]>([]);
  const [loading, setLoading] = useState(true);
  const [typeFilter, setTypeFilter] = useState("");
  const [flaggedOnly, setFlaggedOnly] = useState(false);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [network, setNetwork] = useState<EntityNetwork | null>(null);
  const [networkLoading, setNetworkLoading] = useState(false);

  async function fetchEntities() {
    setLoading(true);
    try {
      const res = await entitiesApi.list({
        limit: 100,
        entity_type: typeFilter || undefined,
        flagged_only: flaggedOnly || undefined,
      });
      setEntities(res.data);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    fetchEntities();
  }, [typeFilter, flaggedOnly]);

  useEffect(() => {
    if (!entities.length) {
      setSelectedId(null);
      setNetwork(null);
      return;
    }
    if (!selectedId || !entities.some((entity) => entity.id === selectedId)) {
      void loadNetwork(entities[0].id);
    }
  }, [entities]);

  async function loadNetwork(id: string) {
    setSelectedId(id);
    setNetworkLoading(true);
    try {
      const res = await entitiesApi.network(id, 2);
      setNetwork(res.data);
    } catch {
      setNetwork(null);
    } finally {
      setNetworkLoading(false);
    }
  }

  const selectedEntity = useMemo(
    () => entities.find((entity) => entity.id === selectedId) ?? null,
    [entities, selectedId]
  );

  const connectionCount = Math.max(0, (network?.nodes?.length ?? 0) - 1);
  const relationTypes = Array.from(new Set((network?.edges ?? []).map((edge) => edge.relation ?? "linked"))).slice(0, 6);

  return (
    <div className="fade-in">
      <Header title="Entities" subtitle="Relationship intelligence" />

      <div className="px-6 py-6 space-y-6">
        <div className="flex items-center gap-3 flex-wrap">
          <div className="flex gap-px bg-border rounded-sm overflow-hidden">
            {(["", "account", "device", "ip_address", "merchant", "phone"] as const).map((t) => (
              <button
                key={t}
                onClick={() => setTypeFilter(t)}
                className={clsx(
                  "px-3 py-2 text-xs font-semibold uppercase tracking-wider transition-colors",
                  typeFilter === t ? "bg-fraud text-white" : "bg-white text-text-muted hover:text-text-primary"
                )}
              >
                {t ? TYPE_LABELS[t] : "All"}
              </button>
            ))}
          </div>
          <button
            onClick={() => setFlaggedOnly((p) => !p)}
            className={clsx(
              "flex items-center gap-1.5 px-3 py-2 text-xs font-semibold uppercase tracking-wider transition-colors border border-border",
              flaggedOnly ? "bg-warning text-black" : "bg-white text-text-muted hover:text-text-primary"
            )}
          >
            <AlertTriangle size={11} /> Flagged Only
          </button>
        </div>

        {loading ? (
          <PageLoader />
        ) : (
          <div className="grid grid-cols-1 xl:grid-cols-[360px_minmax(0,1fr)] gap-4">
            <div className="border border-border">
              <div className="px-5 py-4 border-b border-border flex items-center justify-between">
                <div>
                  <p className="text-[10px] font-bold uppercase tracking-widest text-text-muted">Entity Queue</p>
                  <p className="text-[12px] text-text-secondary mt-1">{entities.length} profiles in scope</p>
                </div>
                <span className="text-[10px] font-mono text-text-muted uppercase tracking-wider">network-first</span>
              </div>
              <div className="max-h-[calc(100vh-240px)] overflow-y-auto">
                {entities.length === 0 && (
                  <div className="text-center py-16 text-text-muted">
                    <Network size={32} className="mx-auto mb-3 opacity-30" />
                    <p>No entities found</p>
                  </div>
                )}

                {entities.map((entity) => {
                  const isSelected = entity.id === selectedId;
                  return (
                    <button
                      key={entity.id}
                      onClick={() => void loadNetwork(entity.id)}
                      className={clsx(
                        "w-full text-left px-5 py-4 border-b border-border transition-colors",
                        isSelected ? "bg-[#F9FAFB]" : "hover:bg-[#F9FAFB]"
                      )}
                    >
                      <div className="flex items-center justify-between gap-3 mb-1">
                        <span className="text-[10px] font-bold uppercase tracking-widest text-text-muted">
                          {TYPE_LABELS[entity.entity_type]}
                        </span>
                        {entity.is_flagged && (
                          <span className="text-[10px] font-bold text-fraud uppercase">Flagged</span>
                        )}
                      </div>
                      <p className="text-sm text-text-primary font-medium truncate">
                        {entity.display_name ?? entity.external_id}
                      </p>
                      <div className="mt-3">
                        <ScoreBar score={entity.risk_score} />
                      </div>
                    </button>
                  );
                })}
              </div>
            </div>

            <div className="border border-border">
              {!selectedEntity ? (
                <div className="p-10 text-center text-text-muted">
                  Select an entity to review its risk profile and network edges.
                </div>
              ) : (
                <>
                  <div className="px-5 py-4 border-b border-border flex items-center justify-between">
                    <div>
                      <p className="text-[10px] font-bold uppercase tracking-widest text-text-muted">Entity Workspace</p>
                      <h2 className="text-xl text-text-primary font-semibold mt-2">
                        {selectedEntity.display_name ?? selectedEntity.external_id}
                      </h2>
                      {selectedEntity.display_name && (
                        <p className="text-[12px] text-text-muted font-mono mt-1">{selectedEntity.external_id}</p>
                      )}
                    </div>
                    <span className="text-[10px] font-mono uppercase tracking-[0.18em] text-text-muted">
                      {TYPE_LABELS[selectedEntity.entity_type]}
                    </span>
                  </div>

                  <div className="p-5 space-y-5">
                    <div className="flex border border-border">
                      <InfoBox icon={Radar} label="Risk Score">
                        <ScoreBar score={selectedEntity.risk_score} />
                      </InfoBox>
                      <InfoBox icon={GitBranch} label="Connected Nodes" value={connectionCount} />
                      <InfoBox icon={TimerReset} label="Last Seen" value={formatDistanceToNow(new Date(selectedEntity.last_seen), { addSuffix: true })} />
                      <InfoBox icon={Network} label="Activity Volume" value={`${selectedEntity.total_volume.toLocaleString()} ZMW`} />
                    </div>

                    <div className="grid grid-cols-1 xl:grid-cols-[1.1fr_0.9fr] gap-4">
                      <div className="space-y-4">
                        <div className="border border-border">
                          <div className="px-5 py-4 border-b border-border">
                            <p className="text-[10px] font-bold uppercase tracking-widest text-text-muted">Profile Summary</p>
                          </div>
                          <div className="p-5">
                            <div className="grid grid-cols-2 gap-4">
                              <div>
                                <p className="text-[10px] font-bold uppercase tracking-widest text-text-muted mb-1">Transactions</p>
                                <p className="font-display text-text-primary">{selectedEntity.transaction_count}</p>
                              </div>
                              <div>
                                <p className="text-[10px] font-bold uppercase tracking-widest text-text-muted mb-1">First Seen</p>
                                <p className="font-display text-text-primary">{formatDistanceToNow(new Date(selectedEntity.first_seen), { addSuffix: true })}</p>
                              </div>
                              <div>
                                <p className="text-[10px] font-bold uppercase tracking-widest text-text-muted mb-1">Status</p>
                                <p className={clsx("font-display", selectedEntity.is_flagged ? "text-fraud" : "text-safe")}>
                                  {selectedEntity.is_flagged ? "Flagged for review" : "Monitoring"}
                                </p>
                              </div>
                              <div>
                                <p className="text-[10px] font-bold uppercase tracking-widest text-text-muted mb-1">Cluster Signal</p>
                                <p className="font-display text-text-primary">
                                  {connectionCount > 5 ? "Dense network" : connectionCount > 1 ? "Emerging links" : "Sparse links"}
                                </p>
                              </div>
                            </div>
                          </div>
                        </div>

                        <div className="border border-border">
                          <div className="px-5 py-4 border-b border-border">
                            <p className="text-[10px] font-bold uppercase tracking-widest text-text-muted">Suspicious Cluster Summary</p>
                          </div>
                          <div className="p-5">
                            <p className="text-sm text-text-secondary leading-relaxed">
                              {connectionCount > 0
                                ? `This ${TYPE_LABELS[selectedEntity.entity_type].toLowerCase()} connects to ${connectionCount} other entities across ${network?.edges.length ?? 0} known relationships.`
                                : "No meaningful relationships have been materialized for this entity yet."}
                            </p>
                            <div className="border-b border-border my-4" />
                            <div className="flex flex-wrap gap-2">
                              {relationTypes.length ? relationTypes.map((relation) => (
                                <span key={relation} className="text-[10px] px-2 py-1 border border-border text-text-muted uppercase tracking-wider">
                                  {relation}
                                </span>
                              )) : (
                                <span className="text-[11px] text-text-muted font-mono">No relationship labels available</span>
                              )}
                            </div>
                          </div>
                        </div>
                      </div>

                      <div className="space-y-4">
                        <div className="border border-border">
                          <div className="px-5 py-4 border-b border-border">
                            <p className="text-[10px] font-bold uppercase tracking-widest text-text-muted">Relationship Ledger</p>
                          </div>
                          <div className="p-5">
                            {networkLoading ? (
                              <p className="text-sm text-text-muted">Loading network...</p>
                            ) : (
                              <div className="space-y-2 max-h-80 overflow-y-auto pr-1">
                                {(network?.edges ?? []).length > 0 ? (network?.edges ?? []).map((edge, index) => (
                                  <div key={`${edge.source}-${edge.target}-${index}`} className="px-3 py-2 border border-border">
                                    <p className="text-[10px] font-mono uppercase tracking-wider text-text-muted">
                                      {edge.relation ?? "linked"}
                                    </p>
                                    <p className="text-xs text-text-secondary mt-1">
                                      {(edge.source ?? "unknown").slice(0, 18)} {"->"} {(edge.target ?? "unknown").slice(0, 18)}
                                    </p>
                                  </div>
                                )) : (
                                  <p className="text-sm text-text-muted">No relationship records returned.</p>
                                )}
                              </div>
                            )}
                          </div>
                        </div>

                        <div className="intel-card p-0 overflow-hidden">
                          <p className="intel-label p-4 pb-0">Network Graph</p>
                          <div className="w-full" style={{ height: 320 }}>
                            {networkLoading ? (
                              <div className="flex items-center justify-center h-full text-text-muted text-sm">
                                Loading network...
                              </div>
                            ) : (
                              <NetworkGraph
                                nodes={(network?.nodes ?? []).map((n) => ({
                                  id: n.id || "",
                                  label: n.label || n.id?.slice(0, 8),
                                  type: n.type,
                                  risk_score: 0,
                                  is_center: n.id === selectedEntity.external_id,
                                  degree: (n as { degree?: number }).degree,
                                }))}
                                edges={(network?.edges ?? []).map((e) => ({
                                  source: e.source || "",
                                  target: e.target || "",
                                  relationship: (e as { relation?: string }).relation || "linked",
                                  weight: (e as { weight?: number }).weight,
                                }))}
                              />
                            )}
                          </div>
                          <div className="p-4 border-t border-border">
                            <div className="grid grid-cols-3 gap-3 text-center text-[10px] font-mono uppercase tracking-wider text-text-muted">
                              <div className="p-2 border border-border">{connectionCount} nodes</div>
                              <div className="p-2 border border-border">{network?.edges.length ?? 0} edges</div>
                              <div className="p-2 border border-border">{selectedEntity.is_flagged ? "flagged" : "watch"}</div>
                            </div>
                            <p className="text-[11px] text-text-secondary mt-4 text-center leading-relaxed">
                              Interactive graph rendering — exposing relationship shape, cluster density, and entity proximity.
                            </p>
                          </div>
                          <div className="flex items-center gap-4 px-4 pb-4 text-[10px] font-mono text-text-muted">
                            <span>{connectionCount} connected nodes</span>
                            <span>{network?.edges?.length ?? 0} edges</span>
                            <span>{selectedEntity.is_flagged ? "FLAGGED" : "WATCH"}</span>
                          </div>
                        </div>
                          </div>
                        </div>
                      </div>
                    </div>
                  </div>
                </>
              )}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

function InfoBox({
  icon: Icon,
  label,
  value,
  children,
}: {
  icon: typeof Network;
  label: string;
  value?: string | number;
  children?: ReactNode;
}) {
  return (
    <div className="flex-1 px-5 py-4 border-r border-border last:border-r-0">
      <div className="flex items-center justify-between gap-2 mb-2">
        <span className="text-[10px] font-bold uppercase tracking-widest text-text-muted">{label}</span>
        <Icon size={14} className="text-text-muted" />
      </div>
      {children ?? <p className="font-display text-xl text-text-primary">{value}</p>}
    </div>
  );
}
