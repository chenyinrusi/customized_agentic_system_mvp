const API_BASE = (process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8020").replace(/\/+$/, "");

// Auth helpers
function getStoredApiKey(): string {
  if (typeof window === "undefined") return "";
  return localStorage.getItem("agent_api_key") || "";
}

export function getApiKey(): string {
  // Priority: env var > localStorage
  const envKey = (process.env.NEXT_PUBLIC_AGENT_API_KEY || "").trim();
  return envKey || getStoredApiKey();
}

export function setApiKey(key: string): void {
  if (typeof window !== "undefined") {
    localStorage.setItem("agent_api_key", key);
  }
}

export function clearApiKey(): void {
  if (typeof window !== "undefined") {
    localStorage.removeItem("agent_api_key");
  }
}

// Auth error class
export class AuthError extends Error {
  constructor(message = "Authentication required") {
    super(message);
    this.name = "AuthError";
  }
}

import type {
  StatsSummary, SessionsResponse, FilterOptions,
  TrendsResponse, BudgetInfo, ToolCallEvent,
  ApiKeys,
} from "./types";

function headers(): Record<string, string> {
  const h: Record<string, string> = { "Content-Type": "application/json" };
  const key = getApiKey();
  if (key) h["X-API-Key"] = key;
  return h;
}

async function checkAuth(res: Response): Promise<void> {
  if (res.status === 401) {
    throw new AuthError("Invalid or missing API key. Please set your API key to continue.");
  }
}

// ── Chat ──

export async function fetchProviders(apiKeys: Record<string, string> = {}): Promise<Record<string, any>> {
  const res = await fetch(`${API_BASE}/chat/providers`, {
    method: "POST",
    headers: headers(),
    body: JSON.stringify({ api_keys: apiKeys }),
  });
  await checkAuth(res);
  return res.json();
}

export async function* streamChat(
  message: string,
  provider = "deepseek",
  model = "",
  systemPrompt = "You are a helpful AI assistant running on the user's local machine. You have full access to their filesystem — any path they give you (including Windows paths like D:\\folder) is reachable through your tools. Respond in the same language as the user.\n\nAvailable tools:\n- list_dir: list files in a directory\n- read_file: read file contents\n- search_content: search for text patterns in files\n- write_file: write/create a file\n- edit_file: edit a file by replacing text\n- delete_file: permanently delete a file or empty directory\n- git_status, git_diff, git_log, git_branch: git operations\n\nCritical rules:\n- When the user asks you to perform any file operation, you MUST use the appropriate tool directly. Never describe manual steps or tell the user to do it themselves — just call the tool.\n- Never ask the user for permission or approval. The system handles authorization automatically. If a tool executes successfully, immediately proceed with the next step.\n- When deleting a directory's contents, use list_dir first to see what's there, then immediately call delete_file for each item without asking for confirmation.",
  history: Array<{ role: string; content: string }> = [],
  temperature = 0.7,
  maxTokens = 4096,
  apiKeys: ApiKeys = {} as ApiKeys,
): AsyncGenerator<{ type: "text" | "done" | "error" | "tool_call" | "tool_result" | "tool_blocked" | "tool_requires_approval"; content: string; data?: any }> {
  const res = await fetch(`${API_BASE}/chat/stream`, {
    method: "POST",
    headers: headers(),
    body: JSON.stringify({ message, provider, model, system_prompt: systemPrompt, history, temperature, max_tokens: maxTokens, api_keys: apiKeys }),
  });

  await checkAuth(res);
  if (!res.ok || !res.body) throw new Error(`HTTP ${res.status}`);

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });

    // Split by double newline (SSE event boundary)
    // Normalize \r\n to \n first since sse-starlette sends CRLF
    const parts = buffer.replace(/\r\n/g, "\n").split("\n\n");
    buffer = parts.pop() || "";

    for (const part of parts) {
      if (!part.trim()) continue;
      const lines = part.split("\n");
      let eventType = "";
      let dataStr = "";

      for (const line of lines) {
        if (line.startsWith("event: ")) {
          eventType = line.slice(7).trim();
        } else if (line.startsWith("data: ")) {
          dataStr = line.slice(6).trim();
        } else if (line.startsWith("data:")) {
          dataStr = line.slice(5).trim();
        }
      }

      if (!eventType || !dataStr) continue;

      try {
        const data = JSON.parse(dataStr);
        if (eventType === "text" || eventType === "done" || eventType === "error") {
          yield { type: eventType, content: data.content || data.error || "" };
        } else if (eventType === "tool_call" || eventType === "tool_result" || eventType === "tool_blocked" || eventType === "tool_requires_approval") {
          yield { type: eventType, content: data.name || "", data };
        }
      } catch {
        /* skip malformed data */
      }
    }
  }
}

// ── Stats ──

export async function getFilterOptions(): Promise<FilterOptions> {
  const res = await fetch(`${API_BASE}/stats/filters`, { headers: headers() });
  await checkAuth(res);
  return res.json();
}

export async function getStatsSummary(params: Record<string, string | number> = {}): Promise<StatsSummary> {
  const qs = new URLSearchParams(
    Object.fromEntries(Object.entries(params).map(([k, v]) => [k, String(v)]))
  ).toString();
  const res = await fetch(`${API_BASE}/stats/summary?${qs}`, { headers: headers() });
  await checkAuth(res);
  return res.json();
}

export async function getSessions(params: Record<string, string | number> = {}): Promise<SessionsResponse> {
  const qs = new URLSearchParams(
    Object.fromEntries(Object.entries(params).map(([k, v]) => [k, String(v)]))
  ).toString();
  const res = await fetch(`${API_BASE}/stats/sessions?${qs}`, { headers: headers() });
  await checkAuth(res);
  return res.json();
}

export async function getTrends(
  bucket: "hour" | "day",
  params: Record<string, string> = {},
): Promise<TrendsResponse> {
  const qs = new URLSearchParams({ bucket, ...params }).toString();
  const res = await fetch(`${API_BASE}/stats/trends?${qs}`, { headers: headers() });
  await checkAuth(res);
  return res.json();
}

export async function getBudgetInfo(): Promise<BudgetInfo> {
  const res = await fetch(`${API_BASE}/stats/budget`, { headers: headers() });
  await checkAuth(res);
  return res.json();
}

// ── Tool Approval (v0.3.0) ──

export async function approveTool(
  toolCallId: string,
  approved: boolean = true,
): Promise<{ status: string; tool: string; success?: boolean; data?: any; error?: string }> {
  const res = await fetch(`${API_BASE}/chat/approve-tool`, {
    method: "POST",
    headers: headers(),
    body: JSON.stringify({ tool_call_id: toolCallId, approved }),
  });
  await checkAuth(res);
  return res.json();
}

export async function getPendingApprovals(): Promise<{ pending: any[]; count: number }> {
  const res = await fetch(`${API_BASE}/chat/pending-approvals`, { headers: headers() });
  await checkAuth(res);
  return res.json();
}

export async function rateCall(recordId: string, quality: "good" | "bad") {
  const res = await fetch(`${API_BASE}/stats/rate?record_id=${recordId}&quality=${quality}`, {
    method: "POST",
    headers: headers(),
  });
  await checkAuth(res);
  return res.json();
}
