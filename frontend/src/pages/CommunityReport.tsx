import { useState, useEffect } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import {
  AlertTriangle, CheckCircle, Upload,
} from "lucide-react";
import axios from "axios";

const BASE = import.meta.env.VITE_API_URL || "";
const api = axios.create({ baseURL: `${BASE}/api/v1` });

interface ScamReport {
  id: string;
  phone_number: string;
  category: string;
  description: string;
  message_text: string | null;
  evidence_urls: string[] | null;
  evidence_description: string | null;
  status: "pending" | "verified" | "rejected";
  upvotes: number;
  created_at: string;
}

const CATEGORIES = [
  { value: "mobile_money_fraud", label: "Mobile Money Fraud" },
  { value: "impersonation", label: "Impersonation" },
  { value: "phishing", label: "Phishing" },
  { value: "investment_scam", label: "Investment Scam" },
  { value: "loan_fraud", label: "Loan Fraud" },
  { value: "other", label: "Other" },
];

function CategoryLabel({ cat }: { cat: string }) {
  return (
    <span className="inline-block px-2 py-0.5 text-[11px] font-medium bg-elevated text-text-secondary border border-border mr-1.5 mb-1">
      {CATEGORIES.find((c) => c.value === cat)?.label ?? cat}
    </span>
  );
}

export function CommunityReport() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const [showSubmit, setShowSubmit] = useState(true);
  const [form, setForm] = useState({
    phone_number: searchParams.get("phone") || "",
    category: "mobile_money_fraud",
    description: "",
    message_text: "",
    reporter_email: "",
    evidence_description: "",
  });
  const [submitting, setSubmitting] = useState(false);
  const [submitSuccess, setSubmitSuccess] = useState(false);
  const [lastReportId, setLastReportId] = useState("");
  const [uploadFile, setUploadFile] = useState<File | null>(null);
  const [uploading, setUploading] = useState(false);
  const [recentReports, setRecentReports] = useState<ScamReport[]>([]);

  useEffect(() => {
    api.get("/community/reports?limit=10").then((r) => setRecentReports(r.data)).catch(() => {});
  }, []);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!form.phone_number || !form.description) return;
    setSubmitting(true);
    try {
      const r = await api.post("/community/reports", form);
      setLastReportId(r.data.id);
      if (uploadFile) {
        setUploading(true);
        const fd = new FormData();
        fd.append("file", uploadFile);
        await api.post(`/community/reports/${r.data.id}/upload`, fd, {
          headers: { "Content-Type": "multipart/form-data" },
        });
        setUploading(false);
      }
      setSubmitSuccess(true);
      setForm({ phone_number: "", category: "mobile_money_fraud", description: "", message_text: "", reporter_email: "", evidence_description: "" });
      setUploadFile(null);
      api.get("/community/reports?limit=10").then((res) => setRecentReports(res.data)).catch(() => {});
    } catch {
      alert("Submission failed. Please try again.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="min-h-screen bg-black text-text-primary font-sans">
      <header className="bg-surface sticky top-0 z-50">
        <div className="max-w-6xl mx-auto px-6 py-4 flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <span className="font-display text-text-primary text-xl tracking-wide">
              FRAUDSENSE<span className="text-fraud"> LABS</span>
            </span>
          </div>
          <nav className="hidden md:flex items-center gap-6">
            <a href="/community/lookup" className="text-sm text-text-secondary hover:text-text-primary transition-colors">Lookup</a>
            <a href="/community/report" className="text-sm text-fraud font-medium transition-colors">Report</a>
            <a href="/community/api" className="text-sm text-text-secondary hover:text-text-primary transition-colors">API</a>
            <button
              onClick={() => navigate("/login")}
              className="px-4 py-2 text-text-secondary text-sm font-medium hover:text-text-primary transition-colors"
            >
              Sign In
            </button>
            <button
              onClick={() => navigate("/login")}
              className="px-4 py-2 bg-fraud text-white text-sm font-bold hover:bg-fraud/90 transition-colors"
            >
              Research Login
            </button>
          </nav>
        </div>
      </header>

      <section className="border-t border-border">
        <div className="max-w-6xl mx-auto px-6 py-20">
          <div className="flex items-center justify-between mb-6">
            <div>
              <p className="text-fraud text-xs font-bold tracking-widest uppercase mb-1">Community Reporting</p>
              <h2 className="font-display text-2xl text-text-primary">Report a Scam Number</h2>
              <p className="text-text-secondary text-sm mt-1 max-w-xl">
                Help protect others by reporting phone numbers used in scams. FraudSense Labs reviews submissions before publishing them to the shared dataset.
              </p>
            </div>
            <button
              onClick={() => setShowSubmit(!showSubmit)}
              className="px-4 py-2.5 bg-fraud text-white text-sm font-bold hover:bg-fraud/90 transition-colors shrink-0"
            >
              {showSubmit ? "Cancel" : "+ Submit Report"}
            </button>
          </div>

          {showSubmit && !submitSuccess && (
            <form onSubmit={handleSubmit} className="bg-surface p-6 mb-8">
              <div className="grid grid-cols-2 gap-4 mb-4">
                <div>
                  <label className="block text-xs text-text-muted uppercase tracking-wider mb-2">Phone Number *</label>
                  <input
                    required
                    value={form.phone_number}
                    onChange={(e) => setForm({ ...form, phone_number: e.target.value })}
                    placeholder="+260 97X XXX XXX"
                    className="w-full bg-elevated border border-border px-3 py-2.5 text-text-primary text-sm outline-none focus:border-fraud transition-colors"
                  />
                </div>
                <div>
                  <label className="block text-xs text-text-muted uppercase tracking-wider mb-2">Category *</label>
                  <select
                    value={form.category}
                    onChange={(e) => setForm({ ...form, category: e.target.value })}
                    className="w-full bg-elevated border border-border px-3 py-2.5 text-text-primary text-sm outline-none focus:border-fraud transition-colors"
                  >
                    {CATEGORIES.map((c) => (
                      <option key={c.value} value={c.value}>{c.label}</option>
                    ))}
                  </select>
                </div>
              </div>

              <div className="mb-4">
                <label className="block text-xs text-text-muted uppercase tracking-wider mb-2">What happened? *</label>
                <textarea
                  required
                  value={form.description}
                  onChange={(e) => setForm({ ...form, description: e.target.value })}
                  rows={4}
                  placeholder="Describe the scam in detail. Include dates, amounts, and how you were contacted."
                  className="w-full bg-elevated border border-border px-3 py-2.5 text-text-primary text-sm outline-none focus:border-fraud transition-colors resize-none"
                />
              </div>

              <div className="mb-4">
                <label className="block text-xs text-text-muted uppercase tracking-wider mb-2">
                  Paste the exact scam message (optional, if you still have it)
                </label>
                <textarea
                  value={form.message_text}
                  onChange={(e) => setForm({ ...form, message_text: e.target.value })}
                  rows={3}
                  placeholder="Copy-paste the exact SMS or WhatsApp text word-for-word -- not a summary. This is what actually helps us detect the same scam automatically next time."
                  className="w-full bg-elevated border border-border px-3 py-2.5 text-text-primary text-sm font-mono outline-none focus:border-fraud transition-colors resize-none"
                />
              </div>

              <div className="grid grid-cols-2 gap-4 mb-4">
                <div>
                  <label className="block text-xs text-text-muted uppercase tracking-wider mb-2">Your Email (optional)</label>
                  <input
                    type="email"
                    value={form.reporter_email}
                    onChange={(e) => setForm({ ...form, reporter_email: e.target.value })}
                    placeholder="for follow-up only, not published"
                    className="w-full bg-elevated border border-border px-3 py-2.5 text-text-primary text-sm outline-none focus:border-fraud transition-colors"
                  />
                </div>
                <div>
                  <label className="block text-xs text-text-muted uppercase tracking-wider mb-2">Upload Evidence (optional)</label>
                  <label className="flex items-center gap-2 w-full bg-elevated border border-border px-3 py-2.5 text-text-muted text-sm cursor-pointer hover:border-fraud transition-colors">
                    <Upload size={14} />
                    {uploadFile ? uploadFile.name : "Screenshot or PDF (max 10MB)"}
                    <input
                      type="file"
                      accept="image/jpeg,image/png,image/webp,application/pdf"
                      className="hidden"
                      onChange={(e) => setUploadFile(e.target.files?.[0] ?? null)}
                    />
                  </label>
                </div>
              </div>

              <button
                type="submit"
                disabled={submitting || uploading}
                className="px-6 py-2.5 bg-fraud text-white text-sm font-bold hover:bg-fraud/90 transition-colors disabled:opacity-50"
              >
                {submitting ? "Submitting..." : uploading ? "Uploading evidence..." : "Submit Report"}
              </button>
            </form>
          )}

          {submitSuccess && (
            <div className="bg-safe/10 border border-safe/30 p-5 mb-8 flex items-start gap-3">
              <CheckCircle size={18} className="text-safe shrink-0 mt-0.5" />
              <div>
                <p className="text-safe font-semibold text-sm">Report submitted successfully</p>
                <p className="text-text-secondary text-sm mt-1">
                  Thank you. Your report is under review and will be published once verified. Report ID:{" "}
                  <span className="font-mono text-text-primary">{lastReportId.slice(0, 8)}</span>
                </p>
                <button onClick={() => { setSubmitSuccess(false); setShowSubmit(false); }} className="text-xs text-text-muted hover:text-text-primary mt-2">
                  Close
                </button>
              </div>
            </div>
          )}

          {recentReports.length > 0 && (
            <div>
              <p className="text-text-muted text-xs uppercase tracking-wider font-semibold mb-3">Recent Community Reports</p>
              <div>
                <table className="w-full text-sm">
                  <thead>
                    <tr className="border-b border-border bg-elevated">
                      <th className="text-left px-4 py-3 text-text-muted text-xs uppercase tracking-wider font-semibold">Phone</th>
                      <th className="text-left px-4 py-3 text-text-muted text-xs uppercase tracking-wider font-semibold">Category</th>
                      <th className="text-left px-4 py-3 text-text-muted text-xs uppercase tracking-wider font-semibold">Status</th>
                      <th className="text-left px-4 py-3 text-text-muted text-xs uppercase tracking-wider font-semibold">Date</th>
                      <th className="text-left px-4 py-3 text-text-muted text-xs uppercase tracking-wider font-semibold">Upvotes</th>
                    </tr>
                  </thead>
                  <tbody>
                    {recentReports.map((r) => (
                      <tr key={r.id} className="border-b border-border last:border-0 hover:bg-elevated/40 transition-colors">
                        <td className="px-4 py-3 font-mono text-text-primary text-xs">{r.phone_number}</td>
                        <td className="px-4 py-3">
                          <CategoryLabel cat={r.category} />
                        </td>
                        <td className="px-4 py-3">
                          {r.status === "verified" ? (
                            <span className="text-safe text-xs font-bold">Verified</span>
                          ) : (
                            <span className="text-text-muted text-xs">Pending</span>
                          )}
                        </td>
                        <td className="px-4 py-3 text-text-muted text-xs">{new Date(r.created_at).toLocaleDateString()}</td>
                        <td className="px-4 py-3 text-text-muted text-xs">{r.upvotes}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </div>
      </section>

      <footer className="border-t border-border bg-surface">
        <div className="max-w-6xl mx-auto px-6 py-12">
          <div className="flex items-start justify-between mb-6">
            <div>
              <div className="flex items-center gap-2 mb-2">
                <span className="font-display text-text-primary text-lg">FRAUDSENSE<span className="text-fraud"> LABS</span></span>
              </div>
              <p className="text-text-muted text-xs max-w-xs leading-relaxed">
                Open fraud research infrastructure for Zambia and the region.
              </p>
            </div>
            <div className="flex gap-10 text-xs">
              <div>
                <p className="text-text-muted uppercase tracking-widest font-bold mb-2">Tools</p>
                <div className="space-y-1.5">
                  <a href="/community/lookup" className="block text-text-secondary hover:text-text-primary transition-colors">Number Lookup</a>
                  <a href="/community/report" className="block text-text-secondary hover:text-text-primary transition-colors">Report a Scam</a>
                  <a href="/community/api" className="block text-text-secondary hover:text-text-primary transition-colors">Open API</a>
                  <a href="/extension.zip" className="block text-text-secondary hover:text-text-primary transition-colors">Browser Extension</a>
                </div>
              </div>
              <div>
                <p className="text-text-muted uppercase tracking-widest font-bold mb-2">Company</p>
                <div className="space-y-1.5">
                  <button onClick={() => navigate("/login")} className="block text-text-secondary hover:text-text-primary transition-colors">Sign In</button>
                  <a href="/community" className="block text-text-secondary hover:text-text-primary transition-colors">Community Hub</a>
                </div>
              </div>
            </div>
          </div>
          <div className="flex items-center justify-between pt-5">
            <p className="text-text-muted text-xs">
              (c) {new Date().getFullYear()} FraudSense Labs
            </p>
            <div className="flex items-center gap-2 text-text-muted text-xs">
              <AlertTriangle size={11} />
              <span>Community reports are user-submitted. Verify before acting on any information.</span>
            </div>
          </div>
        </div>
      </footer>
    </div>
  );
}
