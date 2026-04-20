import { useEffect, useState } from "react";
import { entitiesApi } from "../services/api";
import { Header } from "../components/Layout/Header";
import { ScoreBar } from "../components/Common/ScoreBar";
import { PageLoader } from "../components/Common/Spinner";
import { formatDistanceToNow } from "date-fns";
import { Network, AlertTriangle } from "lucide-react";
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
  const [network, setNetwork] = useState<{ nodes: unknown[]; edges: unknown[] } | null>(null);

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

  useEffect(() => { fetchEntities(); }, [typeFilter, flaggedOnly]);

  async function loadNetwork(id: string) {
    if (selectedId === id) { setSelectedId(null); setNetwork(null); return; }
    setSelectedId(id);
    try {
      const res = await entitiesApi.network(id, 2);
      setNetwork(res.data);
    } catch {
      setNetwork(null);
    }
  }

  return (
    <div className="fade-in">
      <Header title="Entity Intelligence" subtitle="People, accounts, devices, and their relationships" />

      {/* Filters */}
      <div className="flex items-center gap-3 mb-6">
        <div className="flex gap-1">
          {(["", "account", "device", "ip_address", "merchant"] as const).map((t) => (
            <button
              key={t}
              onClick={() => setTypeFilter(t)}
              className={clsx(
                "px-3 py-2 text-xs font-semibold uppercase tracking-wider transition-colors",
                typeFilter === t ? "bg-fraud text-white" : "bg-elevated text-text-muted hover:text-text-primary"
              )}
            >
              {t ? TYPE_LABELS[t] : "All"}
            </button>
          ))}
        </div>
        <button
          onClick={() => setFlaggedOnly((p) => !p)}
          className={clsx(
            "flex items-center gap-1.5 px-3 py-2 text-xs font-semibold uppercase tracking-wider transition-colors",
            flaggedOnly ? "bg-warning text-black" : "bg-elevated text-text-muted hover:text-text-primary"
          )}
        >
          <AlertTriangle size={11} /> Flagged Only
        </button>
      </div>

      {loading ? (
        <PageLoader />
      ) : (
        <div className="space-y-1">
          {entities.length === 0 && (
            <div className="text-center py-16 text-text-muted">
              <Network size={32} className="mx-auto mb-3 opacity-30" />
              <p>No entities found</p>
            </div>
          )}

          {entities.map((entity) => (
            <div key={entity.id} className={clsx("bg-card overflow-hidden", selectedId === entity.id && "ring-1 ring-fraud")}>
              <div
                className="flex items-center gap-4 px-5 py-3.5 cursor-pointer hover:bg-elevated transition-colors"
                onClick={() => loadNetwork(entity.id)}
              >
                <div className="flex-1 min-w-0">
                  <div className="flex items-center gap-2 mb-0.5">
                    <span className="text-[10px] font-semibold uppercase tracking-widest text-text-muted">
                      {TYPE_LABELS[entity.entity_type]}
                    </span>
                    {entity.is_flagged && (
                      <span className="text-[10px] font-bold text-fraud uppercase">FLAGGED</span>
                    )}
                  </div>
                  <p className="text-sm text-text-primary font-medium truncate">
                    {entity.display_name ?? entity.external_id}
                  </p>
                  {entity.display_name && (
                    <p className="text-xs text-text-muted font-mono">{entity.external_id}</p>
                  )}
                </div>

                <div className="flex items-center gap-6 shrink-0">
                  <div className="w-32">
                    <ScoreBar score={entity.risk_score} />
                  </div>
                  <div className="text-right w-20">
                    <p className="font-display text-sm text-text-primary">{entity.transaction_count}</p>
                    <p className="text-[10px] text-text-muted">transactions</p>
                  </div>
                  <div className="text-right w-28">
                    <p className="font-display text-sm text-text-primary">
                      {entity.total_volume.toLocaleString("en-ZM", { maximumFractionDigits: 0 })}
                    </p>
                    <p className="text-[10px] text-text-muted">ZMW volume</p>
                  </div>
                  <p className="text-xs text-text-muted w-24 text-right">
                    {formatDistanceToNow(new Date(entity.last_seen), { addSuffix: true })}
                  </p>
                </div>
              </div>

              {/* Network summary */}
              {selectedId === entity.id && network && (
                <div className="px-5 pb-4 border-t border-border">
                  <div className="mt-3 flex items-center gap-6">
                    <div className="bg-elevated px-4 py-2">
                      <p className="font-display text-2xl text-text-primary">{(network.nodes as unknown[]).length}</p>
                      <p className="text-[10px] text-text-muted">Connected Entities</p>
                    </div>
                    <div className="bg-elevated px-4 py-2">
                      <p className="font-display text-2xl text-text-primary">{(network.edges as unknown[]).length}</p>
                      <p className="text-[10px] text-text-muted">Relationships</p>
                    </div>
                    <div className="text-sm text-text-muted">
                      Network graph visualization available in enterprise plan.
                      <br />
                      <span className="text-text-primary font-medium">{(network.nodes as unknown[]).length > 1 ? `This entity connects to ${(network.nodes as unknown[]).length - 1} other entities.` : "No connections found."}</span>
                    </div>
                  </div>
                </div>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
