import { useState, useEffect, useCallback } from "react";
import { Database, RefreshCw, Loader2 } from "lucide-react";
import type { ImportStatus } from "@/lib/types";

export function DataImportTab() {
  const [status, setStatus] = useState<ImportStatus | null>(null);
  const [loading, setLoading] = useState(true);
  const [syncing, setSyncing] = useState<string | null>(null);

  const fetchStatus = useCallback(async () => {
    try {
      const resp = await fetch("/api/settings/import/status", { credentials: "include" });
      if (resp.ok) {
        setStatus(await resp.json());
      }
    } catch {
      // ignore
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchStatus();
  }, [fetchStatus]);

  // Poll while jobs are active
  useEffect(() => {
    if (status?.active_jobs && status.active_jobs.length > 0) {
      const interval = setInterval(fetchStatus, 5000);
      return () => clearInterval(interval);
    }
  }, [status?.active_jobs, fetchStatus]);

  const triggerSync = async (type: "dhan" | "jugaad") => {
    setSyncing(type);
    try {
      const resp = await fetch(`/api/settings/import/${type}`, {
        method: "POST",
        credentials: "include",
      });
      if (resp.ok) {
        await fetchStatus();
      }
    } catch {
      // ignore
    } finally {
      setSyncing(null);
    }
  };

  const formatDate = (iso: string | null) => {
    if (!iso) return "Never";
    return new Date(iso).toLocaleString("en-IN", { timeZone: "Asia/Kolkata" });
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center py-12">
        <Loader2 size={24} className="animate-spin text-nova-cyan" />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Dhan Options Data */}
      <div className="cosmic-card p-5">
        <div className="flex items-center justify-between mb-3">
          <h3 className="text-star-white font-semibold flex items-center gap-2">
            <Database size={16} className="text-nova-cyan" />
            Dhan Options Data
          </h3>
          <button
            onClick={() => triggerSync("dhan")}
            disabled={syncing === "dhan"}
            className="text-xs px-3 py-1.5 rounded-md bg-cosmic-dark/50 border border-cosmic-border text-moonlight hover:text-nova-cyan hover:border-nova-cyan/30 transition-colors disabled:opacity-40 flex items-center gap-1"
          >
            {syncing === "dhan" ? (
              <Loader2 size={12} className="animate-spin" />
            ) : (
              <RefreshCw size={12} />
            )}
            Sync Now
          </button>
        </div>
        <div className="grid grid-cols-2 gap-4 text-sm">
          <div>
            <span className="text-dim">Last Sync</span>
            <p className="text-moonlight">{formatDate(status?.dhan_last_sync ?? null)}</p>
          </div>
          <div>
            <span className="text-dim">Files</span>
            <p className="text-moonlight">{status?.dhan_rows ?? 0}</p>
          </div>
        </div>
      </div>

      {/* NSE Bhavcopies */}
      <div className="cosmic-card p-5">
        <div className="flex items-center justify-between mb-3">
          <h3 className="text-star-white font-semibold flex items-center gap-2">
            <Database size={16} className="text-nova-cyan" />
            NSE Bhavcopies (jugaad-data)
          </h3>
          <button
            onClick={() => triggerSync("jugaad")}
            disabled={syncing === "jugaad"}
            className="text-xs px-3 py-1.5 rounded-md bg-cosmic-dark/50 border border-cosmic-border text-moonlight hover:text-nova-cyan hover:border-nova-cyan/30 transition-colors disabled:opacity-40 flex items-center gap-1"
          >
            {syncing === "jugaad" ? (
              <Loader2 size={12} className="animate-spin" />
            ) : (
              <RefreshCw size={12} />
            )}
            Sync Now
          </button>
        </div>
        <div className="grid grid-cols-2 gap-4 text-sm">
          <div>
            <span className="text-dim">Last Sync</span>
            <p className="text-moonlight">{formatDate(status?.jugaad_last_sync ?? null)}</p>
          </div>
          <div>
            <span className="text-dim">Files</span>
            <p className="text-moonlight">{status?.jugaad_rows ?? 0}</p>
          </div>
        </div>
      </div>

      {/* Active Jobs */}
      {status?.active_jobs && status.active_jobs.length > 0 && (
        <div className="cosmic-card p-5">
          <h3 className="text-star-white font-semibold mb-3">Active Jobs</h3>
          <div className="space-y-2">
            {status.active_jobs.map((job) => (
              <div key={job} className="flex items-center gap-2 text-sm text-moonlight">
                <Loader2 size={14} className="animate-spin text-nova-cyan" />
                {job}
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
