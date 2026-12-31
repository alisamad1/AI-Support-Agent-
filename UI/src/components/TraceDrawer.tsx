import { useState } from "react";
import type { TraceEvent } from "../types";

interface TraceDrawerProps {
  sessionId: string;
  traces: TraceEvent[];
  loading: boolean;
  error?: string | null;
  onRefresh: () => void;
}

export function TraceDrawer({ sessionId, traces, loading, error, onRefresh }: TraceDrawerProps) {
  const [filter, setFilter] = useState<string>("all");
  const types = ["all", ...Array.from(new Set(traces.map((t) => t.event_type)))];
  const visible = filter === "all" ? traces : traces.filter((t) => t.event_type === filter);

  return (
    <section className="flex flex-1 flex-col overflow-hidden rounded-2xl border border-slate-800/90 bg-slate-900/80 p-4 shadow-xl">
      <div className="mb-2.5 flex items-center justify-between gap-2">
        <div>
          <h2 className="text-sm font-semibold text-white">Graph Trace Inspector</h2>
          <p className="font-mono text-xs text-slate-400">{sessionId}</p>
        </div>
        <button
          type="button"
          onClick={onRefresh}
          disabled={loading}
          className="rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-1 text-xs text-slate-300 hover:border-slate-500 disabled:opacity-50"
        >
          {loading ? "Loading..." : "Reload"}
        </button>
      </div>

      {types.length > 1 && (
        <div className="mb-2.5 flex flex-wrap gap-1">
          {types.map((t) => (
            <button
              key={t}
              type="button"
              onClick={() => setFilter(t)}
              className={`rounded-md px-2 py-0.5 font-mono text-[10px] ${
                filter === t
                  ? "bg-indigo-500/25 text-indigo-200 ring-1 ring-indigo-500/50"
                  : "bg-slate-950 text-slate-400 hover:text-slate-200"
              }`}
            >
              {t}
            </button>
          ))}
        </div>
      )}

      {error ? (
        <div className="rounded-xl border border-rose-500/40 bg-rose-950/50 p-3 text-xs text-rose-200">
          {error}
        </div>
      ) : visible.length === 0 ? (
        <p className="rounded-xl border border-dashed border-slate-800 p-4 text-center text-xs text-slate-500">
          No trace events recorded for this session yet.
        </p>
      ) : (
        <div className="flex-1 space-y-2 overflow-y-auto pr-1">
          {visible.map((ev) => (
            <div key={ev.id} className="rounded-xl border border-slate-800 bg-slate-950 p-2.5 text-xs">
              <div className="flex items-center justify-between">
                <span className="rounded bg-indigo-500/15 px-2 py-0.5 font-mono text-[11px] font-medium text-indigo-300">
                  {ev.event_type}
                </span>
                <span className="font-mono text-[10px] text-slate-500">#{ev.id}</span>
              </div>
              <pre className="mt-2 overflow-x-auto rounded-lg bg-slate-900/90 p-2 font-mono text-[11px] text-slate-300">
                {JSON.stringify(ev.payload, null, 2)}
              </pre>
            </div>
          ))}
        </div>
      )}
    </section>
  );
}