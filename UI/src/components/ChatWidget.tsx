import { useEffect, useRef, useState } from "react";
import { sendChatMessage } from "../api";
import type { ChatMessage } from "../types";

interface ChatWidgetProps {
  sessionId: string;
  backendOnline: boolean;
  onSessionChange: (nextId: string) => void;
  onCompletedTurn: () => void;
}

const PRESET_SESSIONS = ["mem-1", "esc-1", "policy-1"];

const SAMPLE_PROMPTS = [
  { label: "Order Status (ORD-1001)", text: "What is the status of order ORD-1001?" },
  { label: "Return Follow-up", text: "Can I return the item from that order because it's too small?" },
  {
    label: "Escalation >$150 (ORD-1002)",
    text: "I want to return COAT-NAV-L from ORD-1002 because it does not fit",
  },
  { label: "Return Policy", text: "What is your return window and refund policy?" },
];

function createMessageId(): string {
  if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
    return crypto.randomUUID();
  }
  return `${Date.now()}-${Math.random().toString(36).slice(2)}`;
}

export function ChatWidget({
  sessionId,
  backendOnline,
  onSessionChange,
  onCompletedTurn,
}: ChatWidgetProps) {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const bottomRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, loading]);

  async function handleSend(textToSend?: string) {
    const trimmed = (textToSend ?? input).trim();
    if (!trimmed || loading) return;

    setError(null);
    const userMsg: ChatMessage = {
      id: createMessageId(),
      role: "user",
      content: trimmed,
      timestamp: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
    };
    setMessages((prev) => [...prev, userMsg]);
    if (!textToSend) setInput("");
    setLoading(true);

    try {
      const result = await sendChatMessage(sessionId, trimmed);
      const botMsg: ChatMessage = {
        id: createMessageId(),
        role: "assistant",
        content: result.reply,
        escalated: result.escalated,
        ticketId: result.ticketId,
        latencyMs:
          "latencyMs" in result && typeof result.latencyMs === "number"
            ? result.latencyMs
            : undefined,
        timestamp: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
      };
      setMessages((prev) => [...prev, botMsg]);
      onCompletedTurn();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to reach /api/chat");
    } finally {
      setLoading(false);
    }
  }

  return (
    <section className="flex h-full flex-col overflow-hidden rounded-2xl border border-slate-800/90 bg-slate-900/80 shadow-xl backdrop-blur">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-800 px-4 py-3">
        <div>
          <h2 className="text-sm font-semibold text-white">Support Agent Conversation</h2>
          <p className="text-xs text-slate-400">
            LangGraph thread memory • 30-day return window • $150 auto-refund cap
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-1.5">
          {PRESET_SESSIONS.map((id) => (
            <button
              key={id}
              type="button"
              onClick={() => onSessionChange(id)}
              className={`rounded-md px-2 py-1 font-mono text-[11px] transition ${
                sessionId === id
                  ? "bg-indigo-600 text-white"
                  : "border border-slate-700 bg-slate-950 text-slate-300 hover:border-slate-500"
              }`}
            >
              {id}
            </button>
          ))}
          <input
            aria-label="Session ID"
            value={sessionId}
            onChange={(e) => onSessionChange(e.target.value)}
            className="w-24 rounded-md border border-slate-700 bg-slate-950 px-2 py-1 font-mono text-xs text-slate-100 focus:border-indigo-500 focus:outline-none"
          />
          <button
            type="button"
            onClick={() => setMessages([])}
            className="rounded-md border border-slate-700 px-2.5 py-1 text-xs text-slate-300 hover:bg-slate-800"
          >
            Clear
          </button>
        </div>
      </div>

      <div className="flex flex-wrap gap-1.5 border-b border-slate-800/70 bg-slate-950/50 px-4 py-2">
        {SAMPLE_PROMPTS.map((p) => (
          <button
            key={p.label}
            type="button"
            onClick={() => handleSend(p.text)}
            disabled={loading}
            className="rounded-full border border-slate-700/80 bg-slate-900 px-3 py-1 text-[11px] font-medium text-slate-300 transition hover:border-indigo-500 hover:text-white disabled:opacity-50"
          >
            {p.label}
          </button>
        ))}
      </div>

      <div className="flex-1 space-y-3.5 overflow-y-auto px-4 py-4">
        {messages.length === 0 && (
          <div className="rounded-xl border border-dashed border-slate-800 bg-slate-950/40 p-6 text-center text-xs text-slate-400">
            Start a test turn using the chips above or type a message. If the backend returns{" "}
            <code className="text-rose-300">401/429</code>, the exact LLM provider error appears inline.
          </div>
        )}

        {messages.map((m) => (
          <div
            key={m.id}
            className={`flex flex-col ${m.role === "user" ? "items-end" : "items-start"}`}
          >
            <div
              className={`max-w-[85%] rounded-2xl px-4 py-2.5 text-sm leading-relaxed ${
                m.role === "user"
                  ? "bg-indigo-600 text-white shadow-sm"
                  : "border border-slate-800 bg-slate-950 text-slate-100"
              }`}
            >
              <div className="whitespace-pre-wrap">{m.content}</div>
              {m.escalated && (
                <div className="mt-2 inline-flex items-center gap-1.5 rounded-md border border-amber-500/30 bg-amber-500/15 px-2 py-0.5 text-[11px] font-medium text-amber-300">
                  Escalated {m.ticketId ? `• ${m.ticketId}` : ""} </div> )} </div> <span className="mt-1 text-[10px] text-slate-500"> {m.timestamp} {m.latencyMs !== undefined ? ` • ${m.latencyMs}ms` : ""}
            </span>
          </div>
        ))}

        {loading && (
          <div className="inline-flex items-center gap-2 rounded-xl border border-slate-800 bg-slate-950 px-3.5 py-2 text-xs text-slate-300">
            <span className="h-2 w-2 animate-ping rounded-full bg-indigo-400" />
            Running LangGraph nodes...
          </div>
        )}

        {error && (
          <div className="rounded-xl border border-rose-500/40 bg-rose-950/50 px-3.5 py-2.5 text-xs text-rose-200">
            <div className="font-semibold">Backend Error</div>
            <div className="mt-0.5 break-words font-mono">{error}</div>
          </div>
        )}
        <div ref={bottomRef} />
      </div>

      <form
        onSubmit={(e) => {
          e.preventDefault();
          handleSend();
        }}
        className="flex gap-2 border-t border-slate-800 bg-slate-950/60 p-3"
      >
        <input
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder={
            backendOnline
              ? "Ask about ORD-1001, ORD-1002, returns, or policy..."
              : "Backend offline — start uvicorn on :8000 first..."
          }
          disabled={loading}
          className="flex-1 rounded-xl border border-slate-700 bg-slate-950 px-3.5 py-2 text-sm text-slate-100 placeholder:text-slate-500 focus:border-indigo-500 focus:outline-none"
        />
        <button
          type="submit"
          disabled={loading || !input.trim()}
          className="rounded-xl bg-indigo-600 px-5 py-2 text-sm font-medium text-white transition hover:bg-indigo-500 disabled:opacity-50"
        >
          Send
        </button>
      </form>
    </section>
  );
}