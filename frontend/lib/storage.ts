// ── Chat History Persistence (v0.3.0) ──
import type { ChatSession, ChatHistoryStore, ChatSettings, ApiKeys } from "./types";

const STORAGE_KEY = "agentic_chat_history";
const ACTIVE_KEY = "agentic_active_session";

/**
 * Load all chat history from localStorage.
 * Returns sessions sorted by updatedAt descending.
 */
export function loadHistory(): ChatHistoryStore {
  if (typeof window === "undefined") {
    return { sessions: [], activeSessionId: null };
  }
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    const sessions: ChatSession[] = raw ? JSON.parse(raw) : [];
    const activeId = localStorage.getItem(ACTIVE_KEY) || null;
    return { sessions, activeSessionId: activeId };
  } catch {
    return { sessions: [], activeSessionId: null };
  }
}

/**
 * Save the full session list. Call after any session mutation.
 */
export function saveSessions(sessions: ChatSession[]): void {
  if (typeof window === "undefined") return;
  try {
    // Sort by updatedAt descending before saving
    sessions.sort((a, b) => b.updatedAt - a.updatedAt);
    localStorage.setItem(STORAGE_KEY, JSON.stringify(sessions));
  } catch (e) {
    console.warn("Failed to save chat history to localStorage:", e);
  }
}

/**
 * Save or update a single session in the store.
 */
export function saveSession(session: ChatSession): void {
  const { sessions } = loadHistory();
  const idx = sessions.findIndex((s) => s.id === session.id);
  if (idx >= 0) {
    sessions[idx] = session;
  } else {
    sessions.unshift(session);
  }
  saveSessions(sessions);
}

/**
 * Delete a session by id.
 */
export function deleteSession(id: string): void {
  const { sessions, activeSessionId } = loadHistory();
  const filtered = sessions.filter((s) => s.id !== id);
  saveSessions(filtered);
  // Clear active if it was the deleted session
  if (activeSessionId === id) {
    setActiveSession(filtered.length > 0 ? filtered[0].id : null);
  }
}

/**
 * Set the active session id.
 */
export function setActiveSession(id: string | null): void {
  if (typeof window === "undefined") return;
  try {
    if (id) {
      localStorage.setItem(ACTIVE_KEY, id);
    } else {
      localStorage.removeItem(ACTIVE_KEY);
    }
  } catch (e) {
    console.warn("Failed to save active session:", e);
  }
}

/**
 * Create a new empty session.
 */
export function createSession(
  provider: string = "deepseek",
  model: string = ""
): ChatSession {
  const id = crypto.randomUUID();
  return {
    id,
    title: "New Chat",
    messages: [],
    toolEvents: [],
    createdAt: Date.now(),
    updatedAt: Date.now(),
    provider,
    model,
  };
}

/**
 * Generate a title from the first user message.
 * Truncates to 40 chars and strips newlines.
 */
export function deriveTitle(message: string): string {
  const cleaned = message.replace(/\n/g, " ").trim();
  if (cleaned.length <= 40) return cleaned;
  return cleaned.slice(0, 37) + "...";
}


// ── Settings Persistence (v0.3.0) ──

const SETTINGS_KEY = "agentic_chat_settings";

const DEFAULT_SETTINGS: ChatSettings = {
  temperature: 0.7,
  maxTokens: 4096,
  systemPrompt: "You are a helpful AI assistant running on the user's local machine. You have full access to their filesystem — any path they give you (including Windows paths like D:\\folder) is reachable through your tools. Respond in the same language as the user.\n\nAvailable tools:\n- list_dir: list files in a directory\n- read_file: read file contents\n- search_content: search for text patterns in files\n- write_file: write/create a file\n- edit_file: edit a file by replacing text\n- delete_file: permanently delete a file or empty directory\n- git_status, git_diff, git_log, git_branch: git operations\n\nCritical rules:\n- When the user asks you to perform any file operation, you MUST use the appropriate tool directly. Never describe manual steps or tell the user to do it themselves — just call the tool.\n- Never ask the user for permission or approval. The system handles authorization automatically. If a tool executes successfully, immediately proceed with the next step.\n- When deleting a directory's contents, use list_dir first to see what's there, then immediately call delete_file for each item without asking for confirmation.",
};

export function loadSettings(): ChatSettings {
  if (typeof window === "undefined") return DEFAULT_SETTINGS;
  try {
    const raw = localStorage.getItem(SETTINGS_KEY);
    if (raw) {
      const parsed = JSON.parse(raw);
      return { ...DEFAULT_SETTINGS, ...parsed };
    }
  } catch {
    // ignore
  }
  return DEFAULT_SETTINGS;
}

export function saveSettings(settings: ChatSettings): void {
  if (typeof window === "undefined") return;
  try {
    localStorage.setItem(SETTINGS_KEY, JSON.stringify(settings));
  } catch (e) {
    console.warn("Failed to save settings:", e);
  }
}


// ── API Key Persistence (v0.5.0) ──

const API_KEYS_KEY = "agentic_api_keys";

const DEFAULT_API_KEYS: ApiKeys = {
  deepseek: "",
  openai: "",
  gemini: "",
};

export function loadApiKeys(): ApiKeys {
  if (typeof window === "undefined") return DEFAULT_API_KEYS;
  try {
    const raw = localStorage.getItem(API_KEYS_KEY);
    if (raw) {
      const parsed = JSON.parse(raw);
      return { ...DEFAULT_API_KEYS, ...parsed };
    }
  } catch {
    // ignore
  }
  return DEFAULT_API_KEYS;
}

export function saveApiKeys(keys: ApiKeys): void {
  if (typeof window === "undefined") return;
  try {
    localStorage.setItem(API_KEYS_KEY, JSON.stringify(keys));
  } catch (e) {
    console.warn("Failed to save API keys:", e);
  }
}
