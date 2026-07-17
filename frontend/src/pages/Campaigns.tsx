import { useEffect, useState } from "react";
import { intelligenceApi } from "../services/api";
import { Header } from "../components/Layout/Header";
import { PageLoader } from "../components/Common/Spinner";
import { Shield, Activity, Users, Globe, RefreshCw } from "lucide-react";
import clsx from "clsx";

interface Campaign {
  campaign_id: string;
  type: string;
  pattern?: string;
  confidence: number;
  risk_score: number;
  entities?: string[];
  entity_count?: number;
  shared_resource?: string;
  detected_at?: string;
  size?: number;
  fraud_score?: number;
  entity_types?: Record<string, number>;
  sample_entities?: string[];
}

export function Campaigns() {
  const [campaigns, setCampaigns] = useState<Campaign[]>([]);
  const [summary, setSummary] = useState<Record<string, unknown> | null>(null);
  const [loading, setLoading] = useState(true);
  const [detecting, setDetecting] = useState(false);

  useEffect(() => {
    fetchData();
  }, []);

  async function fetchData() {
    setLoading(true);
    try {
      const [campRes, summRes] = await Promise.all([
        intelligenceApi.campaigns(),
        intelligenceApi.campaignSummary(),
      ]);
      setCampaigns(campRes.data);
      setSummary(summRes.data);
    } catch { /* ignore */ }
    setLoading(false);
  }

  async function triggerDetection() {
    setDetecting(true);
    try {
      const res = await intelligenceApi.detectCampaigns();
      setCampaigns((prev) => [...res.data, ...prev].slice(0, 50));
    } catch { /* ignore */ }
    setDetecting(false);
  }

  if (loading) return <PageLoader />;

  const campaignTypeColors: Record<string, string> = {
    rapid_money_movement: "bg-fraud/20 text-fraud",
    phone_number_rotation: "bg-warning/20 text-warning",
    website_based_fraud: "bg-safe/20 text-safe",
    social_media_pig_butchering: "bg-[#E91E63]/20 text-[#E91E63]",
    sim_swap_takeover: "bg-[#FF5722]/20 text-[#FF5722]",
    mule_network_recruitment: "bg-[#9C27B0]/20 text-[#9C27B0]",
    online_fraud_network: "bg-blue-500/20 text-blue-400",
    mobile_money_ring: "bg-fraud/20 text-fraud",
    large_mule_network: "bg-[#FF5722]/20 text-[#FF5722]",
    unknown: "bg-elevated text-text-muted",
  };

  return (
    <div className="fade-in">
      <Header title="Campaigns" subtitle="Scam campaign pattern detection" />

      <div className="flex items-center gap-4 mb-6">
        <button
          onClick={triggerDetection}
          disabled={detecting}
          className="flex items-center gap-2 px-4 py-2 bg-fraud text-white text-xs font-semibold uppercase tracking-wider hover:bg-fraud/90 transition-colors disabled:opacity-50"
        >
          <RefreshCw size={14} className={detecting ? "animate-spin" : ""} />
          {detecting ? "Detecting..." : "Run Detection"}
        </button>
      </div>

      {summary && (
        <div className="grid grid-cols-2 xl:grid-cols-4 gap-3 mb-6">
          <StatBox label="Total Campaigns" value={(summary as Record<string, number>).total_campaigns || 0} icon={Shield} />
          <StatBox label="Active" value={(summary as Record<string, number>).active_campaigns || 0} icon={Activity} />
          <StatBox label="Entities Involved" value={(summary as Record<string, number>).total_entities_involved || 0} icon={Users} />
          <StatBox label="Pattern Types" value={Object.keys((summary as Record<string, Record<string, unknown>>).by_pattern || {})?.length || 0} icon={Globe} />
        </div>
      )}

      {campaigns.length === 0 ? (
        <div className="intel-card p-10 text-center text-text-muted">
          <Shield size={32} className="mx-auto mb-3 opacity-30" />
          <p>No campaigns detected yet. Click "Run Detection" to scan for scam patterns.</p>
        </div>
      ) : (
        <div className="space-y-4">
          {campaigns.map((c, i) => (
            <div key={i} className="intel-card p-4">
              <div className="flex items-start justify-between gap-4 mb-3">
                <div>
                  <div className="flex items-center gap-2 mb-1">
                    <span className="text-[10px] font-mono text-text-muted">{c.campaign_id}</span>
                    <span className={clsx(
                      "text-[10px] font-bold px-1.5 py-0.5 uppercase tracking-wider",
                      campaignTypeColors[c.type] || campaignTypeColors.unknown
                    )}>
                      {c.type.replace(/_/g, " ")}
                    </span>
                  </div>
                  <p className="text-sm text-text-primary font-medium">{c.pattern || c.type.replace(/_/g, " ")}</p>
                </div>
                <div className="flex items-center gap-3 shrink-0">
                  <div className="text-right">
                    <p className="text-xs text-text-muted">Confidence</p>
                    <p className={clsx(
                      "text-sm font-bold",
                      c.confidence > 0.7 ? "text-fraud" : c.confidence > 0.4 ? "text-warning" : "text-text-muted"
                    )}>
                      {(c.confidence * 100).toFixed(0)}%
                    </p>
                  </div>
                  <div className="text-right">
                    <p className="text-xs text-text-muted">Risk</p>
                    <p className={clsx(
                      "text-sm font-bold",
                      (c.risk_score || c.fraud_score || 0) > 0.7 ? "text-fraud" : "text-text-muted"
                    )}>
                      {((c.risk_score || c.fraud_score || 0) * 100).toFixed(0)}%
                    </p>
                  </div>
                </div>
              </div>

              <div className="grid grid-cols-2 xl:grid-cols-4 gap-3 text-xs text-text-secondary">
                <div>
                  <span className="text-text-muted">Entities: </span>
                  {c.entity_count || c.size || c.entities?.length || 0}
                </div>
                {c.shared_resource && (
                  <div className="truncate" title={c.shared_resource}>
                    <span className="text-text-muted">Shared: </span>
                    {c.shared_resource}
                  </div>
                )}
                {c.entity_types && (
                  <div>
                    <span className="text-text-muted">Types: </span>
                    {Object.entries(c.entity_types).map(([k, v]) => `${k}:${v}`).join(", ")}
                  </div>
                )}
                {c.detected_at && (
                  <div>
                    <span className="text-text-muted">Detected: </span>
                    {new Date(c.detected_at).toLocaleDateString()}
                  </div>
                )}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

function StatBox({ label, value, icon: Icon }: { label: string; value: number; icon: typeof Shield }) {
  return (
    <div className="intel-card p-4 flex items-center gap-3">
      <div className="w-9 h-9 flex items-center justify-center bg-fraud/10">
        <Icon size={16} className="text-fraud" />
      </div>
      <div>
        <p className="text-text-muted text-[10px] font-semibold uppercase tracking-widest">{label}</p>
        <p className="font-display text-xl text-text-primary">{value}</p>
      </div>
    </div>
  );
}
