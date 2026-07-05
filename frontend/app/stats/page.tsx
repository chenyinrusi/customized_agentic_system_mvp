"use client";
import { useState, useEffect, useCallback } from "react";
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, PieChart, Pie, Cell } from "recharts";
import { Loader2, RefreshCw, ChevronLeft, ChevronRight } from "lucide-react";
import { getStatsSummary, getSessions, getFilterOptions, getBudgetInfo, getTrends, AuthError, getApiKey } from "@/lib/api";
import type { StatsSummary, SessionReport, FilterOptions, BudgetInfo, TrendPoint, LLMCallRecord } from "@/lib/types";

const COLORS = ["#3b82f6", "#10b981", "#f59e0b", "#ef4444", "#8b5cf6", "#06b6d4"];

const fmtNum = (n: number) => n >= 1000000 ? `${(n/1e6).toFixed(1)}M` : n >= 1000 ? `${(n/1000).toFixed(1)}k` : String(n);
const fmtCost = (c: number) => c >= 0.01 ? `$${c.toFixed(2)}` : `$${c.toFixed(4)}`;
const fmtMs = (ms: number) => ms >= 60000 ? `${(ms/60000).toFixed(1)}m` : ms >= 1000 ? `${(ms/1000).toFixed(1)}s` : `${ms}ms`;

// ── Pagination component ──

function PaginationBar({ page, limit, total, setPage, setLimit }: {
  page: number; limit: number; total: number;
  setPage: (p: number) => void; setLimit: (l: number) => void;
}) {
  const totalPages = Math.max(1, Math.ceil(total / limit));
  return (
    <div style={{ display: "flex", alignItems: "center", gap: 12, fontSize: 13, marginTop: 8 }}>
      <button onClick={() => setPage(page - 1)} disabled={page <= 1}
        style={{ background: "var(--surface)", color: "var(--text)", border: "1px solid #444", borderRadius: 6, padding: "4px 8px", cursor: page > 1 ? "pointer" : "default", opacity: page > 1 ? 1 : 0.4, display: "flex", alignItems: "center", gap: 4 }}>
        <ChevronLeft size={14} /> Prev
      </button>
      <span style={{ color: "var(--muted)" }}>{page} / {totalPages}</span>
      <button onClick={() => setPage(page + 1)} disabled={page >= totalPages}
        style={{ background: "var(--surface)", color: "var(--text)", border: "1px solid #444", borderRadius: 6, padding: "4px 8px", cursor: page < totalPages ? "pointer" : "default", opacity: page < totalPages ? 1 : 0.4, display: "flex", alignItems: "center", gap: 4 }}>
        Next <ChevronRight size={14} />
      </button>
      <span style={{ color: "var(--muted)", marginLeft: 8 }}>{total} total</span>
      <select value={limit} onChange={(e) => { setLimit(Number(e.target.value)); setPage(1); }}
        style={{ background: "var(--surface)", color: "var(--text)", border: "1px solid #444", borderRadius: 6, padding: "4px 6px", fontSize: 12, marginLeft: "auto" }}>
        <option value={10}>10/page</option>
        <option value={20}>20/page</option>
        <option value={50}>50/page</option>
      </select>
    </div>
  );
}

// ── Main Page ──

export default function StatsPage() {
  const [data, setData] = useState<StatsSummary | null>(null);
  const [sessions, setSessions] = useState<SessionReport[]>([]);
  const [loading, setLoading] = useState(true);
  const [filterOptions, setFilterOptions] = useState<FilterOptions | null>(null);
  const [budget, setBudget] = useState<BudgetInfo | null>(null);
  const [trends, setTrends] = useState<TrendPoint[]>([]);
  const [trendBucket, setTrendBucket] = useState<"hour" | "day">("hour");
  const [filters, setFilters] = useState({ agent: "", model: "", session: "", date_from: "", date_to: "" });
  const [authRequired, setAuthRequired] = useState(false);

  // Pagination state
  const [sessionPage, setSessionPage] = useState(1);
  const [sessionLimit, setSessionLimit] = useState(20);
  const [sessionTotal, setSessionTotal] = useState(0);

  const fetchData = useCallback(async () => {
    setLoading(true);
    try {
      const [summary, sessResp, budgetData, trendData] = await Promise.all([
        getStatsSummary(filters),
        getSessions({ ...filters, limit: sessionLimit, offset: (sessionPage - 1) * sessionLimit }),
        getBudgetInfo().catch(() => null),
        getTrends(trendBucket, filters).catch(() => ({ points: [] })),
      ]);
      setData(summary);
      setSessions(sessResp.sessions);
      setSessionTotal(sessResp.total);
      setBudget(budgetData);
      setTrends(trendData.points || []);
    } catch (e) {
      if (e instanceof AuthError) setAuthRequired(true);
    }
    setLoading(false);
  }, [filters, trendBucket, sessionPage, sessionLimit]);

  useEffect(() => { fetchData(); }, [fetchData]);
  // Reset session page when filters change
  useEffect(() => { setSessionPage(1); }, [filters]);
  useEffect(() => {
    getFilterOptions()
      .then(setFilterOptions)
      .catch((e) => { if (e instanceof AuthError) setAuthRequired(true); });
  }, []);

  return (
    <div style={{ maxWidth: 1100, margin: "0 auto", padding: 20 }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 20 }}>
        <h1 style={{ fontSize: 22, fontWeight: 700 }}>LLM Call Statistics</h1>
        <button onClick={fetchData} style={{ background: "var(--surface)", color: "var(--text)", border: "1px solid #444", borderRadius: 6, padding: "6px 12px", cursor: "pointer", display: "flex", alignItems: "center", gap: 6 }}>
          <RefreshCw size={14} /> Refresh
        </button>
      </div>

      {authRequired && (
        <div style={{
          marginBottom: 20, padding: 16, borderRadius: 8,
          background: "rgba(255,165,0,0.08)", border: "1px solid rgba(255,165,0,0.2)",
          textAlign: "center",
        }}>
          <div style={{ fontSize: 14, color: "#ffa500", marginBottom: 4 }}>
            Authentication required
          </div>
          <div style={{ fontSize: 13, color: "var(--muted)" }}>
            Set your API key in the sidebar to access statistics.
          </div>
        </div>
      )}

      {/* Filters */}
      {filterOptions && !authRequired && (
        <div style={{ display: "flex", gap: 8, flexWrap: "wrap", marginBottom: 16 }}>
          <FilterSelect label="Agent" options={filterOptions.agents} value={filters.agent}
            onChange={(v) => setFilters((f) => ({ ...f, agent: v }))} />
          <FilterSelect label="Model" options={filterOptions.models} value={filters.model}
            onChange={(v) => setFilters((f) => ({ ...f, model: v }))} />
          <Select label="Bucket" options={["hour", "day"]} value={trendBucket}
            onChange={(v) => setTrendBucket(v as "hour" | "day")} />
          <input type="date" value={filters.date_from} onChange={(e) => setFilters((f) => ({ ...f, date_from: e.target.value }))}
            style={{ ...inputStyle, maxWidth: 150 }} title="Date from" />
          <input type="date" value={filters.date_to} onChange={(e) => setFilters((f) => ({ ...f, date_to: e.target.value }))}
            style={{ ...inputStyle, maxWidth: 150 }} title="Date to" />
        </div>
      )}

      {loading ? (
        <div style={{ display: "flex", justifyContent: "center", padding: 60 }}>
          <Loader2 size={32} className="animate-spin" style={{ animation: "spin 1s linear infinite" }} />
        </div>
      ) : data ? (
        <>
          {/* KPI Cards */}
          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(160px, 1fr))", gap: 12, marginBottom: 20 }}>
            <KpiCard label="Total Calls" value={fmtNum(data.total_calls)} />
            <KpiCard label="Tokens" value={fmtNum(data.total_tokens)} />
            <KpiCard label="Cost" value={fmtCost(data.cost_usd)} />
            <KpiCard label="Avg Duration" value={data.total_calls ? fmtMs(Math.round(data.duration_ms / data.total_calls)) : "0ms"} />
          </div>

          {/* Trend chart + Budget */}
          <div style={{ display: "grid", gridTemplateColumns: "1fr 240px", gap: 12, marginBottom: 20 }}>
            <div style={{ padding: 16, background: "var(--surface)", borderRadius: 8, border: "1px solid #333" }}>
              <h3 style={{ margin: "0 0 12px", fontSize: 15 }}>Trend ({trendBucket})</h3>
              <ResponsiveContainer width="100%" height={180}>
                <BarChart data={trends}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#333" />
                  <XAxis dataKey="time" tick={{ fontSize: 11 }} />
                  <YAxis tick={{ fontSize: 11 }} />
                  <Tooltip contentStyle={{ background: "#1a1a2e", border: "1px solid #444", borderRadius: 6 }} />
                  <Bar dataKey="calls" fill="#3b82f6" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
            {budget && (
              <div style={{ padding: 16, background: "var(--surface)", borderRadius: 8, border: "1px solid #333" }}>
                <h3 style={{ margin: "0 0 12px", fontSize: 15 }}>Daily Budget</h3>
                <div style={{ fontSize: 12, color: "var(--muted)", marginBottom: 4 }}>Today</div>
                <div style={{ fontSize: 24, fontWeight: 700, fontFamily: "monospace" }}>{fmtCost(budget.total_cost)}</div>
                <div style={{ fontSize: 12, color: "var(--muted)", marginBottom: 8 }}>of ${budget.budget_limit.toFixed(2)}</div>
                <div style={{ height: 8, borderRadius: 4, background: "#333", overflow: "hidden" }}>
                  <div style={{ height: "100%", width: `${Math.min(100, (budget.total_cost / budget.budget_limit) * 100)}%`, background: budget.total_cost / budget.budget_limit > 0.8 ? "#ef4444" : "#10b981", borderRadius: 4 }} />
                </div>
                <div style={{ fontSize: 11, color: "var(--muted)", marginTop: 6 }}>{budget.total_calls} calls today</div>
              </div>
            )}
          </div>

          {/* Pie charts */}
          <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 12, marginBottom: 20 }}>
            {data.by_agent.length > 0 && (
              <div style={{ padding: 16, background: "var(--surface)", borderRadius: 8, border: "1px solid #333" }}>
                <h3 style={{ margin: "0 0 12px", fontSize: 15 }}>By Agent</h3>
                <ResponsiveContainer width="100%" height={180}>
                  <PieChart>
                    <Pie data={data.by_agent} dataKey="calls" nameKey="agent_name" cx="50%" cy="50%" outerRadius={70} label={(e) => e.agent_name}>
                      {data.by_agent.map((_, i) => <Cell key={i} fill={COLORS[i % COLORS.length]} />)}
                    </Pie>
                    <Tooltip contentStyle={{ background: "#1a1a2e", border: "1px solid #444", borderRadius: 6 }} />
                  </PieChart>
                </ResponsiveContainer>
              </div>
            )}
            {data.by_model.length > 0 && (
              <div style={{ padding: 16, background: "var(--surface)", borderRadius: 8, border: "1px solid #333" }}>
                <h3 style={{ margin: "0 0 12px", fontSize: 15 }}>By Model</h3>
                <ResponsiveContainer width="100%" height={180}>
                  <PieChart>
                    <Pie data={data.by_model} dataKey="calls" nameKey="model" cx="50%" cy="50%" outerRadius={70} label={(e) => e.model}>
                      {data.by_model.map((_, i) => <Cell key={i} fill={COLORS[i % COLORS.length]} />)}
                    </Pie>
                    <Tooltip contentStyle={{ background: "#1a1a2e", border: "1px solid #444", borderRadius: 6 }} />
                  </PieChart>
                </ResponsiveContainer>
              </div>
            )}
          </div>

          {/* Recent Calls */}
          {data.recent.length > 0 && (
            <div style={{ padding: 16, background: "var(--surface)", borderRadius: 8, border: "1px solid #333", marginBottom: 20 }}>
              <h3 style={{ margin: "0 0 12px", fontSize: 15 }}>Recent Calls ({data.total} total)</h3>
              <table style={{ width: "100%", fontSize: 13, borderCollapse: "collapse" }}>
                <thead>
                  <tr style={{ borderBottom: "1px solid #444", textAlign: "left" }}>
                    <th style={{ padding: "8px 12px" }}>Time</th>
                    <th style={{ padding: "8px 12px" }}>Model</th>
                    <th style={{ padding: "8px 12px" }}>Tokens</th>
                    <th style={{ padding: "8px 12px" }}>Cost</th>
                    <th style={{ padding: "8px 12px" }}>Duration</th>
                  </tr>
                </thead>
                <tbody>
                  {data.recent.map((r) => (
                    <tr key={r.record_id} style={{ borderBottom: "1px solid #222" }}>
                      <td style={{ padding: "8px 12px", color: "var(--muted)", fontSize: 12, whiteSpace: "nowrap" }}>
                        {r.timestamp?.slice(11, 19) || "-"}
                      </td>
                      <td style={{ padding: "8px 12px", fontFamily: "monospace", fontSize: 12 }}>{r.model}</td>
                      <td style={{ padding: "8px 12px" }}>{(r.tokens_in + r.tokens_out).toLocaleString()}</td>
                      <td style={{ padding: "8px 12px" }}>{fmtCost(r.cost_usd)}</td>
                      <td style={{ padding: "8px 12px", color: "var(--muted)", fontSize: 12 }}>{fmtMs(r.duration_ms)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          {/* Sessions table */}
          {sessions.length > 0 && (
            <div style={{ padding: 16, background: "var(--surface)", borderRadius: 8, border: "1px solid #333" }}>
              <h3 style={{ margin: "0 0 12px", fontSize: 15 }}>Sessions</h3>
              <table style={{ width: "100%", fontSize: 13, borderCollapse: "collapse" }}>
                <thead>
                  <tr style={{ borderBottom: "1px solid #444", textAlign: "left" }}>
                    <th style={{ padding: "8px 12px" }}>Session</th>
                    <th style={{ padding: "8px 12px" }}>Calls</th>
                    <th style={{ padding: "8px 12px" }}>Tokens</th>
                    <th style={{ padding: "8px 12px" }}>Cost</th>
                    <th style={{ padding: "8px 12px" }}>Last Call</th>
                  </tr>
                </thead>
                <tbody>
                  {sessions.map((s) => (
                    <tr key={s.session_id} style={{ borderBottom: "1px solid #222" }}>
                      <td style={{ padding: "8px 12px", color: "var(--accent)", fontFamily: "monospace", fontSize: 12 }}>{s.session_id.slice(0, 20)}</td>
                      <td style={{ padding: "8px 12px" }}>{s.calls}</td>
                      <td style={{ padding: "8px 12px" }}>{fmtNum(s.tokens_in + s.tokens_out)}</td>
                      <td style={{ padding: "8px 12px" }}>{fmtCost(s.cost)}</td>
                      <td style={{ padding: "8px 12px", color: "var(--muted)", fontSize: 12 }}>{s.last_call?.slice(0, 16) || "-"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              <PaginationBar page={sessionPage} limit={sessionLimit} total={sessionTotal}
                setPage={setSessionPage} setLimit={setSessionLimit} />
            </div>
          )}
        </>
      ) : null}
    </div>
  );
}

function KpiCard({ label, value }: { label: string; value: string }) {
  return (
    <div style={{ padding: 16, background: "var(--surface)", borderRadius: 8, border: "1px solid #333" }}>
      <div style={{ fontSize: 12, color: "var(--muted)", marginBottom: 4 }}>{label}</div>
      <div style={{ fontSize: 22, fontWeight: 700, fontFamily: "monospace" }}>{value}</div>
    </div>
  );
}

const inputStyle: React.CSSProperties = {
  background: "var(--surface)", color: "var(--text)", border: "1px solid #444",
  borderRadius: 6, padding: "6px 10px", fontSize: 13,
};

function FilterSelect({ label, options, value, onChange }: { label: string; options: string[]; value: string; onChange: (v: string) => void }) {
  return (
    <select value={value} onChange={(e) => onChange(e.target.value)} style={{ ...inputStyle, maxWidth: 200 }}>
      <option value="">All {label}s</option>
      {options.map((o) => <option key={o} value={o}>{o}</option>)}
    </select>
  );
}

function Select({ label, options, value, onChange }: { label: string; options: string[]; value: string; onChange: (v: string) => void }) {
  return (
    <select value={value} onChange={(e) => onChange(e.target.value)} style={{ ...inputStyle, maxWidth: 120 }}>
      {options.map((o) => <option key={o} value={o}>{o}</option>)}
    </select>
  );
}
