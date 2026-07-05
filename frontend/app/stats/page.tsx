"use client";
import { useState, useEffect, useCallback } from "react";
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, PieChart, Pie, Cell } from "recharts";
import { Loader2, RefreshCw } from "lucide-react";
import { getStatsSummary, getSessions, getFilterOptions, getBudgetInfo, getTrends, AuthError, getApiKey } from "@/lib/api";
import type { StatsSummary, SessionReport, FilterOptions, BudgetInfo, TrendPoint } from "@/lib/types";

const COLORS = ["#3b82f6", "#10b981", "#f59e0b", "#ef4444", "#8b5cf6", "#06b6d4"];

const fmtNum = (n: number) => n >= 1000000 ? `${(n/1e6).toFixed(1)}M` : n >= 1000 ? `${(n/1000).toFixed(1)}k` : String(n);
const fmtCost = (c: number) => c >= 0.01 ? `$${c.toFixed(2)}` : `$${c.toFixed(4)}`;
const fmtMs = (ms: number) => ms >= 60000 ? `${(ms/60000).toFixed(1)}m` : ms >= 1000 ? `${(ms/1000).toFixed(1)}s` : `${ms}ms`;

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

  const fetchData = useCallback(async () => {
    setLoading(true);
    try {
      const [summary, sessResp, budgetData, trendData] = await Promise.all([
        getStatsSummary(filters),
        getSessions(filters),
        getBudgetInfo().catch(() => null),
        getTrends(trendBucket, filters).catch(() => ({ points: [] })),
      ]);
      setData(summary);
      setSessions(sessResp.sessions);
      setBudget(budgetData);
      setTrends(trendData.points || []);
    } catch (e) {
      if (e instanceof AuthError) setAuthRequired(true);
    }
    setLoading(false);
  }, [filters, trendBucket]);

  useEffect(() => { fetchData(); }, [fetchData]);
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
            Set your API key on the <a href="/" style={{ color: "var(--accent)" }}>Chat page</a> first.
          </div>
        </div>
      )}

      {/* Filters */}
      {filterOptions && (
        <div style={{ display: "flex", gap: 10, marginBottom: 20, flexWrap: "wrap" }}>
          <FilterSelect label="Agent" options={filterOptions.agents} value={filters.agent} onChange={(v) => setFilters({ ...filters, agent: v })} />
          <FilterSelect label="Model" options={filterOptions.models} value={filters.model} onChange={(v) => setFilters({ ...filters, model: v })} />
          <input type="date" value={filters.date_from} onChange={(e) => setFilters({ ...filters, date_from: e.target.value })}
            style={inputStyle} title="From date" />
          <input type="date" value={filters.date_to} onChange={(e) => setFilters({ ...filters, date_to: e.target.value })}
            style={inputStyle} title="To date" />
        </div>
      )}

      {loading && !data ? (
        <div style={{ textAlign: "center", padding: 60 }}><Loader2 size={32} style={{ animation: "spin 1s linear infinite", color: "var(--accent)" }} /></div>
      ) : data ? (
        <>
          {/* KPI Cards */}
          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(180px, 1fr))", gap: 14, marginBottom: 28 }}>
            <KpiCard label="Total Calls" value={fmtNum(data.total_calls)} />
            <KpiCard label="Input Tokens" value={fmtNum(data.tokens_in)} />
            <KpiCard label="Output Tokens" value={fmtNum(data.tokens_out)} />
            <KpiCard label="Total Cost" value={fmtCost(data.cost_usd)} />
            <KpiCard label="Avg Duration" value={fmtMs(data.total_calls > 0 ? data.duration_ms / data.total_calls : 0)} />
          </div>

          {/* Budget Bar */}
          {budget && (
            <div style={{ marginBottom: 28, padding: 16, background: "var(--surface)", borderRadius: 8, border: "1px solid #333" }}>
              <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 8, fontSize: 14 }}>
                <span>Daily Budget</span>
                <span style={{ color: budget.budget_remaining > 0 ? "var(--green)" : "var(--red)" }}>
                  {fmtCost(budget.total_cost)} / {fmtCost(budget.budget_limit)} ({budget.total_calls} calls)
                </span>
              </div>
              <div style={{ width: "100%", height: 8, background: "#333", borderRadius: 4, overflow: "hidden" }}>
                <div style={{
                  width: `${Math.min(100, (budget.total_cost / budget.budget_limit) * 100)}%`,
                  height: "100%", background: budget.budget_remaining > 0 ? "var(--accent)" : "var(--red)",
                  transition: "width 0.3s",
                }} />
              </div>
            </div>
          )}

          {/* Trends */}
          {trends.length > 0 && (
            <div style={{ marginBottom: 28, padding: 16, background: "var(--surface)", borderRadius: 8, border: "1px solid #333" }}>
              <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 12 }}>
                <h3 style={{ margin: 0, fontSize: 15 }}>Trends</h3>
                <button onClick={() => setTrendBucket(trendBucket === "hour" ? "day" : "hour")}
                  style={{ background: "#333", color: "var(--text)", border: "none", borderRadius: 4, padding: "4px 10px", cursor: "pointer", fontSize: 12 }}>
                  {trendBucket === "hour" ? "Per Hour" : "Per Day"}
                </button>
              </div>
              <ResponsiveContainer width="100%" height={200}>
                <BarChart data={trends}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#333" />
                  <XAxis dataKey="time" stroke="#888" fontSize={11} tickFormatter={(v: string) => trendBucket === "hour" ? v.slice(11, 16) : v.slice(5)} />
                  <YAxis stroke="#888" fontSize={11} />
                  <Tooltip contentStyle={{ background: "#1a1a2e", border: "1px solid #444", borderRadius: 6 }} />
                  <Bar dataKey="calls" fill="var(--accent)" radius={[3, 3, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}

          {/* Agent / Model breakdown */}
          <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 20, marginBottom: 28 }}>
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

          {/* Sessions table */}
          {sessions.length > 0 && (
            <div style={{ padding: 16, background: "var(--surface)", borderRadius: 8, border: "1px solid #333" }}>
              <h3 style={{ margin: "0 0 12px", fontSize: 15 }}>Sessions ({sessions.length})</h3>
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
