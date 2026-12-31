import { useCallback, useEffect, useState } from "react";
import { checkBackendHealth, fetchEscalations, fetchSessionTraces } from "./api";
import { ChatWidget } from "./components/ChatWidget";
import { EscalationQueue } from "./components/EscalationQueue";
import { TraceDrawer } from "./components/TraceDrawer";
import type { EscalationItem, SeedOrderPreview, TraceEvent } from "./types";

const SEED_ORDERS: SeedOrderPreview[] = [
  {
    order_id: "ORD-1001",
    status: "delivered",
    days_since_delivery: 5,
    items: [{ sku: "TEE-BLK-M", name: "Core Tee", unit_price: 45 }],
    note: "Auto-return eligible",
  },
  {
    order_id: "ORD-1002",
    status: "delivered",
    days_since_delivery: 8,
    items: [{ sku: "COAT-NAV-L", name: "Navy Coat", unit_price: 220 }],
    note: ">$150 · Escalates",
  },
  {
    order_id: "ORD-1003",
    status: "delivered",
    days_since_delivery: 42,
    items: [{ sku: "SHOE-WHT-9", name: "Runner", unit_price: 95 }],
    note: ">30d · Blocked",
  },
];

export default function App() {
  const [sessionId, setSessionId] = useState("mem-1");
  const [backendOnline, setBackendOnline] = useState(false);
  const [escalations, setEscalations] = useState<EscalationItem[]>([]);
  const [traces, setTraces] = useState<TraceEvent[]>([]);
  const [loadingEsc, setLoadingEsc] = useState(false);
  const [loadingTraces, setLoadingTraces] = useState(false);
  const [escError, setEscError] = useState<string | null>(null);
  const [traceError, setTraceError] = useState<string | null>(null);

  const refreshHealth = useCallback(async () => {
    setBackendOnline(await checkBackendHealth());
  }, []);

  const loadEscalations = useCallback(async () => {
    setLoadingEsc(true);
    setEscError(null);
    try {
      setEscalations(await fetchEscalations());
    } catch (err) {
      setEscError(err instanceof Error ? err.message : "Failed to load escalations");
    } finally {
      setLoadingEsc(false);
    }
  }, []);

  const loadTraces = useCallback(async (targetSession: string) => {
    const trimmed = targetSession.trim();
    if (!trimmed) return;
    setLoadingTraces(true);
    setTraceError(null);
    try {
      setTraces(await fetchSessionTraces(trimmed));
    } catch (err) {
      setTraces([]);
      setTraceError(err instanceof Error ? err.message : "Failed to load traces");
    } finally {
      setLoadingTraces(false);
    }
  }, []);

  useEffect(() => {
    refreshHealth();
    loadEscalations();
    const timer = setInterval(refreshHealth, 8000);
    return () => clearInterval(timer);
  }, [refreshHealth, loadEscalations]);

  useEffect(() => {
    loadTraces(sessionId);
  }, [sessionId, loadTraces]);

  const handleTurnComplete = useCallback(() => {
    refreshHealth();
    loadEscalations();
    loadTraces(sessionId);
  }, [refreshHealth, loadEscalations, loadTraces, sessionId]);

  return (
    <div className="flex min-h-screen flex-col">
      <header className="sticky top-0 z-20 border-b border-slate-800/80 bg-slate-950/85 backdrop-blur-md">
        <div className="mx-auto flex max-w-[1440px] flex-wrap items-center justify-between gap-4 px-6 py-3">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-indigo-500/20 text-xs font-bold tracking-wider text-indigo-300 ring-1 ring-indigo-400/35">
              AI
            </div>
            <div>
              <div className="flex items-center gap-2.5">
                <h1 className="text-sm font-semibold tracking-tight text-white sm:text-base">
                  AI Support Agent Console
                </h1>
                <span className="hidden rounded-md border border-slate-800 bg-slate-900 px-2 py-0.5 font-mono text-[10px] text-slate-400 sm:inline-block">
                  thread: {sessionId}
                </span>
              </div>
              <p className="text-[11px] text-slate-400">
                FastAPI · LangGraph · SQLite (store.db &amp; checkpoints.db) · Langfuse
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2 text-xs">
            <div className="rounded-lg border border-slate-800 bg-slate-900/90 px-3 py-1.5 text-slate-300">
              Escalations{" "}
              <span className="ml-1 font-mono font-semibold text-amber-300">
                {escalations.length}
              </span>
            </div>
            <div className="rounded-lg border border-slate-800 bg-slate-900/90 px-3 py-1.5 text-slate-300">
              Traces{" "}
              <span className="ml-1 font-mono font-semibold text-indigo-300">
                {traces.length}
              </span>
            </div>
            <button
              type="button"
              onClick={refreshHealth}
              className={`inline-flex shrink-0 items-center gap-2 rounded-full border px-3.5 py-1.5 font-medium whitespace-nowrap ${
                backendOnline
                  ? "border-emerald-500/35 bg-emerald-500/15 text-emerald-300"
                  : "border-rose-500/35 bg-rose-500/15 text-rose-300"
              }`}
            >
              <span
                className={`h-2 w-2 rounded-full ${
                  backendOnline ? "bg-emerald-400" : "bg-rose-400"
                }`}
              />
              {backendOnline ? "API :8000 Connected" : "API :8000 Offline"}
            </button>
          </div>
        </div>
      </header>

      <div className="mx-auto grid w-full max-w-[1440px] grid-cols-1 gap-3 px-6 pt-4 md:grid-cols-3">
        {SEED_ORDERS.map((o) => (
          <div
            key={o.order_id}
            className="ops-card flex items-center justify-between gap-3 px-4 py-3 text-xs"
          >
            <div className="min-w-0">
              <div className="flex items-center gap-2">
                <span className="shrink-0 font-mono font-semibold text-white whitespace-nowrap">
                  {o.order_id}
                </span>
                <span className="shrink-0 rounded-md border border-slate-700/70 bg-slate-900 px-2 py-0.5 font-mono text-[10px] text-slate-300 whitespace-nowrap">
                  {o.items[0].sku}
                </span>
              </div>
              <div className="mt-1 text-[11px] text-slate-400">
                ${o.items[0].unit_price} · {o.days_since_delivery}d since delivery
              </div>
            </div>
            <span className="shrink-0 rounded-lg border border-slate-700/80 bg-slate-900/90 px-2.5 py-1 text-[11px] font-medium text-slate-200 whitespace-nowrap">
              {o.note}
            </span>
          </div>
        ))}
      </div>

      <main className="mx-auto grid w-full max-w-[1440px] flex-1 grid-cols-1 gap-4 px-6 py-4 lg:grid-cols-12">
        <div className="flex min-h-[560px] flex-col lg:col-span-7">
          <ChatWidget
            sessionId={sessionId}
            backendOnline={backendOnline}
            onSessionChange={setSessionId}
            onCompletedTurn={handleTurnComplete}
          />
        </div>

        <div className="flex flex-col gap-4 lg:col-span-5">
          <EscalationQueue
            items={escalations}
            loading={loadingEsc}
            error={escError}
            onRefresh={loadEscalations}
            onSelectSession={setSessionId}
          />
          <TraceDrawer
            sessionId={sessionId}
            traces={traces}
            loading={loadingTraces}
            error={traceError}
            onRefresh={() => loadTraces(sessionId)}
          />
        </div>
      </main>
    </div>
  );
}