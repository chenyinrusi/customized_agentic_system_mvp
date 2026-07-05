"use client";
import { useState } from "react";
import { MessageSquare, Plus, Trash2, ChevronLeft, ChevronRight } from "lucide-react";
import type { ChatSession } from "@/lib/types";
import { deleteSession, createSession, saveSession, setActiveSession } from "@/lib/storage";

interface Props {
  sessions: ChatSession[];
  activeId: string | null;
  onSwitch: (session: ChatSession) => void;
  onNew: (session: ChatSession) => void;
  onDelete: (id: string) => void;
}

export default function Sidebar({ sessions, activeId, onSwitch, onNew, onDelete }: Props) {
  const [collapsed, setCollapsed] = useState(false);

  const handleNew = () => {
    const session = createSession();
    saveSession(session);
    setActiveSession(session.id);
    onNew(session);
  };

  const handleDelete = (e: React.MouseEvent, id: string) => {
    e.stopPropagation();
    const session = sessions.find((s) => s.id === id);
    if (!session) return;
    if (!confirm(`Delete "${session.title}"? This cannot be undone.`)) return;
    deleteSession(id);
    onDelete(id);
  };

  const width = collapsed ? 0 : 240;

  return (
    <>
      {/* Toggle button */}
      <button
        onClick={() => setCollapsed(!collapsed)}
        style={{
          position: "fixed",
          left: collapsed ? 8 : width + 8,
          top: 58,
          zIndex: 50,
          background: "var(--surface)",
          border: "1px solid #333",
          borderRadius: 6,
          color: "var(--muted)",
          cursor: "pointer",
          padding: "4px 6px",
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          transition: "left 0.2s",
        }}
        title={collapsed ? "Show sessions" : "Hide sessions"}
      >
        {collapsed ? <ChevronRight size={16} /> : <ChevronLeft size={16} />}
      </button>

      {/* Sidebar panel */}
      <div
        style={{
          position: "fixed",
          left: 0,
          top: 49,
          bottom: 0,
          width,
          background: "var(--surface)",
          borderRight: collapsed ? "none" : "1px solid #333",
          overflow: "hidden",
          transition: "width 0.2s",
          zIndex: 40,
          display: "flex",
          flexDirection: "column",
        }}
      >
        <div style={{ width: 240, height: "100%", display: "flex", flexDirection: "column" }}>
          {/* New Chat button */}
          <div style={{ padding: "10px 12px" }}>
            <button
              onClick={handleNew}
              style={{
                width: "100%",
                display: "flex",
                alignItems: "center",
                gap: 8,
                padding: "8px 12px",
                background: "rgba(79,195,247,0.1)",
                border: "1px solid rgba(79,195,247,0.2)",
                borderRadius: 8,
                color: "var(--accent)",
                cursor: "pointer",
                fontSize: 13,
                fontWeight: 600,
              }}
            >
              <Plus size={16} />
              New Chat
            </button>
          </div>

          {/* Session list */}
          <div style={{ flex: 1, overflow: "auto", padding: "0 8px" }}>
            {sessions.length === 0 && (
              <div style={{ textAlign: "center", color: "var(--muted)", fontSize: 12, padding: "20px 0" }}>
                No saved conversations
              </div>
            )}
            {sessions.map((session) => {
              const isActive = session.id === activeId;
              const date = new Date(session.updatedAt);
              const timeStr = isToday(date)
                ? date.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })
                : date.toLocaleDateString([], { month: "short", day: "numeric" });
              return (
                <div
                  key={session.id}
                  onClick={() => {
                    setActiveSession(session.id);
                    onSwitch(session);
                  }}
                  style={{
                    display: "flex",
                    alignItems: "center",
                    padding: "8px 10px",
                    marginBottom: 2,
                    borderRadius: 6,
                    cursor: "pointer",
                    background: isActive ? "rgba(79,195,247,0.08)" : "transparent",
                    border: isActive ? "1px solid rgba(79,195,247,0.15)" : "1px solid transparent",
                    transition: "background 0.15s",
                  }}
                  onMouseEnter={(e) => {
                    if (!isActive) (e.currentTarget as HTMLElement).style.background = "rgba(255,255,255,0.03)";
                  }}
                  onMouseLeave={(e) => {
                    if (!isActive) (e.currentTarget as HTMLElement).style.background = "transparent";
                  }}
                >
                  <MessageSquare size={14} style={{ color: "var(--muted)", flexShrink: 0, marginRight: 8 }} />
                  <div style={{ flex: 1, minWidth: 0 }}>
                    <div
                      style={{
                        fontSize: 13,
                        fontWeight: isActive ? 600 : 400,
                        color: isActive ? "var(--text)" : "var(--muted)",
                        whiteSpace: "nowrap",
                        overflow: "hidden",
                        textOverflow: "ellipsis",
                      }}
                    >
                      {session.title}
                    </div>
                    <div style={{ fontSize: 11, color: "var(--muted)" }}>
                      {timeStr} · {session.messages.length} msgs
                    </div>
                  </div>
                  <button
                    onClick={(e) => handleDelete(e, session.id)}
                    style={{
                      background: "none",
                      border: "none",
                      color: "var(--muted)",
                      cursor: "pointer",
                      padding: 2,
                      opacity: 0.5,
                      flexShrink: 0,
                    }}
                    title="Delete session"
                    onMouseEnter={(e) => {
                      (e.currentTarget as HTMLElement).style.opacity = "1";
                      (e.currentTarget as HTMLElement).style.color = "var(--red)";
                    }}
                    onMouseLeave={(e) => {
                      (e.currentTarget as HTMLElement).style.opacity = "0.5";
                      (e.currentTarget as HTMLElement).style.color = "var(--muted)";
                    }}
                  >
                    <Trash2 size={14} />
                  </button>
                </div>
              );
            })}
          </div>
        </div>
      </div>
    </>
  );
}

function isToday(date: Date): boolean {
  const now = new Date();
  return (
    date.getDate() === now.getDate() &&
    date.getMonth() === now.getMonth() &&
    date.getFullYear() === now.getFullYear()
  );
}
