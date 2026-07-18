import { useEffect, useState, useRef } from "react";
import { Header } from "../components/Layout/Header";
import { PageLoader } from "../components/Common/Spinner";
import { trainingApi } from "../services/api";
import {
  TrainingBatch, TrainingBatchDetail, TrainingOverview,
  UploadTrainingDataResponse, ConfirmTrainingResponse,
} from "../types";
import {
  Upload, Database, CheckCircle, XCircle, RefreshCw,
  AlertTriangle, FileText, Trash2, Eye, BarChart3,
} from "lucide-react";
import clsx from "clsx";

const STATUS_COLORS: Record<string, string> = {
  pending: "text-text-muted",
  validating: "text-blue-500",
  valid: "text-safe",
  invalid: "text-fraud",
  training: "text-warning",
  completed: "text-safe",
  failed: "text-fraud",
};

export function Training() {
  const [overview, setOverview] = useState<TrainingOverview | null>(null);
  const [batches, setBatches] = useState<TrainingBatch[]>([]);
  const [loading, setLoading] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [confirming, setConfirming] = useState<string | null>(null);
  const [uploadResult, setUploadResult] = useState<UploadTrainingDataResponse | null>(null);
  const [previewData, setPreviewData] = useState<Record<string, string>[]>([]);
  const [columnMapping, setColumnMapping] = useState<Record<string, string>>({});
  const [msg, setMsg] = useState("");
  const [selectedBatch, setSelectedBatch] = useState<TrainingBatchDetail | null>(null);
  const fileRef = useRef<HTMLInputElement>(null);

  async function fetchData() {
    setLoading(true);
    try {
      const [oRes, bRes] = await Promise.all([
        trainingApi.overview(),
        trainingApi.batches({ limit: 50 }),
      ]);
      setOverview(oRes.data);
      setBatches(bRes.data);
    } catch {
      // ignore
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => { fetchData(); }, []);

  async function handleFileUpload(files: FileList | null) {
    if (!files || files.length === 0) return;
    const file = files[0];
    if (!file.name.endsWith(".csv") && !file.name.endsWith(".tsv")) {
      setMsg("Only CSV and TSV files are supported");
      return;
    }
    setUploading(true);
    setMsg("");
    setUploadResult(null);
    try {
      const res = await trainingApi.upload(file);
      const data: UploadTrainingDataResponse = res.data;
      setUploadResult(data);
      setPreviewData(data.preview);

      if (data.preview.length > 0) {
        const headers = Object.keys(data.preview[0]);
        const mapping: Record<string, string> = {};
        const expected = ["amount", "sender_account", "receiver_account", "is_fraud", "currency", "provider", "payment_method", "merchant_category", "is_vpn", "is_proxy"];
        const aliases: Record<string, string> = {
          fraud: "is_fraud", label: "is_fraud", target: "is_fraud", class: "is_fraud",
          sender: "sender_account", receiver: "receiver_account", recipient: "receiver_account",
          from: "sender_account", to: "receiver_account",
        };
        for (const h of headers) {
          const key = h.toLowerCase().replace(/[\s-]/g, "_");
          mapping[h] = aliases[key] || (expected.includes(key) ? key : h);
        }
        setColumnMapping(mapping);
      }
    } catch (err: any) {
      setMsg(err?.response?.data?.detail || "Upload failed");
    } finally {
      setUploading(false);
    }
  }

  async function handleConfirm() {
    if (!uploadResult) return;
    setConfirming(uploadResult.batch_id);
    setMsg("");
    try {
      const res = await trainingApi.confirm(uploadResult.batch_id, {
        column_mapping: columnMapping,
        trigger_retrain: true,
      });
      const data: ConfirmTrainingResponse = res.data;
      setMsg(data.message);
      setUploadResult(null);
      setPreviewData([]);
      await fetchData();
    } catch (err: any) {
      setMsg(err?.response?.data?.detail || "Confirmation failed");
    } finally {
      setConfirming(null);
    }
  }

  const statusSummary = overview ? [
    { label: "Uploads", value: overview.total_batches, icon: Upload, color: "text-blue-500" },
    { label: "Samples", value: overview.total_samples, icon: Database, color: "text-text-primary" },
    { label: "Fraud", value: overview.total_fraud, icon: AlertTriangle, color: "text-fraud" },
    { label: "Legit", value: overview.total_legit, icon: CheckCircle, color: "text-safe" },
  ] : [];

  if (loading) return <PageLoader />;

  return (
    <div className="fade-in pb-12">
      <Header title="Model Training" subtitle="Upload data, map columns, and retrain models" />

      <div className="px-6">
        {/* Stats bar */}
        <div className="flex border border-border mb-8">
          {statusSummary.map((s, i) => (
            <div key={s.label} className={clsx("flex-1 px-5 py-4", i < statusSummary.length - 1 && "border-r border-border")}>
              <div className="flex items-center gap-2 mb-1">
                <s.icon size={14} className={s.color} />
                <p className="text-[10px] font-bold uppercase tracking-widest text-text-muted">{s.label}</p>
              </div>
              <p className={clsx("font-display text-xl", s.color)}>{s.value.toLocaleString()}</p>
            </div>
          ))}
        </div>

        {/* Upload section */}
        <div className="border-b border-border pb-8 mb-8">
          <h3 className="text-[10px] font-bold uppercase tracking-widest text-text-muted mb-5 flex items-center gap-2">
            <Upload size={14} className="text-fraud" /> Upload Training Data
          </h3>

          {/* Sample data download */}
          <div className="flex items-center justify-between mb-6">
            <div>
              <p className="text-xs text-text-primary font-semibold">Need sample data to start?</p>
              <p className="text-[10px] text-text-muted mt-0.5">Download a realistic CSV with 200 Zambian mobile money transactions (8% fraud rate)</p>
            </div>
            <a
              href={trainingApi.downloadSample()}
              download
              className="shrink-0 px-4 py-2 bg-fraud text-white text-xs font-semibold uppercase tracking-wider hover:opacity-90 flex items-center gap-2"
            >
              <FileText size={12} /> Download Sample CSV
            </a>
          </div>

          <div
            onClick={() => fileRef.current?.click()}
            className="border border-dashed border-border hover:border-[#1A1A1A] transition-colors p-10 text-center cursor-pointer mb-5"
          >
            <Upload size={24} className="mx-auto mb-2 text-text-muted" />
            <p className="text-sm text-text-secondary mb-1">Drop a CSV or TSV file here, or click to browse</p>
            <p className="text-[10px] text-text-muted">Expected columns: amount, sender_account, receiver_account, is_fraud (required) + optional fields</p>
            <input
              ref={fileRef}
              type="file"
              accept=".csv,.tsv"
              className="hidden"
              onChange={(e) => handleFileUpload(e.target.files)}
            />
          </div>

          {/* Preview + Mapping */}
          {uploadResult && previewData.length > 0 && (
            <div className="space-y-5">
              <div>
                <p className="text-[10px] font-bold uppercase tracking-widest text-text-muted mb-3">
                  Preview — {uploadResult.row_count} rows loaded
                </p>
                <div className="overflow-x-auto mb-5">
                  <table className="w-full text-xs border-collapse">
                    <thead>
                      <tr className="border-b border-border">
                        {Object.keys(previewData[0]).map((h) => (
                          <th key={h} className="py-2 px-2 text-left text-[10px] font-bold uppercase text-text-muted whitespace-nowrap">{h}</th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {previewData.map((row, i) => (
                        <tr key={i} className="border-b border-border hover:bg-[#F9FAFB]">
                          {Object.values(row).map((val, j) => (
                            <td key={j} className="py-1.5 px-2 text-text-secondary truncate max-w-[150px]">{val}</td>
                          ))}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>

                <p className="text-[10px] font-bold uppercase tracking-widest text-text-muted mb-3">Column Mapping</p>
                <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3 mb-5">
                  {Object.entries(columnMapping).map(([orig, mapped]) => (
                    <div key={orig} className="flex items-center gap-2 text-xs px-3 py-2 hover:bg-[#F9FAFB]">
                      <span className="text-text-muted truncate max-w-[100px]">{orig}</span>
                      <span className="text-text-muted">&rarr;</span>
                      <select
                        value={mapped}
                        onChange={(e) => setColumnMapping((prev) => ({ ...prev, [orig]: e.target.value }))}
                        className="border border-border focus:border-[#1A1A1A] text-text-primary text-xs px-2 py-1 flex-1 bg-transparent"
                      >
                        <option value="ignore">Ignore</option>
                        <option value="amount">amount</option>
                        <option value="sender_account">sender_account</option>
                        <option value="receiver_account">receiver_account</option>
                        <option value="is_fraud">is_fraud</option>
                        <option value="currency">currency</option>
                        <option value="provider">provider</option>
                        <option value="payment_method">payment_method</option>
                        <option value="merchant_category">merchant_category</option>
                        <option value="is_vpn">is_vpn</option>
                        <option value="is_proxy">is_proxy</option>
                      </select>
                    </div>
                  ))}
                </div>
              </div>

              <button onClick={handleConfirm} disabled={confirming !== null}
                className="px-4 py-2 bg-fraud text-white text-xs font-semibold uppercase tracking-wider hover:opacity-90 disabled:opacity-50 flex items-center gap-2"
              >
                {confirming ? <RefreshCw size={12} className="animate-spin" /> : <BarChart3 size={12} />}
                {confirming ? "Processing..." : "Validate & Train Model"}
              </button>
            </div>
          )}

          {msg && (
            <div className="flex items-start gap-2 p-3 text-xs text-text-secondary mt-4 border border-border">
              <AlertTriangle size={12} className="text-warning shrink-0 mt-0.5" />
              {msg}
            </div>
          )}
        </div>

        {/* Batch history */}
        <div>
          <h3 className="text-[10px] font-bold uppercase tracking-widest text-text-muted mb-5">Upload History</h3>
          {batches.length === 0 ? (
            <p className="text-xs text-text-muted italic">No training data uploaded yet.</p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse text-xs">
                <thead>
                  <tr className="border-b border-border">
                    <th className="py-3 px-2 text-[10px] font-bold uppercase text-text-muted">File</th>
                    <th className="py-3 px-2 text-[10px] font-bold uppercase text-text-muted">Rows</th>
                    <th className="py-3 px-2 text-[10px] font-bold uppercase text-text-muted">Valid</th>
                    <th className="py-3 px-2 text-[10px] font-bold uppercase text-text-muted">Errors</th>
                    <th className="py-3 px-2 text-[10px] font-bold uppercase text-text-muted">Fraud</th>
                    <th className="py-3 px-2 text-[10px] font-bold uppercase text-text-muted">Status</th>
                    <th className="py-3 px-2 text-[10px] font-bold uppercase text-text-muted">Model</th>
                    <th className="py-3 px-2 text-[10px] font-bold uppercase text-text-muted">Date</th>
                  </tr>
                </thead>
                <tbody>
                  {batches.map((b) => (
                    <tr key={b.id} className="border-b border-border hover:bg-[#F9FAFB]">
                      <td className="py-3 px-2 font-mono text-text-primary truncate max-w-[200px]">{b.original_filename}</td>
                      <td className="py-3 px-2 text-text-secondary">{b.row_count}</td>
                      <td className="py-3 px-2 text-safe">{b.valid_rows}</td>
                      <td className="py-3 px-2 text-fraud">{b.error_rows || "—"}</td>
                      <td className="py-3 px-2 text-text-secondary">{b.fraud_count}</td>
                      <td className="py-3 px-2">
                        <span className={clsx("text-[10px] font-bold uppercase", STATUS_COLORS[b.status])}>
                          {b.status}
                        </span>
                      </td>
                      <td className="py-3 px-2 font-mono text-text-muted">{b.model_version?.slice(0, 12) || "—"}</td>
                      <td className="py-3 px-2 text-text-muted">{new Date(b.created_at).toLocaleDateString()}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
