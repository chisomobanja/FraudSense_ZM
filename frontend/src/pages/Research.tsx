import { useEffect, useState, useMemo, useCallback } from "react";
import { Search, X, ExternalLink } from "lucide-react";
import axios from "axios";
import clsx from "clsx";
import type { FraudMatrix, TacticTechnique } from "../types";

const api = axios.create({ baseURL: `${import.meta.env.VITE_API_URL || ""}/api/v1` });

type StatusFilter = "all" | "active" | "gap" | "available";

const STATUS_META: Record<string, { color: string; label: string }> = {
  active: { color: "#00CC6A", label: "Active" },
  gap: { color: "#E8192C", label: "Gap" },
  available: { color: "#9CA3AF", label: "Available" },
};

export function Research() {
  const [matrix, setMatrix] = useState<FraudMatrix | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState<StatusFilter>("all");
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [detail, setDetail] = useState<TacticTechnique | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);

  useEffect(() => {
    api.get("/research/matrix")
      .then((res) => setMatrix(res.data))
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  }, []);

  const stats = useMemo(() => {
    if (!matrix) return { total: 0, active: 0, gaps: 0, available: 0 };
    const all = matrix.tactics.flatMap((t) => t.techniques);
    return {
      total: all.length,
      active: all.filter((t) => t.status === "active").length,
      gaps: all.filter((t) => t.status === "gap").length,
      available: all.filter((t) => t.status === "available").length,
    };
  }, [matrix]);

  const filteredTactics = useMemo(() => {
    if (!matrix) return [];
    return matrix.tactics.map((tactic) => ({
      ...tactic,
      techniques: tactic.techniques.filter((t) => {
        const matchSearch = !search
          || t.name.toLowerCase().includes(search.toLowerCase())
          || t.id.toLowerCase().includes(search.toLowerCase())
          || (t.description || "").toLowerCase().includes(search.toLowerCase());
        const matchStatus = statusFilter === "all" || t.status === statusFilter;
        return matchSearch && matchStatus;
      }),
    }));
  }, [matrix, search, statusFilter]);

  const handleSelect = useCallback(async (technique: TacticTechnique, tacticName: string) => {
    if (selectedId === technique.id) {
      setSelectedId(null);
      setDetail(null);
      return;
    }
    setSelectedId(technique.id);
    setDetailLoading(true);
    try {
      const res = await api.get(`/research/techniques/${technique.id}`);
      setDetail({ ...technique, ...res.data, tactic: { id: "", name: tacticName } });
    } catch {
      setDetail({ ...technique, tactic: { id: "", name: tacticName } });
    }
    setDetailLoading(false);
  }, [selectedId]);

  const handleClose = useCallback(() => {
    setSelectedId(null);
    setDetail(null);
  }, []);

  const STAT_FILTERS: { key: StatusFilter; label: string; count: number }[] = [
    { key: "all", label: "All", count: stats.total },
    { key: "active", label: "Active", count: stats.active },
    { key: "gap", label: "Gaps", count: stats.gaps },
    { key: "available", label: "Available", count: stats.available },
  ];

  return (
    <div className="fade-in pb-16">
      <div className="flex flex-wrap items-center justify-between gap-4 mb-8 border-b border-border pb-5">
        <div>
          <p className="text-xs text-text-muted uppercase tracking-wider font-semibold mb-1">
            Public Research
          </p>
          <h1 className="font-display text-2xl text-text-primary tracking-wide">
            FRAUDSENSE MATRIX
          </h1>
        </div>
        <div className="flex flex-wrap items-center gap-3 text-sm">
          <a href="/" className="text-text-secondary hover:text-text-primary transition-colors">Home</a>
          <a href="/community/lookup" className="text-text-secondary hover:text-text-primary transition-colors">Lookup</a>
          <a href="https://blog.fraudsenselabs.com" className="text-text-secondary hover:text-text-primary transition-colors">Blog</a>
          <a
            href="/login"
            className="px-4 py-2 border border-border text-text-primary hover:border-fraud/60 transition-colors"
          >
            Analyst Sign In
          </a>
        </div>
      </div>

      <div className="mb-8">
        <p className="text-xs text-text-muted uppercase tracking-wider font-semibold mb-1">
          Research
        </p>
        <h1 className="font-display text-3xl text-text-primary tracking-wide">
          MOBILE MONEY FRAUD TTP MATRIX
        </h1>
        <p className="text-text-secondary text-sm mt-2 leading-relaxed max-w-2xl">
          A structured taxonomy of fraud techniques targeting mobile money in Zambia, 
          based on real cases, regulatory reports, and academic research. Each technique 
          describes a specific method used by fraudsters — how it works, real-world 
          examples, indicators, and preventive measures.
        </p>
      </div>

      <div className="flex items-center gap-4 mb-8">
        <div className="flex items-center border border-border bg-elevated flex-1 max-w-sm">
          <Search size={14} className="text-text-muted ml-3 shrink-0" />
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search techniques..."
            className="flex-1 bg-transparent px-3 py-2 text-sm text-text-primary placeholder-text-muted outline-none"
          />
        </div>
        <div className="flex gap-px bg-border rounded-sm overflow-hidden">
          {STAT_FILTERS.map((f) => (
            <button
              key={f.key}
              onClick={() => setStatusFilter(f.key)}
              className={clsx(
                "px-3 py-2 text-xs font-semibold uppercase tracking-wider transition-colors",
                statusFilter === f.key
                  ? "bg-fraud text-white"
                  : "bg-elevated text-text-muted hover:text-text-primary"
              )}
            >
              {f.label} ({f.count})
            </button>
          ))}
        </div>
      </div>

      {loading && (
        <div className="py-20 text-center text-sm text-text-muted border-t border-border">
          Loading technique registry...
        </div>
      )}

      {error && (
        <div className="py-20 text-center text-sm text-[#E8192C] border-t border-border">
          Failed to load: {error}
        </div>
      )}

      {!loading && !error && (
        <div className="overflow-x-auto -mx-6 px-6">
          <div className="flex gap-6 min-w-[900px]">
            {filteredTactics.map((tactic) => (
              <div key={tactic.id} className="flex-1 min-w-[140px]">
                <div className="mb-4 pb-3 border-b border-border">
                  <p className="text-[10px] font-bold uppercase tracking-widest text-text-muted mb-1">
                    {tactic.id}
                  </p>
                  <p className="text-sm font-semibold text-text-primary leading-tight">
                    {tactic.name}
                  </p>
                  <p className="text-[11px] text-text-muted mt-1.5">
                    {tactic.techniques.length} technique{tactic.techniques.length !== 1 ? "s" : ""}
                    {(() => {
                      const gp = tactic.techniques.filter((t) => t.status === "gap").length;
                      return gp > 0 ? ` · ${gp} gap${gp > 1 ? "s" : ""}` : "";
                    })()}
                  </p>
                </div>

                <div className="space-y-1">
                  {tactic.techniques.length === 0 && (
                    <p className="text-xs text-text-muted py-4 text-center italic">
                      No techniques
                    </p>
                  )}
                  {tactic.techniques.map((technique) => {
                    const meta = STATUS_META[technique.status] || STATUS_META.available;
                    return (
                      <button
                        key={technique.id}
                        onClick={() => handleSelect(technique, tactic.name)}
                        className={clsx(
                          "w-full text-left px-3 py-3 transition-colors border",
                          selectedId === technique.id
                            ? "bg-elevated border-border"
                            : "border-transparent hover:bg-elevated hover:border-border"
                        )}
                      >
                        <div className="flex items-center gap-2 mb-1">
                          <span className="text-sm leading-none" style={{ color: meta.color }}>●</span>
                          <span className="font-mono text-[10px] text-text-muted tracking-tight">{technique.id}</span>
                        </div>
                        <p className="text-sm text-text-primary font-medium leading-snug">
                          {technique.name}
                        </p>
                        <p className="text-xs text-text-secondary mt-1.5 line-clamp-2 leading-relaxed">
                          {technique.description || ""}
                        </p>
                        <span
                          className="inline-block mt-2 text-[9px] font-semibold uppercase tracking-wider"
                          style={{ color: meta.color }}
                        >
                          {meta.label}
                        </span>
                      </button>
                    );
                  })}
                </div>
              </div>
            ))}
          </div>

          {filteredTactics.every((t) => t.techniques.length === 0) && (
            <div className="py-16 text-center text-sm text-text-muted border-t border-border">
              No techniques match your search. Try different keywords.
            </div>
          )}
        </div>
      )}

      {/* Slide-in research detail panel */}
      {detail && (
        <>
          <div className="fixed inset-0 bg-[#1A1A1A]/60 z-40" onClick={handleClose} />
          <div className="fixed top-0 right-0 h-full w-[520px] bg-surface border-l border-border z-50 overflow-y-auto">
            <div className="sticky top-0 bg-surface border-b border-border z-10">
              <div className="flex items-center justify-between px-6 py-3">
                <div className="flex items-center gap-2 min-w-0">
                  <span
                    className="text-sm leading-none shrink-0"
                    style={{ color: (STATUS_META[detail.status] || STATUS_META.available).color }}
                  >●</span>
                  <span className="font-mono text-xs text-text-muted shrink-0">{detail.id}</span>
                </div>
                <button onClick={handleClose} className="text-text-muted hover:text-text-primary shrink-0 ml-2 p-1">
                  <X size={16} />
                </button>
              </div>
              <p className="px-6 pb-3 text-[10px] text-text-muted font-mono uppercase tracking-wider">
                {detail.tactic?.name || "Research"} / {detail.id}
              </p>
            </div>

            <div className="p-6 space-y-7">
              <div>
                <div className="flex items-center gap-2 mb-3">
                  <h2 className="text-xl font-semibold text-text-primary">{detail.name}</h2>
                  <span
                    className="text-[10px] font-semibold uppercase tracking-wider px-2 py-0.5 border"
                    style={{
                      color: (STATUS_META[detail.status] || STATUS_META.available).color,
                      borderColor: (STATUS_META[detail.status] || STATUS_META.available).color,
                    }}
                  >
                    {(STATUS_META[detail.status] || STATUS_META.available).label}
                  </span>
                </div>
                <p className="text-sm text-text-secondary leading-relaxed">
                  {detail.description}
                </p>
              </div>

              {/* How it works / Indicators */}
              {detail.indicators && detail.indicators.length > 0 && (
                <div>
                  <h3 className="text-[10px] font-bold uppercase tracking-widest text-text-muted mb-3">
                    Indicators
                  </h3>
                  <ul className="space-y-2">
                    {detail.indicators.map((indicator, i) => (
                      <li key={i} className="text-sm text-text-secondary flex items-start gap-3">
                        <span className="w-1 h-1 rounded-full bg-text-muted shrink-0 mt-2" />
                        <span>{indicator}</span>
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              {/* Prevention / Mitigations */}
              {detail.mitigations && detail.mitigations.length > 0 && (
                <div>
                  <h3 className="text-[10px] font-bold uppercase tracking-widest text-text-muted mb-3">
                    Prevention
                  </h3>
                  <ul className="space-y-2">
                    {detail.mitigations.map((m, i) => (
                      <li key={i} className="text-sm text-text-secondary flex items-start gap-3">
                        <span className="w-1 h-1 rounded-full bg-text-muted shrink-0 mt-2" />
                        <span>{m}</span>
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              {/* Data sources */}
              {detail.data_sources && detail.data_sources.length > 0 && (
                <div>
                  <h3 className="text-[10px] font-bold uppercase tracking-widest text-text-muted mb-3">
                    Intelligence Sources
                  </h3>
                  <div className="flex flex-wrap gap-2">
                    {detail.data_sources.map((ds, i) => (
                      <span
                        key={i}
                        className="text-xs text-text-secondary px-2.5 py-1 border border-border bg-elevated"
                      >
                        {ds}
                      </span>
                    ))}
                  </div>
                </div>
              )}

              {/* Recent alerts - only as an intelligence feed, not as detection */}
              {detail.recent_alerts && detail.recent_alerts.length > 0 && (
                <div>
                  <h3 className="text-[10px] font-bold uppercase tracking-widest text-text-muted mb-3">
                    Recent Activity ({detail.recent_alerts.length} alert{detail.recent_alerts.length > 1 ? "s" : ""})
                  </h3>
                  <div className="border border-border">
                    <table className="w-full text-left text-xs">
                      <thead>
                        <tr className="bg-elevated text-[9px] font-semibold uppercase tracking-wider text-text-muted">
                          <th className="px-3 py-2">Date</th>
                          <th className="px-3 py-2">Event</th>
                          <th className="px-3 py-2 text-right">Score</th>
                        </tr>
                      </thead>
                      <tbody>
                        {detail.recent_alerts.slice(0, 5).map((alert) => (
                          <tr key={alert.id} className="border-t border-border/50">
                            <td className="px-3 py-2 text-text-muted whitespace-nowrap font-mono">
                              {new Date(alert.created_at).toLocaleDateString("en-ZM", {
                                month: "short",
                                day: "numeric",
                              })}
                            </td>
                            <td className="px-3 py-2 text-text-primary">{alert.title}</td>
                            <td className="px-3 py-2 text-right font-mono text-text-secondary">
                              {alert.fraud_score.toFixed(2)}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              )}
            </div>
          </div>
        </>
      )}

      {detailLoading && selectedId && !detail && (
        <div className="fixed top-0 right-0 h-full w-[520px] bg-surface border-l border-border z-50 flex items-center justify-center">
          <p className="text-sm text-text-muted">Loading...</p>
        </div>
      )}
    </div>
  );
}
