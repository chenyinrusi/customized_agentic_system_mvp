// ── Types ──

export interface ChatMessage {
  role: "user" | "assistant" | "system";
  content: string;
}

// ── Tool Call Events (MVP Phase 2) ──

export type ToolEventType = "tool_call" | "tool_result" | "tool_blocked" | "tool_requires_approval";

export interface ToolCallEvent {
  type: ToolEventType;
  name: string;
  params?: Record<string, any>;
  data?: any;
  error?: string;
  reason?: string;
  success?: boolean;
  id?: string;
  risk_level?: string;
  policy?: string;
  path_traversal?: boolean;
}

// ── Chat Settings (v0.3.0) ──

export interface ChatSettings {
  temperature: number;
  maxTokens: number;
  systemPrompt: string;
}

export interface ApiKeys {
  deepseek: string;
  openai: string;
  gemini: string;
}

// ── Chat History Persistence (v0.3.0) ──

export interface ChatSession {
  id: string;
  title: string;
  messages: ChatMessage[];
  toolEvents: ToolCallEvent[];
  createdAt: number;
  updatedAt: number;
  provider: string;
  model: string;
}

export interface ChatHistoryStore {
  sessions: ChatSession[];
  activeSessionId: string | null;
}

export interface FilterOptions {
  agents: string[];
  models: string[];
  sessions: string[];
}

export interface AgentStatsItem {
  agent_name: string;
  calls: number;
  tokens_in: number;
  tokens_out: number;
  cost: number;
  duration_ms: number;
  models: Record<string, number>;
}

export interface ModelStatsItem {
  model: string;
  calls: number;
  tokens_in: number;
  tokens_out: number;
  cost: number;
  duration_ms: number;
}

export interface LLMCallRecord {
  record_id: string;
  session_id: string;
  agent_name: string;
  model: string;
  tokens_in: number;
  tokens_out: number;
  cost_usd: number;
  duration_ms: number;
  timestamp: string;
  provider: string;
  quality: string;
}

export interface StatsSummary {
  total_calls: number;
  tokens_in: number;
  tokens_out: number;
  total_tokens: number;
  cost_usd: number;
  duration_ms: number;
  by_agent: AgentStatsItem[];
  by_model: ModelStatsItem[];
  recent: LLMCallRecord[];
  total: number;
}

export interface SessionReport {
  session_id: string;
  calls: number;
  tokens_in: number;
  tokens_out: number;
  cost: number;
  duration_ms: number;
  first_call: string;
  last_call: string;
  models: string[];
}

export interface SessionsResponse {
  sessions: SessionReport[];
  total: number;
}

export interface TrendPoint {
  time: string;
  calls: number;
  tokens_in: number;
  tokens_out: number;
  cost: number;
}

export interface TrendsResponse {
  bucket: string;
  points: TrendPoint[];
}

export interface BudgetInfo {
  date: string;
  total_calls: number;
  total_cost: number;
  budget_limit: number;
  budget_remaining: number;
}