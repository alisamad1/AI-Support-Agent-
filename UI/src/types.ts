export interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  escalated?: boolean;
  ticketId?: string | null;
  latencyMs?: number;
  timestamp: string;
}

export interface ChatResponse {
  reply?: string;
  response?: string;
  message?: string;
  escalated?: boolean;
  ticket_id?: string | null;
  escalation_id?: string | null;
}

export interface EscalationItem {
  escalation_id: string;
  session_id: string;
  order_id: string | null;
  reason: string;
  priority: string;
  summary: string;
  status: string;
  created_at: string;
}

export interface TraceEvent {
  id: number;
  session_id: string;
  event_type: string;
  payload: Record<string, unknown>;
  created_at: string;
}

export interface SeedOrderPreview {
  order_id: string;
  status: string;
  days_since_delivery: number;
  items: { sku: string; name: string; unit_price: number}[];
  note: string;
}
