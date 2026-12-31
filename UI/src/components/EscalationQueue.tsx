import type { EscalationItem } from "../types";

interface EscalationQueueProps {
  items: EscalationItem[];
  loading: boolean;
  error?: string | null;
  onRefresh: () => void;
  onSelectSession: (sessionId: string) => void;
}

export function EscalationQueue({
  items,
  loading,
  error,
  onRefresh,
  onSelectSession,
}: EscalationQueueProps) {
  return (
    <section className="rounded-xl border border-slate-800 bg-slate-900/90 p-4 shadow-lg">
      <div className="mb-3 flex items-center justify-between">
        <div>
          <h2 className="text-sm font-semibold text-slate-100">Escalation Queue</h2>
          <p className="text-xs text-slate-400">Persisted in store.db</p>
        </div>
        <button
          type="button"
          onClick={onRefresh}
          disabled={loading}
          className="rounded-md border border-slate-700 px-2.5 py-1 text-xs text-slate-300 hover:bg-slate-800 disabled:opacity-50"
        >
          {loading ? "Syncing..." : "Refresh"}
        </button>
      </div>

      {error ? (
        <div className="rounded-lg border border-rose-500/40 bg-rose-950/50 p-3 text-xs text-rose-200">
          {error}
        </div>
      ) : items.length === 0 ? (
        <p className="rounded-lg border border-dashed border-slate-800 p-4 text-center text-xs text-slate-500">
          No escalations recorded yet.
        </p>
      ) : (
        <div className="max-h-72 space-y-2 overflow-y-auto pr-1">
          {items.map((item) => (
            <button
              key={item.escalation_id}
              type="button"
              onClick={() => onSelectSession(item.session_id)}
              className="w-full rounded-lg border border-slate-800 bg-slate-950 p-3 text-left transition hover:border-amber-500/60"
            >
              <div className="flex items-center justify-between gap-2">
                <span className="font-mono text-xs font-semibold text-amber-300">
                  {item.escalation_id}
                </span>
                <span className="rounded bg-slate-800 px-1.5 py-0.5 text-[10px] uppercase text-slate-300">
                  {item.status}
                </span>
              </div>
              <div className="mt-1 text-xs text-slate-200">{item.summary}</div>
              <div className="mt-1.5 flex flex-wrap gap-2 text-[11px] text-slate-400">
                <span>Session: {item.session_id}</span>
                {item.order_id && <span>• Order: {item.order_id}</span>}
                <span>• Reason: {item.reason}</span>
              </div>
            </button>
          ))}
        </div>
      )}
    </section>
  );
}