import { useEffect, useRef, useState } from "react";
import { leadsApi } from "../../services/api";
import type { LeadInvestigation } from "../../types";
import { Loader2, Search, Upload, X } from "lucide-react";

interface Props {
  onResult: (investigation: LeadInvestigation) => void;
  onError: (message: string | null) => void;
  loading: boolean;
  setLoading: (loading: boolean) => void;
}

const POLL_INTERVAL_MS = 4000;
const TERMINAL_STATUSES = new Set(["completed", "partial", "failed"]);

export function DeepSearchForm({ onResult, onError, loading, setLoading }: Props) {
  const [fullName, setFullName] = useState("");
  const [phone, setPhone] = useState("");
  const [photo, setPhoto] = useState<File | null>(null);
  const pollRef = useRef<ReturnType<typeof setInterval> | null>(null);

  useEffect(() => {
    return () => {
      if (pollRef.current) clearInterval(pollRef.current);
    };
  }, []);

  function stopPolling() {
    if (pollRef.current) {
      clearInterval(pollRef.current);
      pollRef.current = null;
    }
    setLoading(false);
  }

  async function handleSubmit() {
    if (!fullName.trim() || !phone.trim()) return;
    onError(null);
    setLoading(true);
    try {
      const res = await leadsApi.deepSearch({ full_name: fullName.trim(), phone: phone.trim(), photo: photo || undefined });
      const jobId = res.data.investigation_id;

      const poll = async () => {
        try {
          const statusRes = await leadsApi.getDeepSearchStatus(jobId);
          onResult(statusRes.data);
          if (TERMINAL_STATUSES.has(statusRes.data.status)) {
            stopPolling();
          }
        } catch (e: any) {
          onError(e?.response?.data?.detail || "Lost connection while checking search status.");
          stopPolling();
        }
      };

      await poll();
      pollRef.current = setInterval(poll, POLL_INTERVAL_MS);
    } catch (e: any) {
      onError(e?.response?.data?.detail || "Deep search failed to start. Please try again.");
      setLoading(false);
    }
  }

  return (
    <div className="space-y-3">
      <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
        <input
          type="text"
          value={fullName}
          onChange={(e) => setFullName(e.target.value)}
          placeholder="Full name..."
          disabled={loading}
          className="w-full px-4 py-3 bg-elevated text-text-primary text-sm outline-none focus:ring-1 focus:ring-fraud placeholder:text-text-muted disabled:opacity-60"
        />
        <input
          type="text"
          value={phone}
          onChange={(e) => setPhone(e.target.value)}
          placeholder="+260 97X XXX XXX"
          disabled={loading}
          className="w-full px-4 py-3 bg-elevated text-text-primary text-sm outline-none focus:ring-1 focus:ring-fraud placeholder:text-text-muted disabled:opacity-60"
        />
      </div>

      <div className="flex items-center gap-3">
        <label className="flex items-center gap-2 px-4 py-2.5 bg-elevated text-xs text-text-secondary cursor-pointer hover:text-text-primary transition-colors">
          <Upload className="w-4 h-4" />
          {photo ? photo.name : "Attach photo (optional)"}
          <input
            type="file"
            accept="image/jpeg,image/png,image/webp"
            className="hidden"
            disabled={loading}
            onChange={(e) => setPhoto(e.target.files?.[0] || null)}
          />
        </label>
        {photo && !loading && (
          <button onClick={() => setPhoto(null)} className="text-text-muted hover:text-fraud transition-colors">
            <X className="w-4 h-4" />
          </button>
        )}

        <button
          onClick={handleSubmit}
          disabled={loading || !fullName.trim() || !phone.trim()}
          className="ml-auto flex items-center gap-2 px-6 py-3 bg-fraud text-white text-xs font-semibold uppercase tracking-wider hover:bg-fraud/90 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
        >
          {loading ? <Loader2 className="w-5 h-5 animate-spin" /> : <Search className="w-5 h-5" />}
          Deep Search
        </button>
      </div>

      {loading && (
        <p className="text-xs text-text-muted">
          Searching name/phone via OSINT and checking the photo against prior submissions -- this can take up to
          3 minutes.
        </p>
      )}
    </div>
  );
}
