import { useEffect, useState } from "react";
import { screenshotsApi } from "../services/api";
import { Header } from "../components/Layout/Header";
import { PageLoader } from "../components/Common/Spinner";
import { 
  Camera, 
  CheckCircle, 
  XCircle, 
  ChevronRight, 
  Info, 
  AlertTriangle,
  Database,
  TrendingUp,
  History
} from "lucide-react";
import clsx from "clsx";

interface ScreenshotSample {
  id: string;
  image_url: string;
  status: string;
  ocr_confidence: number;
  amount?: number;
  provider?: string;
  created_at: string;
  notes?: string;
}

interface Stats {
  total: number;
  pending: number;
  annotated: number;
  rejected: number;
  fraud_count: number;
  legit_count: number;
  next_retrain_in: number;
  retrain_every_n: number;
}

export function Screenshots() {
  const [samples, setSamples] = useState<ScreenshotSample[]>([]);
  const [selected, setSelected] = useState<ScreenshotSample | null>(null);
  const [stats, setStats] = useState<Stats | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [form, setForm] = useState<any>({});

  async function fetchData() {
    setLoading(true);
    try {
      const [sRes, stRes] = await Promise.all([
        screenshotsApi.pending({ limit: 50 }),
        screenshotsApi.stats()
      ]);
      setSamples(sRes.data);
      setStats(stRes.data);
      if (sRes.data.length > 0 && !selected) {
        handleSelect(sRes.data[0]);
      }
    } catch (err) {
      console.error("Failed to fetch screenshot data", err);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => { fetchData(); }, []);

  async function handleSelect(s: ScreenshotSample) {
    setSelected(s);
    setLoading(true);
    try {
      const res = await screenshotsApi.get(s.id);
      const data = res.data;
      setForm({
        amount: data.amount || "",
        sender_account: data.sender_account || "",
        receiver_account: data.receiver_account || "",
        provider: data.provider || "unknown",
        payment_method: data.payment_method || "mobile_money",
        merchant_category: data.merchant_category || "mobile_money_transfer",
        is_fraud: data.is_fraud || false,
        currency: data.currency || "ZMW",
      });
    } finally {
      setLoading(false);
    }
  }

  async function handleAnnotate() {
    if (!selected) return;
    setSaving(true);
    try {
      await screenshotsApi.annotate(selected.id, form);
      await fetchData();
    } catch (err) {
      alert("Failed to save annotation. Check required fields.");
    } finally {
      setSaving(false);
    }
  }

  async function handleReject(reason: string) {
    if (!selected) return;
    setSaving(true);
    try {
      await screenshotsApi.reject(selected.id, reason);
      await fetchData();
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="flex flex-col h-full fade-in">
      <Header title="Screenshot Intelligence" subtitle="Confirm OCR extractions and label real-world fraud samples" />

      {/* Stats Bar */}
      <div className="grid grid-cols-4 mb-6 border border-border">
        <StatCard className="border-r border-border" label="Review Queue" value={stats?.pending ?? 0} icon={History} />
        <StatCard className="border-r border-border" label="Annotated Samples" value={stats?.annotated ?? 0} icon={Database} color="text-safe" />
        <StatCard className="border-r border-border" label="Next Retrain In" value={stats?.next_retrain_in ?? 0} icon={TrendingUp} sub={`Every ${stats?.retrain_every_n ?? 10}`} />
        <StatCard label="Fraud Density" value={`${stats?.annotated ? (((stats.fraud_count || 0) / stats.annotated) * 100).toFixed(1) : 0}%`} icon={AlertTriangle} color="text-fraud" />
      </div>

      <div className="flex flex-1 overflow-hidden gap-6 px-6 pb-6">
        {/* List */}
        <div className="w-80 flex flex-col overflow-hidden border border-border">
          <div className="p-4 border-b border-elevated flex items-center justify-between">
            <span className="text-[10px] font-bold uppercase tracking-widest text-text-muted">Pending Review</span>
            <span className="bg-elevated px-2 py-0.5 text-[10px] text-text-primary font-bold">{samples.length}</span>
          </div>
          <div className="flex-1 overflow-y-auto">
            {samples.map(s => (
              <div 
                key={s.id}
                onClick={() => handleSelect(s)}
                className={clsx(
                  "p-4 border-b border-elevated cursor-pointer transition-colors hover:bg-elevated/50",
                  selected?.id === s.id ? "bg-elevated border-l-2 border-l-fraud" : ""
                )}
              >
                <div className="flex items-center justify-between mb-2">
                  <span className="text-[10px] font-mono text-text-muted">{s.id.slice(0, 8)}</span>
                  <span className={clsx(
                    "text-[9px] font-bold px-1.5 py-0.5",
                    s.ocr_confidence > 0.7 ? "bg-safe/20 text-safe" : "bg-warning/20 text-warning"
                  )}>
                    OCR {(s.ocr_confidence * 100).toFixed(0)}%
                  </span>
                </div>
                <p className="text-xs text-text-primary font-medium truncate mb-1">{s.notes || "No notes"}</p>
                <p className="text-[10px] text-text-muted">{new Date(s.created_at).toLocaleString()}</p>
              </div>
            ))}
          </div>
        </div>

        {/* Main Workspace */}
        <div className="flex-1 flex flex-col min-w-0">
          {selected ? (
            <div className="flex flex-1 gap-6 overflow-hidden">
              {/* Image Preview */}
              <div className="flex-1 bg-[#0A0A0A] flex items-center justify-center relative overflow-hidden group">
                <img 
                  src={`${import.meta.env.VITE_API_URL}${selected.image_url}`} 
                  alt="Screenshot" 
                  className="max-w-full max-h-full object-contain shadow-2xl transition-transform duration-500 group-hover:scale-105"
                />
                <div className="absolute top-4 left-4 bg-black/60 backdrop-blur-md p-3 border border-white/10">
                  <p className="text-[10px] font-bold text-white/40 uppercase tracking-widest mb-1">Source Image</p>
                  <p className="text-[11px] text-white font-mono">{selected.image_url.split("/").pop()}</p>
                </div>
              </div>

              {/* Annotation Form */}
              <div className="w-96 flex flex-col border-l border-border">
                <div className="p-4 border-b border-border">
                  <h3 className="text-xs font-bold uppercase tracking-widest text-text-primary flex items-center gap-2">
                    <Info size={14} className="text-fraud" /> Field Verification
                  </h3>
                </div>
                
                <div className="flex-1 overflow-y-auto p-5 space-y-5">
                  <div className="space-y-4">
                    <FormInput 
                      label="Amount (ZMW)" 
                      value={form.amount} 
                      onChange={(v: string) => setForm({...form, amount: v})} 
                      placeholder="e.g. 1500.00"
                    />
                    <FormInput 
                      label="Sender Account" 
                      value={form.sender_account} 
                      onChange={(v: string) => setForm({...form, sender_account: v})} 
                      placeholder="e.g. 0977..."
                    />
                    <FormInput 
                      label="Receiver Account" 
                      value={form.receiver_account} 
                      onChange={(v: string) => setForm({...form, receiver_account: v})} 
                      placeholder="e.g. 0966..."
                    />
                    <FormSelect 
                      label="Provider"
                      value={form.provider}
                      onChange={(v: string) => setForm({...form, provider: v})}
                      options={[
                        {label: "MTN", value: "mtn"},
                        {label: "Airtel", value: "airtel"},
                        {label: "Zamtel", value: "zamtel"},
                        {label: "Zanaco", value: "zanaco"},
                        {label: "FNB", value: "fnb"},
                        {label: "Other", value: "other"},
                      ]}
                    />
                    
                    <div className="pt-4 border-t border-elevated">
                      <p className="text-[10px] font-bold text-text-muted uppercase tracking-widest mb-3">Classification</p>
                      <div className="flex gap-2">
                        <button 
                          onClick={() => setForm({...form, is_fraud: false})}
                          className={clsx(
                            "flex-1 py-3 text-[10px] font-bold uppercase tracking-widest border transition-all",
                            !form.is_fraud ? "bg-safe/10 border-safe text-safe shadow-[0_0_15px_rgba(0,204,106,0.1)]" : "bg-elevated border-transparent text-text-muted opacity-50"
                          )}
                        >
                          Legitimate
                        </button>
                        <button 
                          onClick={() => setForm({...form, is_fraud: true})}
                          className={clsx(
                            "flex-1 py-3 text-[10px] font-bold uppercase tracking-widest border transition-all",
                            form.is_fraud ? "bg-fraud/10 border-fraud text-fraud shadow-[0_0_15px_rgba(232,25,44,0.1)]" : "bg-elevated border-transparent text-text-muted opacity-50"
                          )}
                        >
                          Fraudulent
                        </button>
                      </div>
                    </div>
                  </div>
                </div>

                <div className="p-4 border-t border-border flex flex-col gap-2">
                  <button 
                    disabled={saving}
                    onClick={handleAnnotate}
                    className="w-full py-3 bg-fraud text-white text-[10px] font-bold uppercase tracking-widest hover:bg-[#cc0f22] transition-colors flex items-center justify-center gap-2 disabled:opacity-50"
                  >
                    <CheckCircle size={14} /> {saving ? "Saving..." : "Confirm & Save"}
                  </button>
                  <button 
                    disabled={saving}
                    onClick={() => handleReject("Unreadable")}
                    className="w-full py-3 bg-elevated text-text-muted text-[10px] font-bold uppercase tracking-widest hover:text-text-primary transition-colors flex items-center justify-center gap-2 disabled:opacity-50"
                  >
                    <XCircle size={14} /> Reject Sample
                  </button>
                </div>
              </div>
            </div>
          ) : (
            <div className="flex-1 flex items-center justify-center">
              <div className="text-center">
                <Camera size={48} className="text-elevated mx-auto mb-4" />
                <p className="text-text-muted text-sm">Select a screenshot to begin annotation</p>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

function StatCard({ label, value, icon: Icon, color = "text-text-primary", sub, className }: any) {
  return (
    <div className={clsx("p-4", className)}>
      <div className="flex items-center justify-between mb-1">
        <span className="text-[10px] font-bold text-text-muted uppercase tracking-widest">{label}</span>
        <Icon size={14} className="text-text-muted" />
      </div>
      <div className="flex items-baseline gap-2">
        <p className={clsx("font-display text-2xl", color)}>{value}</p>
        {sub && <span className="text-[10px] text-text-muted">{sub}</span>}
      </div>
    </div>
  );
}

function FormInput({ label, value, onChange, placeholder }: any) {
  return (
    <div>
      <label className="block text-[10px] font-bold text-text-muted uppercase tracking-widest mb-1.5">{label}</label>
      <input 
        type="text" 
        value={value}
        onChange={e => onChange(e.target.value)}
        placeholder={placeholder}
        className="w-full bg-elevated border-none text-xs text-text-primary px-3 py-2.5 focus:ring-1 focus:ring-fraud outline-none transition-all placeholder:text-text-muted/30"
      />
    </div>
  );
}

function FormSelect({ label, value, onChange, options }: any) {
  return (
    <div>
      <label className="block text-[10px] font-bold text-text-muted uppercase tracking-widest mb-1.5">{label}</label>
      <select 
        value={value}
        onChange={e => onChange(e.target.value)}
        className="w-full bg-elevated border-none text-xs text-text-primary px-3 py-2.5 focus:ring-1 focus:ring-fraud outline-none transition-all"
      >
        {options.map((o: any) => <option key={o.value} value={o.value}>{o.label}</option>)}
      </select>
    </div>
  );
}
