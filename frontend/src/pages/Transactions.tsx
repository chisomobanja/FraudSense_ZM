import { useEffect, useState } from "react";
import { transactionsApi } from "../services/api";
import { Transaction, RiskLevel, TransactionStatus } from "../types";
import { Header } from "../components/Layout/Header";
import { ScoreBar } from "../components/Common/ScoreBar";
import { PageLoader } from "../components/Common/Spinner";
import { formatDistanceToNow } from "date-fns";
import { Filter, Search, Plus, X, ArrowLeftRight, AlertTriangle } from "lucide-react";
import clsx from "clsx";

const STATUS_STYLES: Record<TransactionStatus, string> = {
  approved: "text-safe",
  flagged: "text-fraud",
  declined: "text-fraud",
  pending: "text-warning",
  under_review: "text-warning",
};

const PROVIDERS = ["MTN", "Airtel", "Zamtel", "Zanaco", "FNB", "Stanbic", "Other"];
const MERCHANTS = [
  { value: "mobile_money_transfer", label: "Mobile Money Transfer" },
  { value: "airtime_purchase", label: "Airtime Purchase" },
  { value: "utility_payment", label: "Utility Payment" },
  { value: "retail_pos", label: "Retail / POS" },
  { value: "atm_withdrawal", label: "ATM Withdrawal" },
  { value: "online_payment", label: "Online Payment" },
  { value: "betting_gambling", label: "Betting / Gambling" },
  { value: "loan_repayment", label: "Loan Repayment" },
  { value: "salary_payment", label: "Salary Payment" },
  { value: "other", label: "Other" },
];
const PAYMENT_METHODS = ["mobile_money", "bank_transfer", "pos", "atm", "online"];
const CITIES = ["Lusaka", "Kitwe", "Ndola", "Livingstone", "Kabwe", "Chipata", "Mufulira", "Chingola", "Solwezi", "Kasama"];

interface ScoreResult {
  fraud_score: number;
  anomaly_score: number;
  velocity_score: number;
  risk_level: string;
  fraud_reasons: string[];
  processing_time_ms: number;
  recommended_action: string;
}

const EMPTY_FORM = {
  sender_account: "",
  receiver_account: "",
  sender_name: "",
  receiver_name: "",
  amount: "",
  currency: "ZMW",
  payment_method: "mobile_money",
  provider: "MTN",
  merchant_category: "mobile_money_transfer",
  location_city: "Lusaka",
  location_country: "ZM",
  ip_address: "",
  is_vpn: false,
  is_proxy: false,
  external_id: "",
};

export function Transactions() {
  const [transactions, setTransactions] = useState<Transaction[]>([]);
  const [loading, setLoading] = useState(true);
  const [riskFilter, setRiskFilter] = useState<string>("");
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(0);
  const PAGE_SIZE = 50;

  const [showScore, setShowScore] = useState(false);
  const [form, setForm] = useState({ ...EMPTY_FORM });
  const [submitting, setSubmitting] = useState(false);
  const [scoreResult, setScoreResult] = useState<ScoreResult | null>(null);
  const [scoreError, setScoreError] = useState<string | null>(null);

  async function fetchTransactions() {
    setLoading(true);
    try {
      const res = await transactionsApi.list({
        skip: page * PAGE_SIZE,
        limit: PAGE_SIZE,
        risk_level: riskFilter || undefined,
      });
      setTransactions(res.data);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => { fetchTransactions(); }, [page, riskFilter]);

  const filtered = transactions.filter((t) =>
    !search ||
    t.sender_account.includes(search) ||
    t.receiver_account.includes(search) ||
    t.provider?.toLowerCase().includes(search.toLowerCase())
  );

  function openModal() {
    setForm({ ...EMPTY_FORM });
    setScoreResult(null);
    setScoreError(null);
    setShowScore(true);
  }

  function closeModal() {
    setShowScore(false);
    setScoreResult(null);
    setScoreError(null);
  }

  async function handleScore(e: React.FormEvent) {
    e.preventDefault();
    setSubmitting(true);
    setScoreError(null);
    setScoreResult(null);
    try {
      const payload: Record<string, unknown> = {
        amount: parseFloat(form.amount),
        currency: form.currency,
        sender_account: form.sender_account,
        receiver_account: form.receiver_account,
        payment_method: form.payment_method,
        provider: form.provider.toLowerCase(),
        merchant_category: form.merchant_category,
        location_country: form.location_country,
        location_city: form.location_city || undefined,
        is_vpn: form.is_vpn,
        is_proxy: form.is_proxy,
      };
      if (form.sender_name) payload.sender_name = form.sender_name;
      if (form.receiver_name) payload.receiver_name = form.receiver_name;
      if (form.ip_address) payload.ip_address = form.ip_address;
      if (form.external_id) payload.external_id = form.external_id;

      const res = await transactionsApi.score(payload);
      setScoreResult(res.data);
      fetchTransactions();
    } catch (err: unknown) {
      const detail = (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail;
      setScoreError(typeof detail === "string" ? detail : "Scoring failed. Check your inputs.");
    } finally {
      setSubmitting(false);
    }
  }

  const riskColor: Record<string, string> = {
    critical: "text-fraud",
    high: "text-[#FF5722]",
    medium: "text-warning",
    low: "text-safe",
  };

  return (
    <div className="fade-in">
      <Header
        title="Transactions"
        subtitle="All scored transactions"
        action={
          <button
            onClick={openModal}
            className="flex items-center gap-2 px-4 py-2 bg-fraud text-white text-xs font-semibold uppercase tracking-wider hover:bg-[#c0001f] transition-colors"
          >
            <Plus size={13} /> Score Transaction
          </button>
        }
      />

      {/* Score Transaction Modal */}
      {showScore && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 overflow-y-auto py-8">
          <div className="w-full max-w-lg mx-4 relative border border-border">
            <div className="flex items-center justify-between px-6 pt-5 pb-4 border-b border-border">
              <h2 className="text-sm font-bold uppercase tracking-widest text-text-primary">Score Transaction</h2>
              <button onClick={closeModal} className="text-text-muted hover:text-text-primary">
                <X size={16} />
              </button>
            </div>

            {scoreResult ? (
              <div className="p-6">
                <div className={clsx(
                  "flex items-center justify-between p-4 mb-4",
                  scoreResult.risk_level === "critical" ? "bg-fraud/10 border border-fraud/30" :
                  scoreResult.risk_level === "high" ? "bg-[#FF5722]/10 border border-[#FF5722]/30" :
                  scoreResult.risk_level === "medium" ? "bg-warning/10 border border-warning/30" :
                  "bg-safe/10 border border-safe/30"
                )}>
                  <div>
                    <p className={clsx("text-2xl font-display font-bold", riskColor[scoreResult.risk_level])}>
                      {(scoreResult.fraud_score * 100).toFixed(1)}%
                    </p>
                    <p className="text-text-muted text-xs mt-0.5">Fraud Score</p>
                  </div>
                  <div className="text-right">
                    <p className={clsx("text-sm font-bold uppercase tracking-widest", riskColor[scoreResult.risk_level])}>
                      {scoreResult.risk_level} RISK
                    </p>
                    <p className="text-text-muted text-xs mt-0.5">{scoreResult.processing_time_ms}ms</p>
                  </div>
                </div>

                <div className="grid grid-cols-3 gap-4 mb-6">
                  <div className="p-4 text-center border border-border">
                    <p className="text-text-primary font-display text-lg">{(scoreResult.anomaly_score * 100).toFixed(0)}%</p>
                    <p className="text-text-muted text-[10px] font-bold uppercase tracking-widest mt-1">Anomaly</p>
                  </div>
                  <div className="p-4 text-center border border-border">
                    <p className="text-text-primary font-display text-lg">{(scoreResult.velocity_score * 100).toFixed(0)}%</p>
                    <p className="text-text-muted text-[10px] font-bold uppercase tracking-widest mt-1">Velocity</p>
                  </div>
                  <div className="p-4 text-center border border-border">
                    <p className={clsx("font-display text-lg font-bold",
                      scoreResult.recommended_action === "block" ? "text-fraud" :
                      scoreResult.recommended_action === "review" ? "text-warning" : "text-safe"
                    )}>
                      {scoreResult.recommended_action.toUpperCase()}
                    </p>
                    <p className="text-text-muted text-[10px] font-bold uppercase tracking-widest mt-1">Action</p>
                  </div>
                </div>

                {scoreResult.fraud_reasons.length > 0 && (
                  <div className="mb-6">
                    <p className="text-[10px] font-bold uppercase tracking-widest text-text-muted mb-3">Fraud Signals</p>
                    <ul className="space-y-2">
                      {scoreResult.fraud_reasons.map((r, i) => (
                        <li key={i} className="flex items-start gap-2 text-xs text-text-secondary">
                          <AlertTriangle size={11} className="text-warning mt-0.5 shrink-0" />
                          {r}
                        </li>
                      ))}
                    </ul>
                  </div>
                )}

                <div className="flex gap-3 pt-2">
                  <button
                    onClick={() => { setScoreResult(null); setForm({ ...EMPTY_FORM }); }}
                    className="flex-1 py-2.5 bg-elevated text-text-muted text-xs font-semibold uppercase tracking-wider hover:bg-[#F9FAFB] transition-colors"
                  >
                    Score Another
                  </button>
                  <button
                    onClick={closeModal}
                    className="flex-1 py-2.5 bg-fraud text-white text-xs font-semibold uppercase tracking-wider hover:bg-[#c0001f] transition-colors"
                  >
                    Done
                  </button>
                </div>
              </div>
            ) : (
              <form onSubmit={handleScore} className="p-6 space-y-5">
                <div className="grid grid-cols-2 gap-4">
                  <div>
                    <label className="block text-[10px] font-bold uppercase tracking-widest text-text-muted mb-1.5">
                      Sender Account <span className="text-fraud">*</span>
                    </label>
                    <input
                      value={form.sender_account}
                      onChange={(e) => setForm((f) => ({ ...f, sender_account: e.target.value }))}
                      placeholder="0977123456"
                      required
                      className="w-full bg-elevated text-text-primary text-sm px-3 py-2 outline-none border border-border focus:border-[#1A1A1A] placeholder:text-text-muted font-mono"
                    />
                  </div>
                  <div>
                    <label className="block text-[10px] font-bold uppercase tracking-widest text-text-muted mb-1.5">
                      Receiver Account <span className="text-fraud">*</span>
                    </label>
                    <input
                      value={form.receiver_account}
                      onChange={(e) => setForm((f) => ({ ...f, receiver_account: e.target.value }))}
                      placeholder="0966654321"
                      required
                      className="w-full bg-elevated text-text-primary text-sm px-3 py-2 outline-none border border-border focus:border-[#1A1A1A] placeholder:text-text-muted font-mono"
                    />
                  </div>
                </div>

                <div className="grid grid-cols-2 gap-4">
                  <div>
                    <label className="block text-[10px] font-bold uppercase tracking-widest text-text-muted mb-1.5">
                      Sender Name
                    </label>
                    <input
                      value={form.sender_name}
                      onChange={(e) => setForm((f) => ({ ...f, sender_name: e.target.value }))}
                      placeholder="Optional"
                      className="w-full bg-elevated text-text-primary text-sm px-3 py-2 outline-none border border-border focus:border-[#1A1A1A] placeholder:text-text-muted"
                    />
                  </div>
                  <div>
                    <label className="block text-[10px] font-bold uppercase tracking-widest text-text-muted mb-1.5">
                      Receiver Name
                    </label>
                    <input
                      value={form.receiver_name}
                      onChange={(e) => setForm((f) => ({ ...f, receiver_name: e.target.value }))}
                      placeholder="Optional"
                      className="w-full bg-elevated text-text-primary text-sm px-3 py-2 outline-none border border-border focus:border-[#1A1A1A] placeholder:text-text-muted"
                    />
                  </div>
                </div>

                <div className="grid grid-cols-3 gap-4">
                  <div className="col-span-2">
                    <label className="block text-[10px] font-bold uppercase tracking-widest text-text-muted mb-1.5">
                      Amount <span className="text-fraud">*</span>
                    </label>
                    <input
                      type="number"
                      step="0.01"
                      min="0.01"
                      value={form.amount}
                      onChange={(e) => setForm((f) => ({ ...f, amount: e.target.value }))}
                      placeholder="e.g. 5000"
                      required
                      className="w-full bg-elevated text-text-primary text-sm px-3 py-2 outline-none border border-border focus:border-[#1A1A1A] placeholder:text-text-muted font-mono"
                    />
                  </div>
                  <div>
                    <label className="block text-[10px] font-bold uppercase tracking-widest text-text-muted mb-1.5">
                      Currency
                    </label>
                    <select
                      value={form.currency}
                      onChange={(e) => setForm((f) => ({ ...f, currency: e.target.value }))}
                      className="w-full bg-elevated text-text-primary text-sm px-3 py-2 outline-none border border-border focus:border-[#1A1A1A]"
                    >
                      <option value="ZMW">ZMW</option>
                      <option value="USD">USD</option>
                    </select>
                  </div>
                </div>

                <div className="grid grid-cols-2 gap-4">
                  <div>
                    <label className="block text-[10px] font-bold uppercase tracking-widest text-text-muted mb-1.5">
                      Provider
                    </label>
                    <select
                      value={form.provider}
                      onChange={(e) => setForm((f) => ({ ...f, provider: e.target.value }))}
                      className="w-full bg-elevated text-text-primary text-sm px-3 py-2 outline-none border border-border focus:border-[#1A1A1A]"
                    >
                      {PROVIDERS.map((p) => <option key={p} value={p}>{p}</option>)}
                    </select>
                  </div>
                  <div>
                    <label className="block text-[10px] font-bold uppercase tracking-widest text-text-muted mb-1.5">
                      Payment Method
                    </label>
                    <select
                      value={form.payment_method}
                      onChange={(e) => setForm((f) => ({ ...f, payment_method: e.target.value }))}
                      className="w-full bg-elevated text-text-primary text-sm px-3 py-2 outline-none border border-border focus:border-[#1A1A1A]"
                    >
                      {PAYMENT_METHODS.map((m) => (
                        <option key={m} value={m}>{m.replace(/_/g, " ")}</option>
                      ))}
                    </select>
                  </div>
                </div>

                <div className="grid grid-cols-2 gap-4">
                  <div>
                    <label className="block text-[10px] font-bold uppercase tracking-widest text-text-muted mb-1.5">
                      Merchant Category
                    </label>
                    <select
                      value={form.merchant_category}
                      onChange={(e) => setForm((f) => ({ ...f, merchant_category: e.target.value }))}
                      className="w-full bg-elevated text-text-primary text-sm px-3 py-2 outline-none border border-border focus:border-[#1A1A1A]"
                    >
                      {MERCHANTS.map((m) => <option key={m.value} value={m.value}>{m.label}</option>)}
                    </select>
                  </div>
                  <div>
                    <label className="block text-[10px] font-bold uppercase tracking-widest text-text-muted mb-1.5">
                      City
                    </label>
                    <select
                      value={form.location_city}
                      onChange={(e) => setForm((f) => ({ ...f, location_city: e.target.value }))}
                      className="w-full bg-elevated text-text-primary text-sm px-3 py-2 outline-none border border-border focus:border-[#1A1A1A]"
                    >
                      {CITIES.map((c) => <option key={c} value={c}>{c}</option>)}
                    </select>
                  </div>
                </div>

                <div>
                  <label className="block text-[10px] font-bold uppercase tracking-widest text-text-muted mb-1.5">
                    IP Address <span className="text-text-muted font-normal">(optional)</span>
                  </label>
                  <input
                    value={form.ip_address}
                    onChange={(e) => setForm((f) => ({ ...f, ip_address: e.target.value }))}
                    placeholder="e.g. 196.43.12.5"
                    className="w-full bg-elevated text-text-primary text-sm px-3 py-2 outline-none border border-border focus:border-[#1A1A1A] placeholder:text-text-muted font-mono"
                  />
                </div>

                <div>
                  <label className="block text-[10px] font-bold uppercase tracking-widest text-text-muted mb-1.5">
                    External Reference ID <span className="text-text-muted font-normal">(optional)</span>
                  </label>
                  <input
                    value={form.external_id}
                    onChange={(e) => setForm((f) => ({ ...f, external_id: e.target.value }))}
                    placeholder="Your system's transaction ID"
                    className="w-full bg-elevated text-text-primary text-sm px-3 py-2 outline-none border border-border focus:border-[#1A1A1A] placeholder:text-text-muted font-mono"
                  />
                </div>

                <div className="flex items-center gap-6 pt-1">
                  <label className="flex items-center gap-2 cursor-pointer">
                    <input
                      type="checkbox"
                      checked={form.is_vpn}
                      onChange={(e) => setForm((f) => ({ ...f, is_vpn: e.target.checked }))}
                      className="accent-fraud"
                    />
                    <span className="text-xs text-text-secondary">VPN Detected</span>
                  </label>
                  <label className="flex items-center gap-2 cursor-pointer">
                    <input
                      type="checkbox"
                      checked={form.is_proxy}
                      onChange={(e) => setForm((f) => ({ ...f, is_proxy: e.target.checked }))}
                      className="accent-fraud"
                    />
                    <span className="text-xs text-text-secondary">Proxy Detected</span>
                  </label>
                </div>

                {scoreError && (
                  <p className="text-xs text-fraud font-medium">{scoreError}</p>
                )}

                <div className="flex gap-3 pt-1">
                  <button
                    type="submit"
                    disabled={submitting}
                    className="flex-1 py-2.5 bg-fraud text-white text-xs font-semibold uppercase tracking-wider hover:bg-[#c0001f] disabled:opacity-50 transition-colors"
                  >
                    {submitting ? "Scoring..." : "Run Fraud Score"}
                  </button>
                  <button
                    type="button"
                    onClick={closeModal}
                    className="px-4 py-2.5 bg-elevated text-text-muted text-xs font-semibold uppercase tracking-wider hover:bg-[#F9FAFB] transition-colors"
                  >
                    Cancel
                  </button>
                </div>
              </form>
            )}
          </div>
        </div>
      )}

      {/* Filters */}
      <div className="flex items-center gap-3 mb-8">
        <div className="relative flex-1 max-w-xs">
          <Search size={14} className="absolute left-3 top-1/2 -translate-y-1/2 text-text-muted" />
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search account, provider..."
            className="w-full bg-elevated text-text-primary text-sm pl-9 pr-4 py-2.5 outline-none border border-border focus:border-[#1A1A1A] placeholder:text-text-muted"
          />
        </div>
        <div className="flex items-center gap-2">
          <Filter size={14} className="text-text-muted shrink-0" />
          <div className="flex gap-px bg-border rounded-sm overflow-hidden">
            {(["", "critical", "high", "medium", "low"] as const).map((r) => (
              <button
                key={r}
                onClick={() => { setRiskFilter(r); setPage(0); }}
                className={clsx(
                  "px-3 py-2 text-xs font-semibold uppercase tracking-wider transition-colors",
                  riskFilter === r ? "bg-[#F3F4F6] text-text-primary" : "bg-elevated text-text-muted hover:bg-[#F9FAFB]"
                )}
              >
                {r || "All"}
              </button>
            ))}
          </div>
        </div>
      </div>

      {loading ? (
        <PageLoader />
      ) : filtered.length === 0 ? (
        <div className="flex flex-col items-center justify-center py-24 text-center">
          <ArrowLeftRight size={40} className="text-text-muted mb-4" />
          <p className="text-text-primary font-semibold mb-1">No transactions yet</p>
          <p className="text-text-muted text-sm mb-5">
            {riskFilter || search
              ? "No transactions match your filter."
              : "Submit your first transaction to run a fraud score."}
          </p>
          {!riskFilter && !search && (
            <button
              onClick={openModal}
              className="flex items-center gap-2 px-4 py-2 bg-fraud text-white text-xs font-semibold uppercase tracking-wider hover:bg-[#c0001f] transition-colors"
            >
              <Plus size={13} /> Score Transaction
            </button>
          )}
        </div>
      ) : (
        <>
          <table className="w-full">
            <thead>
              <tr className="border-b border-border">
                {["Time", "Amount", "Sender", "Receiver", "Provider", "Fraud Score", "Risk", "Status", "Latency"].map((h) => (
                  <th key={h} className="text-left px-4 py-3 text-[10px] font-bold uppercase tracking-widest text-text-muted">
                    {h}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {filtered.map((tx) => (
                <tr
                  key={tx.id}
                  className="border-b border-border-subtle hover:bg-[#F9FAFB]"
                >
                  <td className="px-4 py-3 text-xs text-text-muted">
                    {formatDistanceToNow(new Date(tx.created_at), { addSuffix: true })}
                  </td>
                  <td className="px-4 py-3">
                    <span className="font-display text-text-primary">
                      {tx.amount.toLocaleString("en-ZM", { maximumFractionDigits: 0 })}
                    </span>
                    <span className="text-text-muted text-xs ml-1">{tx.currency}</span>
                  </td>
                  <td className="px-4 py-3 text-xs text-text-secondary font-mono">{tx.sender_account}</td>
                  <td className="px-4 py-3 text-xs text-text-secondary font-mono">{tx.receiver_account}</td>
                  <td className="px-4 py-3 text-xs text-text-muted uppercase font-semibold">{tx.provider ?? "-"}</td>
                  <td className="px-4 py-3 w-32">
                    <ScoreBar score={tx.fraud_score ?? 0} />
                  </td>
                  <td className="px-4 py-3">
                    {tx.risk_level ? (
                      <span className={clsx("text-xs font-semibold", riskColor[tx.risk_level])}>
                        {tx.risk_level.toUpperCase()}
                      </span>
                    ) : (
                      <span className="text-text-muted text-xs">-</span>
                    )}
                  </td>
                  <td className={clsx("px-4 py-3 text-xs font-semibold uppercase", STATUS_STYLES[tx.status] ?? "text-text-muted")}>
                    {tx.status.replace(/_/g, " ")}
                  </td>
                  <td className="px-4 py-3 text-xs font-display text-text-muted">
                    {tx.processing_time_ms ? `${tx.processing_time_ms}ms` : "-"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>

          <div className="flex items-center justify-between mt-6">
            <span className="text-text-muted text-xs">{filtered.length} transactions</span>
            <div className="flex gap-2">
              <button
                onClick={() => setPage((p) => Math.max(0, p - 1))}
                disabled={page === 0}
                className="px-4 py-2 bg-elevated text-xs font-semibold text-text-muted hover:bg-[#F9FAFB] disabled:opacity-30 transition-colors"
              >
                Previous
              </button>
              <span className="px-4 py-2 bg-elevated text-xs text-text-muted">Page {page + 1}</span>
              <button
                onClick={() => setPage((p) => p + 1)}
                disabled={filtered.length < PAGE_SIZE}
                className="px-4 py-2 bg-elevated text-xs font-semibold text-text-muted hover:bg-[#F9FAFB] disabled:opacity-30 transition-colors"
              >
                Next
              </button>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
