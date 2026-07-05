"use client";
import { useState, useRef, useEffect, useCallback } from "react";
import { Send, Bot, User, FileText, FolderOpen, Search, GitBranch, AlertTriangle, CheckCircle, XCircle, Settings, PenLine, X } from "lucide-react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { streamChat, fetchProviders, AuthError, setApiKey, getApiKey, approveTool } from "@/lib/api";
import {
  loadHistory, saveSessions, saveSession, setActiveSession as persistActiveSession,
  createSession, deriveTitle, loadSettings, saveSettings,
  loadApiKeys, saveApiKeys,
} from "@/lib/storage";
import type { ChatMessage, ToolCallEvent, ChatSession, ChatSettings, ApiKeys } from "@/lib/types";
import Sidebar from "@/components/Sidebar";

const TOOL_ICONS: Record<string, any> = {
  read_file: FileText,
  list_dir: FolderOpen,
  search_content: Search,
  git_status: GitBranch,
  git_log: GitBranch,
  git_diff: GitBranch,
  git_branch: GitBranch,
};

export default function ChatPage() {
  // ── Persistent session state ──
  const [sessions, setSessions] = useState<ChatSession[]>([]);
  const [activeSessionId, setActiveSessionId] = useState<string | null>(null);

  // ── Live chat state ──
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [toolEvents, setToolEvents] = useState<ToolCallEvent[]>([]);
  const [provider, setProvider] = useState("deepseek");
  const [model, setModel] = useState("");
  const [providers, setProviders] = useState<Record<string, any>>({});

  // ── UI state ──
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [authKey, setAuthKeyInput] = useState(getApiKey());
  const [showAuth, setShowAuth] = useState(false);
  const [authError, setAuthError] = useState("");

  // ── Settings state ──
  const [settings, setSettings] = useState<ChatSettings>(loadSettings());
  const [showSettings, setShowSettings] = useState(false);

  // ── API keys state ──
  const [apiKeys, setApiKeysState] = useState<ApiKeys>(loadApiKeys());

  // ── Approval state ──
  const [pendingApprovals, setPendingApprovals] = useState<ToolCallEvent[]>([]);

  const chatEndRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);

  // ── Refs for callbacks (avoid stale closures) ──
  const messagesRef = useRef(messages);
  messagesRef.current = messages;
  const toolEventsRef = useRef(toolEvents);
  toolEventsRef.current = toolEvents;
  const providerRef = useRef(provider);
  providerRef.current = provider;
  const modelRef = useRef(model);
  modelRef.current = model;
  const sessionsRef = useRef(sessions);
  sessionsRef.current = sessions;
  const activeSessionIdRef = useRef(activeSessionId);
  activeSessionIdRef.current = activeSessionId;
  const settingsRef = useRef(settings);
  settingsRef.current = settings;
  const pendingApprovalsRef = useRef(pendingApprovals);
  pendingApprovalsRef.current = pendingApprovals;
  const processingIdsRef = useRef<Set<string>>(new Set());

  // ── Fetch providers: pass stored apiKeys for dynamic detection ──
  const tryFetchProviders = () => {
    const keys = loadApiKeys();
    fetchProviders(keys as unknown as Record<string, string>)
      .then(setProviders)
      .catch((e) => {
        if (e instanceof AuthError) setShowAuth(true);
      });
  };

  // ── Initialize: load history → restore or create session ──
  useEffect(() => {
    const { sessions: loaded, activeSessionId: storedActiveId } = loadHistory();

    let active: ChatSession | undefined;
    if (storedActiveId) {
      active = loaded.find((s) => s.id === storedActiveId);
    }
    if (!active && loaded.length > 0) {
      active = loaded[0];
    }
    if (!active) {
      active = createSession();
      loaded.unshift(active);
      saveSessions(loaded);
      persistActiveSession(active.id);
    }

    setSessions(loaded);
    setActiveSessionId(active.id);
    setMessages(active.messages);
    setToolEvents(active.toolEvents);
    setProvider(active.provider);
    setModel(active.model);

    tryFetchProviders();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // ── Auto-scroll ──
  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  // ── Helper: persist current live state into the active session ──
  const persistCurrentSession = useCallback(() => {
    const sid = activeSessionIdRef.current;
    if (!sid) return;

    const msgs = messagesRef.current;
    const events = toolEventsRef.current;
    const prov = providerRef.current;
    const mod = modelRef.current;
    const all = sessionsRef.current;

    const idx = all.findIndex((s) => s.id === sid);
    if (idx < 0) return;

    const session = all[idx];
    const updated: ChatSession = {
      ...session,
      messages: msgs,
      toolEvents: events,
      provider: prov,
      model: mod,
      updatedAt: Date.now(),
      title: session.title === "New Chat" && msgs.length > 0
        ? deriveTitle(msgs.find((m) => m.role === "user")?.content || "New Chat")
        : session.title,
    };

    all[idx] = updated;
    sessionsRef.current = all;
    setSessions([...all]);
    saveSessions(all);
  }, []);

  // ── Switch session ──
  const handleSwitchSession = useCallback((session: ChatSession) => {
    persistCurrentSession();
    setActiveSessionId(session.id);
    setMessages(session.messages);
    setToolEvents(session.toolEvents);
    setProvider(session.provider);
    setModel(session.model);
  }, [persistCurrentSession]);

  // ── New chat ──
  const handleNewChat = useCallback(() => {
    persistCurrentSession();

    const prov = providerRef.current;
    const mod = modelRef.current;
    const session = createSession(prov, mod);
    saveSession(session);

    const all = sessionsRef.current;
    const updated = [session, ...all];
    sessionsRef.current = updated;
    setSessions(updated);
    setActiveSessionId(session.id);
    setMessages([]);
    setToolEvents([]);
  }, [persistCurrentSession]);

  // ── Delete session ──
  const handleDeleteSession = useCallback((id: string) => {
    const all = sessionsRef.current;
    const remaining = all.filter((s) => s.id !== id);
    sessionsRef.current = remaining;
    setSessions(remaining);
    saveSessions(remaining);

    // If deleting active, switch to the next available
    if (id === activeSessionIdRef.current) {
      if (remaining.length > 0) {
        const next = remaining[0];
        setActiveSessionId(next.id);
        persistActiveSession(next.id);
        setMessages(next.messages);
        setToolEvents(next.toolEvents);
        setProvider(next.provider);
        setModel(next.model);
      } else {
        // No sessions left — create a fresh one
        const fresh = createSession();
        saveSession(fresh);
        const withFresh = [fresh];
        sessionsRef.current = withFresh;
        setSessions(withFresh);
        setActiveSessionId(fresh.id);
        persistActiveSession(fresh.id);
        setMessages([]);
        setToolEvents([]);
        setProvider("deepseek");
        setModel("");
      }
    }
  }, []);

  // ── Send message ──
  const handleSend = async () => {
    const text = input.trim();
    if (!text || loading) return;

    const userMsg: ChatMessage = { role: "user", content: text };
    setMessages((prev) => [...prev, userMsg]);
    setInput("");
    setLoading(true);
    setToolEvents([]);

    const assistantMsg: ChatMessage = { role: "assistant", content: "" };
    setMessages((prev) => [...prev, assistantMsg]);

    try {
      const history: Array<{ role: string; content: string }> = [];
      for (let i = 0; i < messages.length; i++) {
        history.push({ role: messages[i].role, content: messages[i].content });
      }

      const gen = streamChat(text, provider, model, settings.systemPrompt, history, settings.temperature, settings.maxTokens, apiKeys);
      for await (const chunk of gen) {
        if (chunk.type === "text") {
          setMessages((prev) => {
            const updated = [...prev];
            updated[updated.length - 1] = {
              ...updated[updated.length - 1],
              content: updated[updated.length - 1].content + chunk.content,
            };
            return updated;
          });
        } else if (chunk.type === "error") {
          setMessages((prev) => {
            const updated = [...prev];
            updated[updated.length - 1] = {
              ...updated[updated.length - 1],
              content: `Error: ${chunk.content}`,
            };
            return updated;
          });
        } else if (chunk.type === "tool_call" || chunk.type === "tool_result" || chunk.type === "tool_blocked" || chunk.type === "tool_requires_approval") {
          const evt: ToolCallEvent = { type: chunk.type as any, name: chunk.content, ...(chunk.data || {}) };
          setToolEvents((prev) => [...prev, evt]);
          if (chunk.type === "tool_requires_approval") {
            setPendingApprovals((prev) => [...prev, evt]);
          }
        }
      }
    } catch (e: any) {
      if (e instanceof AuthError) {
        setShowAuth(true);
        setMessages((prev) => prev.slice(0, -1));
      } else {
        setMessages((prev) => {
          const updated = [...prev];
          updated[updated.length - 1] = {
            ...updated[updated.length - 1],
            content: `Error: ${e.message || "Connection failed"}`,
          };
          return updated;
        });
      }
    }
    setLoading(false);
    inputRef.current?.focus();

    // Persist after streaming completes
    setTimeout(() => persistCurrentSession(), 0);
  };

  // ── Approve a pending tool ──
  const handleApproveTool = async (toolCallId: string) => {
    // Guard: skip if already processing or not in pending list
    if (processingIdsRef.current.has(toolCallId)) return;
    const found = pendingApprovalsRef.current.find((p) => p.id === toolCallId);
    if (!found) return;

    processingIdsRef.current.add(toolCallId);
    setPendingApprovals((prev) => prev.filter((p) => p.id !== toolCallId));

    try {
      const result = await approveTool(toolCallId, true);

      setToolEvents((prev) => [
        ...prev,
        {
          type: "tool_result",
          name: result.tool || found.name || "",
          success: result.success,
          data: result.data,
          error: result.error,
          id: toolCallId,
        },
      ]);

      if (result?.success) {
        await continueAfterApproval(found, result);
      }
    } catch (e: any) {
      console.error("Approval failed:", e);
    } finally {
      processingIdsRef.current.delete(toolCallId);
    }
  };

  // ── Continue conversation after tool approval ──
  const continueAfterApproval = async (pending: ToolCallEvent, result: any) => {
    if (loading) return;
    setLoading(true);

    // Build clean history from ground truth — ChatMessage has no "tool" role,
    // so the placeholder messages from the backend are not in the frontend.
    // We reconstruct the user → assistant(tool_call) → tool(result) chain.
    const currentMsgs = messagesRef.current;
    const lastUserMsg = [...currentMsgs].reverse().find((m) => m.role === "user");
    const toolCallId = pending.id || `cont_${Date.now()}`;

    const history: any[] = [];
    if (lastUserMsg) {
      history.push({ role: "user", content: lastUserMsg.content });
    }
    history.push({
      role: "assistant",
      content: "",
      tool_calls: [{
        id: toolCallId,
        type: "function",
        function: { name: pending.name || "", arguments: JSON.stringify(pending.params || {}) },
      }],
    });
    const realContent = result.data
      ? (typeof result.data === "string" ? result.data : JSON.stringify(result.data))
      : (result.success ? "executed successfully" : `error: ${result.error || "unknown"}`);
    history.push({ role: "tool", content: realContent, tool_call_id: toolCallId });

    // Start a new SSE stream so the LLM sees the real tool result and continues
    const asstMsg: ChatMessage = { role: "assistant", content: "" };
    setMessages((prev) => [...prev, asstMsg]);

    try {
      const gen = streamChat(
        "The tool has been approved and executed. Continue with the original request based on the result above.",
        providerRef.current,
        modelRef.current,
        settingsRef.current.systemPrompt,
        history,
        settingsRef.current.temperature,
        settingsRef.current.maxTokens,
        apiKeys,
      );

      for await (const chunk of gen) {
        if (chunk.type === "text") {
          setMessages((prev) => {
            const updated = [...prev];
            updated[updated.length - 1] = {
              ...updated[updated.length - 1],
              content: updated[updated.length - 1].content + chunk.content,
            };
            return updated;
          });
        } else if (chunk.type === "error") {
          setMessages((prev) => {
            const updated = [...prev];
            updated[updated.length - 1] = {
              ...updated[updated.length - 1],
              content: `Error: ${chunk.content}`,
            };
            return updated;
          });
        } else if (chunk.type === "tool_call" || chunk.type === "tool_result" || chunk.type === "tool_blocked" || chunk.type === "tool_requires_approval") {
          const evt: ToolCallEvent = { type: chunk.type as any, name: chunk.content, ...(chunk.data || {}) };
          setToolEvents((prev) => [...prev, evt]);
          if (chunk.type === "tool_requires_approval") {
            setPendingApprovals((prev) => [...prev, evt]);
          }
        }
      }
    } catch (e: any) {
      console.error("Continuation failed:", e);
      setMessages((prev) => {
        const updated = [...prev];
        updated[updated.length - 1] = {
          ...updated[updated.length - 1],
          content: `Continuation error: ${e.message || "Connection failed"}`,
        };
        return updated;
      });
    }

    setLoading(false);
    setTimeout(() => persistCurrentSession(), 0);
  };

  // ── Reject a pending tool ──
  const handleRejectTool = async (toolCallId: string) => {
    // Guard: skip if already processing or not in pending list
    if (processingIdsRef.current.has(toolCallId)) return;
    const found = pendingApprovalsRef.current.find((p) => p.id === toolCallId);
    if (!found) return;

    processingIdsRef.current.add(toolCallId);
    setPendingApprovals((prev) => prev.filter((p) => p.id !== toolCallId));

    try {
      await approveTool(toolCallId, false);
      setToolEvents((prev) => [
        ...prev,
        {
          type: "tool_blocked",
          name: found.name || "",
          reason: "User rejected the tool call",
          id: toolCallId,
        },
      ]);
    } catch (e: any) {
      console.error("Rejection failed:", e);
    } finally {
      processingIdsRef.current.delete(toolCallId);
    }
  };

  const handleAuthSubmit = async () => {
    if (!authKey.trim()) return;
    setApiKey(authKey.trim());
    setAuthError("");
    try {
      await fetchProviders().then(setProviders);
      setShowAuth(false);
    } catch (e: any) {
      setAuthError(e instanceof AuthError ? e.message : "Connection failed. Check your API key.");
    }
  };

  const modelsForProvider = providers[provider]?.models || [];
  const selectedModel = model || (modelsForProvider[0]?.[0] || "");

  return (
    <div style={{ display: "flex", height: "calc(100vh - 49px)" }}>
      {/* ── Sidebar ── */}
      <Sidebar
        sessions={sessions}
        activeId={activeSessionId}
        onSwitch={handleSwitchSession}
        onNew={handleNewChat}
        onDelete={handleDeleteSession}
      />

      {/* ── Main chat area ── */}
      <div style={{
        flex: 1,
        maxWidth: 800,
        margin: "0 auto",
        padding: "20px 20px 20px 60px",
        display: "flex",
        flexDirection: "column",
        height: "100%",
      }}>
        {/* Model selector */}
        <div style={{ display: "flex", gap: 12, marginBottom: 16, alignItems: "center" }}>
          <select
            value={provider}
            onChange={(e) => { setProvider(e.target.value); setModel(""); }}
            style={{
              background: "var(--surface)", color: "var(--text)", border: "1px solid #444",
              borderRadius: 6, padding: "6px 10px", fontSize: 14,
            }}
          >
            {Object.keys(providers).length === 0 ? (
              <option value="">No providers — set API key</option>
            ) : (
              Object.entries(providers)
                .filter(([k]) => k !== "_no_valid_key")
                .map(([k, v]) => (
                  <option key={k} value={k}>{v.label}</option>
                ))
            )}
          </select>
          <select
            value={selectedModel}
            onChange={(e) => setModel(e.target.value)}
            style={{
              background: "var(--surface)", color: "var(--text)", border: "1px solid #444",
              borderRadius: 6, padding: "6px 10px", fontSize: 14, flex: 1, maxWidth: 300,
            }}
          >
            {modelsForProvider.map(([id, label]: [string, string]) => (
              <option key={id} value={id}>{label}</option>
            ))}
          </select>
          {/* Settings button */}
          <button
            onClick={() => setShowSettings(true)}
            title="Chat settings"
            style={{
              background: "none",
              border: "1px solid #444",
              borderRadius: 6,
              color: "var(--muted)",
              cursor: "pointer",
              padding: "6px 8px",
              display: "flex",
              alignItems: "center",
            }}
          >
            <Settings size={16} />
          </button>
        </div>

        {/* API Key prompt */}
        {showAuth && (
          <div style={{
            marginBottom: 16, padding: 12, borderRadius: 8,
            background: "rgba(255,165,0,0.08)", border: "1px solid rgba(255,165,0,0.2)",
          }}>
            <div style={{ fontSize: 14, fontWeight: 600, color: "#ffa500", marginBottom: 8 }}>
              API Key Required
            </div>
            <div style={{ fontSize: 13, color: "var(--muted)", marginBottom: 8 }}>
              The backend requires authentication. Enter your API key to continue.
            </div>
            <div style={{ display: "flex", gap: 8 }}>
              <input
                type="password"
                value={authKey}
                onChange={(e) => setAuthKeyInput(e.target.value)}
                placeholder="Enter API key..."
                style={{
                  flex: 1, background: "var(--surface)", color: "var(--text)",
                  border: "1px solid #444", borderRadius: 6, padding: "8px 12px", fontSize: 14,
                }}
                onKeyDown={(e) => { if (e.key === "Enter") handleAuthSubmit(); }}
              />
              <button
                onClick={handleAuthSubmit}
                style={{
                  background: "var(--accent)", color: "#000", border: "none",
                  borderRadius: 6, padding: "8px 16px", fontWeight: 600, cursor: "pointer",
                }}
              >
                Connect
              </button>
            </div>
            {authError && (
              <div style={{ fontSize: 12, color: "#ff5050", marginTop: 8 }}>{authError}</div>
            )}
          </div>
        )}

        {/* Messages */}
        <div style={{ flex: 1, overflow: "auto", marginBottom: 16 }}>
          {messages.length === 0 && !showAuth && (
            <div style={{ textAlign: "center", color: "var(--muted)", marginTop: 100 }}>
              <Bot size={48} style={{ margin: "0 auto 16px", opacity: 0.3 }} />
              <p>Start a conversation — messages are streamed in real-time.</p>
            </div>
          )}
          {messages.map((msg, i) => (
            <div key={i}>
              {/* ── Tool call cards (above messages) ── */}
              {msg.role === "assistant" && toolEvents.length > 0 && i === messages.length - 1 && (
                <div style={{ marginBottom: 8, display: "flex", flexDirection: "column", gap: 4 }}>
                  {toolEvents.map((evt, j) => {
                    // Hide resolved approval cards (matching tool_result or tool_blocked exists)
                    if (evt.type === "tool_requires_approval" && evt.id) {
                      const resolved = toolEvents.some(
                        (e) => (e.type === "tool_result" || e.type === "tool_blocked") && e.id === evt.id
                      );
                      if (resolved) return null;
                    }
                    if (evt.type === "tool_call") {
                      const Icon = TOOL_ICONS[evt.name] || Bot;
                      return (
                        <div key={j} style={{
                          display: "flex", alignItems: "center", gap: 8,
                          padding: "6px 12px", borderRadius: 6,
                          background: "rgba(0,200,150,0.08)", border: "1px solid rgba(0,200,150,0.2)",
                          fontSize: 13, color: "var(--green)",
                        }}>
                          <Icon size={14} />
                          <span style={{ fontWeight: 500 }}>{evt.name}</span>
                          <span style={{ color: "var(--muted)", fontSize: 12 }}>
                            {JSON.stringify(evt.params || {})}
                          </span>
                        </div>
                      );
                    }
                    if (evt.type === "tool_result") {
                      return (
                        <div key={j} style={{
                          display: "flex", alignItems: "center", gap: 8,
                          padding: "6px 12px", borderRadius: 6,
                          background: evt.success ? "rgba(0,200,150,0.05)" : "rgba(255,80,80,0.08)",
                          border: `1px solid ${evt.success ? "rgba(0,200,150,0.15)" : "rgba(255,80,80,0.2)"}`,
                          fontSize: 13, color: evt.success ? "var(--green)" : "#ff5050",
                        }}>
                          {evt.success ? <CheckCircle size={14} /> : <XCircle size={14} />}
                          <span>{evt.success ? "Execution complete" : `Error: ${evt.error || "unknown"}`}</span>
                          <span style={{ color: "var(--muted)", fontSize: 12, marginLeft: "auto" }}>
                            {evt.data?.lines ? `${evt.data.lines} lines` : evt.data?.count ? `${evt.data.count} results` : ""}
                          </span>
                        </div>
                      );
                    }
                    if (evt.type === "tool_blocked") {
                      return (
                        <div key={j} style={{
                          display: "flex", alignItems: "center", gap: 8,
                          padding: "6px 12px", borderRadius: 6,
                          background: "rgba(255,165,0,0.08)", border: "1px solid rgba(255,165,0,0.2)",
                          fontSize: 13, color: "#ffa500",
                        }}>
                          <AlertTriangle size={14} />
                          <span style={{ fontWeight: 500 }}>{evt.name}</span>
                          <span style={{ fontSize: 12 }}>Blocked: {evt.reason || "governance policy"}</span>
                        </div>
                      );
                    }
                    if (evt.type === "tool_requires_approval") {
                      return (
                        <div key={j} style={
                          evt.path_traversal
                            ? { padding: "10px 14px", borderRadius: 6, marginBottom: 4,
                                background: "rgba(255,165,0,0.08)", border: "1px solid rgba(255,165,0,0.3)",
                                fontSize: 13 }
                            : { padding: "10px 14px", borderRadius: 6, marginBottom: 4,
                                background: "rgba(79,195,247,0.06)", border: "1px solid rgba(79,195,247,0.2)",
                                fontSize: 13 }
                        }>
                          <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 6 }}>
                            {evt.path_traversal
                              ? <AlertTriangle size={14} color="#ffa500" />
                              : <PenLine size={14} color="var(--accent)" />
                            }
                            <span style={{ fontWeight: 600, color: "var(--accent)" }}>{evt.name}</span>
                            <span style={{ color: "var(--muted)", fontSize: 12 }}>
                              {JSON.stringify(evt.params || {})}
                            </span>
                          </div>
                          <div style={{ color: "var(--muted)", fontSize: 12, marginBottom: 8 }}>
                            {evt.path_traversal
                              ? `🚧 Path outside workspace — requires approval to access (see details below)`
                              : `This tool requires approval — ${evt.risk_level} risk level.`
                            }
                          </div>
                          <div style={{ color: "#ffa500", fontSize: 12, marginBottom: 8 }}>
                            {evt.path_traversal ? evt.reason || "" : ""}
                          </div>
                          <div style={{ display: "flex", gap: 8 }}>
                            <button
                              onClick={() => handleApproveTool(evt.id!)}
                              style={{
                                padding: "4px 14px", borderRadius: 4, border: "none",
                                background: "var(--accent)", color: "#000", fontWeight: 600,
                                fontSize: 12, cursor: "pointer",
                              }}
                            >
                              Approve
                            </button>
                            <button
                              onClick={() => handleRejectTool(evt.id!)}
                              style={{
                                padding: "4px 14px", borderRadius: 4, border: "1px solid #555",
                                background: "transparent", color: "var(--muted)", fontWeight: 500,
                                fontSize: 12, cursor: "pointer",
                              }}
                            >
                              Reject
                            </button>
                          </div>
                        </div>
                      );
                    }
                    return null;
                  })}
                </div>
              )}
              <div style={{
                padding: "12px 16px",
                marginBottom: 8,
                borderRadius: 8,
                background: msg.role === "assistant" ? "var(--surface)" : "transparent",
                border: msg.role === "assistant" ? "1px solid #333" : "none",
              }}>
                <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 6 }}>
                  {msg.role === "user" ? (
                    <User size={16} color="var(--accent)" />
                  ) : (
                    <Bot size={16} color="var(--green)" />
                  )}
                  <span style={{ fontWeight: 600, fontSize: 13, color: "var(--muted)" }}>
                    {msg.role === "user" ? "You" : "Assistant"}
                  </span>
                  {msg.role === "assistant" && selectedModel && (
                    <span style={{ fontSize: 11, color: "var(--accent)", opacity: 0.7 }}>
                      ({selectedModel})
                    </span>
                  )}
                </div>
                <div style={{ fontSize: 14, lineHeight: 1.6, wordBreak: "break-word" }}>
                  {msg.role === "assistant" ? (
                    <ReactMarkdown remarkPlugins={[remarkGfm]}>
                      {msg.content || (loading && i === messages.length - 1 ? "▊" : "")}
                    </ReactMarkdown>
                  ) : (
                    msg.content
                  )}
                </div>
                {loading && i === messages.length - 1 && msg.role === "assistant" && msg.content && (
                  <span style={{ color: "var(--accent)", fontSize: 12 }}>typing...</span>
                )}
              </div>
            </div>
          ))}
          <div ref={chatEndRef} />
        </div>

        {/* Input */}
        <div style={{ display: "flex", gap: 10 }}>
          <textarea
            ref={inputRef}
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault();
                handleSend();
              }
            }}
            placeholder="Type a message... (Enter to send, Shift+Enter for new line)"
            disabled={loading}
            rows={2}
            style={{
              flex: 1,
              background: "var(--surface)",
              color: "var(--text)",
              border: "1px solid #444",
              borderRadius: 8,
              padding: "10px 14px",
              fontSize: 14,
              resize: "none",
              outline: "none",
            }}
          />
          <button
            onClick={handleSend}
            disabled={loading || !input.trim()}
            style={{
              background: loading ? "#333" : "var(--accent)",
              color: loading ? "var(--muted)" : "#000",
              border: "none",
              borderRadius: 8,
              padding: "10px 16px",
              cursor: loading ? "not-allowed" : "pointer",
              display: "flex",
              alignItems: "center",
              gap: 6,
              fontWeight: 600,
              fontSize: 14,
            }}
          >
            <Send size={16} />
            Send
          </button>
        </div>
      </div>

      {/* ── Settings Modal ── */}
      {showSettings && (
        <div
          style={{
            position: "fixed", inset: 0, zIndex: 100,
            background: "rgba(0,0,0,0.6)",
            display: "flex", alignItems: "center", justifyContent: "center",
          }}
          onClick={() => setShowSettings(false)}
        >
          <div
            onClick={(e) => e.stopPropagation()}
            style={{
              background: "var(--surface)",
              border: "1px solid #444",
              borderRadius: 12,
              padding: 24,
              width: 400,
              maxWidth: "90vw",
              maxHeight: "80vh",
              overflow: "auto",
            }}
          >
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 20 }}>
              <h2 style={{ margin: 0, fontSize: 18, fontWeight: 600 }}>Chat Settings</h2>
              <button
                onClick={() => setShowSettings(false)}
                style={{ background: "none", border: "none", color: "var(--muted)", cursor: "pointer" }}
              >
                <X size={20} />
              </button>
            </div>

            {/* API Keys */}
            <div style={{ marginBottom: 24, paddingBottom: 20, borderBottom: "1px solid #333" }}>
              <label style={{ fontSize: 13, fontWeight: 600, color: "var(--text)", display: "block", marginBottom: 12 }}>
                API Keys (留空则使用后端 .env 配置)
              </label>
              {(["deepseek", "openai", "gemini"] as const).map((p) => (
                <div key={p} style={{ marginBottom: 10 }}>
                  <label style={{ fontSize: 12, fontWeight: 500, color: "var(--muted)", display: "block", marginBottom: 4, textTransform: "capitalize" }}>
                    {p === "deepseek" ? "DeepSeek" : p === "openai" ? "OpenAI" : "Gemini"}
                  </label>
                  <input
                    type="password"
                    value={apiKeys[p]}
                    onChange={(e) => {
                      const updated = { ...apiKeys, [p]: e.target.value };
                      setApiKeysState(updated);
                      saveApiKeys(updated);
                      // Re-fetch providers to reflect key changes
                      tryFetchProviders();
                    }}
                    placeholder={p === "deepseek" ? "sk-..." : p === "openai" ? "sk-..." : "Enter Gemini key"}
                    style={{
                      width: "100%",
                      background: "var(--bg)",
                      color: "var(--text)",
                      border: "1px solid #444",
                      borderRadius: 6,
                      padding: "8px 10px",
                      fontSize: 13,
                      outline: "none",
                      fontFamily: "monospace",
                    }}
                  />
                </div>
              ))}
            </div>

            {/* Temperature */}
            <div style={{ marginBottom: 20 }}>
              <label style={{ fontSize: 13, fontWeight: 600, color: "var(--text)", display: "block", marginBottom: 6 }}>
                Temperature: {settings.temperature.toFixed(1)}
              </label>
              <input
                type="range"
                min="0"
                max="2"
                step="0.1"
                value={settings.temperature}
                onChange={(e) => {
                  const v = parseFloat(e.target.value);
                  const updated = { ...settings, temperature: v };
                  setSettings(updated);
                  saveSettings(updated);
                }}
                style={{ width: "100%", cursor: "pointer" }}
              />
              <div style={{ display: "flex", justifyContent: "space-between", fontSize: 11, color: "var(--muted)" }}>
                <span>0 (precise)</span>
                <span>2 (creative)</span>
              </div>
            </div>

            {/* Max Tokens */}
            <div style={{ marginBottom: 20 }}>
              <label style={{ fontSize: 13, fontWeight: 600, color: "var(--text)", display: "block", marginBottom: 6 }}>
                Max Tokens: {settings.maxTokens}
              </label>
              <input
                type="range"
                min="512"
                max="16384"
                step="512"
                value={settings.maxTokens}
                onChange={(e) => {
                  const v = parseInt(e.target.value);
                  const updated = { ...settings, maxTokens: v };
                  setSettings(updated);
                  saveSettings(updated);
                }}
                style={{ width: "100%", cursor: "pointer" }}
              />
              <div style={{ display: "flex", justifyContent: "space-between", fontSize: 11, color: "var(--muted)" }}>
                <span>512</span>
                <span>16384</span>
              </div>
            </div>

            {/* System Prompt */}
            <div style={{ marginBottom: 20 }}>
              <label style={{ fontSize: 13, fontWeight: 600, color: "var(--text)", display: "block", marginBottom: 6 }}>
                System Prompt
              </label>
              <textarea
                value={settings.systemPrompt}
                onChange={(e) => {
                  const updated = { ...settings, systemPrompt: e.target.value };
                  setSettings(updated);
                  saveSettings(updated);
                }}
                rows={4}
                style={{
                  width: "100%",
                  background: "var(--bg)",
                  color: "var(--text)",
                  border: "1px solid #444",
                  borderRadius: 6,
                  padding: "8px 10px",
                  fontSize: 13,
                  resize: "vertical",
                  outline: "none",
                }}
              />
            </div>

            <div style={{ fontSize: 12, color: "var(--muted)" }}>
              Settings are saved automatically to localStorage.
            </div>
          </div>
        </div>
      )}
    </div>
  );
}