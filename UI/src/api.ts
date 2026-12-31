import type { ChatResponse, EscalationItem, TraceEvent } from "./types";

const BASE_URL = ((import.meta as ImportMeta & { env?: { VITE_API_BASE_URL?: string } }).env?.VITE_API_BASE_URL || "http://127.0.0.1:8000").replace(/\/$/, "");

export async function checkBackendHealth(): Promise<boolean> {
  try{
    const res = await fetch('${BASE_URL}/health', { signal: AbortSignal.timeout(2500) });
    return res.ok;
  }
  catch{
    return false;
  }
}

export async function sendChatMessage(sessionId: string, message: string): Promise<{
  reply: string;
  escalated: boolean;
  ticketId: string | null;
}> {
  const start = performance.now();
  const res = await fetch(`${BASE_URL}/api/chat`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ session_id: sessionId, message }),
  });

  const latentcyMs = Math.round(performance.now() - start);
  
  if (!res.ok) {
    const text = await res.text();
    throw new Error(`Chat API ${res.status}: ${text || res.statusText}`);
  }

  const data: ChatResponse = await res.json();
  const reply = data.reply ?? data.response ?? data.message ?? JSON.stringify(data);
  const ticketId = data.ticket_id ?? data.escalation_id ?? null;

  return {
    reply,
    escalated: Boolean(data.escalated || ticketId),
    ticketId,
  };
}

export async function fetchEscalations(): Promise<EscalationItem[]> {
  const res = await fetch(`${BASE_URL}/api/escalations`);
  if (!res.ok) {
    throw new Error(`Escalations API ${res.status}`);
  }
  const data = await res.json();
  return Array.isArray(data) ? data : data.escalations ?? [];
}

export async function fetchSessionTraces(sessionId: string): Promise<TraceEvent[]> {
  const res = await fetch(`${BASE_URL}/api/sessions/${encodeURIComponent(sessionId)}/traces`);
  if (!res.ok) {
    throw new Error(`Traces API ${res.status}`);
  }
  const data = await res.json();
  return Array.isArray(data) ? data : data.traces ?? [];
}