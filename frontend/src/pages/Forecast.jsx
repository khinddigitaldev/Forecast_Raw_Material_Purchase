import React, { useState } from "react";
import { api } from "@/lib/api";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Input } from "@/components/ui/input";
import { toast } from "sonner";
import { Sparkles, Play, AlertTriangle } from "lucide-react";
import {
  ResponsiveContainer,
  LineChart,
  Line,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  Legend,
} from "recharts";

const METHODS = [
  { v: "kmi_balanced", label: "KMI Balanced · net requirement (recommended)" },
  { v: "bom_explosion", label: "BOM Explosion (plan-driven, gross)" },
  { v: "moving_average", label: "Moving Average (4 periods)" },
  { v: "exp_smoothing", label: "Exponential Smoothing (α=0.4)" },
  { v: "ai_augmented", label: "AI-augmented blend" },
];

export default function Forecast() {
  const [method, setMethod] = useState("kmi_balanced");
  const [horizon, setHorizon] = useState(3);
  const [granularity, setGranularity] = useState("monthly");
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [insight, setInsight] = useState(null);
  const [aiLoading, setAiLoading] = useState(false);
  const [selectedSku, setSelectedSku] = useState(null);

  const run = async () => {
    setLoading(true);
    try {
      const r = await api.post("/forecast", { method, horizon: Number(horizon), granularity });
      setResult(r.data);
      setInsight(null);
      setSelectedSku(r.data.rows[0]?.sku || null);
      toast.success(`Forecast generated · ${r.data.rows.length} materials`);
    } catch (e) {
      toast.error("Forecast failed");
    } finally {
      setLoading(false);
    }
  };

  const askAI = async () => {
    if (!result) return;
    setAiLoading(true);
    try {
      const r = await api.post("/ai-insights", { forecast_id: result.id });
      setInsight(r.data.insight);
    } catch (e) {
      toast.error("AI insight failed");
    } finally {
      setAiLoading(false);
    }
  };

  const selected = result?.rows.find((r) => r.sku === selectedSku);
  const chartData = selected?.periods.map((p) => ({
    period: p.period,
    required: p.required,
    balance_to_go: p.balance_to_go ?? 0,
    on_hand: p.projected_on_hand,
    safety: selected.safety_stock,
  })) || [];

  return (
    <div className="space-y-5" data-testid="forecast-root">
      {/* Control bar */}
      <Card className="rounded-sm shadow-none border-border">
        <CardContent className="p-5 grid grid-cols-1 md:grid-cols-5 gap-3 items-end">
          <div className="md:col-span-2">
            <label className="text-[10px] uppercase tracking-widest font-mono text-muted-foreground">
              Method
            </label>
            <Select value={method} onValueChange={setMethod}>
              <SelectTrigger className="rounded-sm font-mono mt-1" data-testid="forecast-method">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {METHODS.map((m) => (
                  <SelectItem key={m.v} value={m.v}>{m.label}</SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
          <div>
            <label className="text-[10px] uppercase tracking-widest font-mono text-muted-foreground">Horizon</label>
            <Input
              type="number"
              min={2}
              max={52}
              value={horizon}
              onChange={(e) => setHorizon(e.target.value)}
              className="rounded-sm font-mono mt-1"
              data-testid="forecast-horizon"
            />
          </div>
          <div>
            <label className="text-[10px] uppercase tracking-widest font-mono text-muted-foreground">Granularity</label>
            <Select value={granularity} onValueChange={setGranularity}>
              <SelectTrigger className="rounded-sm font-mono mt-1" data-testid="forecast-gran">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="weekly">Weekly</SelectItem>
                <SelectItem value="monthly">Monthly</SelectItem>
              </SelectContent>
            </Select>
          </div>
          <Button onClick={run} disabled={loading} className="rounded-sm" data-testid="forecast-run">
            <Play size={14} className="mr-1" /> {loading ? "Running..." : "Run forecast"}
          </Button>
        </CardContent>
      </Card>

      {result && (
        <>
          {/* Balanced FG demand (KMI step 1) */}
          {result.method === "kmi_balanced" && result.balanced_fg && Object.keys(result.balanced_fg).length > 0 && (
            <Card className="rounded-sm shadow-none border-border">
              <CardHeader className="border-b border-border py-4">
                <CardTitle className="text-sm font-medium uppercase tracking-wider font-mono text-muted-foreground">
                  Balanced FG demand · Forecast − (On-hand + Incoming)
                </CardTitle>
              </CardHeader>
              <CardContent className="p-0 overflow-x-auto">
                <table className="tbl">
                  <thead>
                    <tr>
                      <th>Finished good</th>
                      {result.periods.map((p) => (
                        <th key={p} className="text-right font-mono">{p}</th>
                      ))}
                      <th className="text-right">Total</th>
                    </tr>
                  </thead>
                  <tbody>
                    {Object.entries(result.balanced_fg).map(([fg, per]) => {
                      const total = result.periods.reduce((s, p) => s + (per[p] || 0), 0);
                      return (
                        <tr key={fg} data-testid={`balanced-fg-${fg}`}>
                          <td className="font-mono font-medium">{fg}</td>
                          {result.periods.map((p) => (
                            <td key={p} className="text-right font-mono">
                              {per[p] > 0 ? per[p] : <span className="text-muted-foreground">—</span>}
                            </td>
                          ))}
                          <td className="text-right font-mono font-medium">{total.toFixed(0)}</td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </CardContent>
            </Card>
          )}

          {/* AI insights panel */}
          <Card className="rounded-sm shadow-none border-border ai-panel bg-blue-50/40 dark:bg-blue-950/20">
            <CardHeader className="border-b border-border py-4 flex flex-row items-center justify-between space-y-0">
              <CardTitle className="text-sm font-medium uppercase tracking-wider font-mono text-blue-700 dark:text-blue-300 flex items-center gap-2">
                <Sparkles size={14} /> AI planner insights
              </CardTitle>
              <Button
                size="sm"
                variant="outline"
                onClick={askAI}
                disabled={aiLoading}
                className="rounded-sm"
                data-testid="ai-generate"
              >
                {aiLoading ? "Thinking..." : insight ? "Regenerate" : "Generate insight"}
              </Button>
            </CardHeader>
            <CardContent className="p-5">
              {insight ? (
                <pre className="whitespace-pre-wrap text-sm leading-relaxed font-sans" data-testid="ai-output">
                  {insight}
                </pre>
              ) : (
                <p className="text-sm text-muted-foreground">
                  Ask Claude to summarize the forecast, flag risks and propose reorder actions.
                </p>
              )}
            </CardContent>
          </Card>

          {/* Forecast results table */}
          <Card className="rounded-sm shadow-none border-border">
            <CardHeader className="border-b border-border py-4">
              <CardTitle className="text-sm font-medium uppercase tracking-wider font-mono text-muted-foreground">
                Raw material requirements · {result.method.replace("_", " ")} · {result.horizon} {result.granularity}
              </CardTitle>
            </CardHeader>
            <CardContent className="p-0 overflow-x-auto">
              <table className="tbl">
                <thead>
                  <tr>
                    <th>SKU</th>
                    <th>Material</th>
                    <th className="text-right">Gross req.</th>
                    <th className="text-right">On hand</th>
                    <th className="text-right">Balance to go</th>
                    <th className="text-right">Procure $</th>
                    <th>Shortage at</th>
                    <th>Supplier</th>
                    <th className="text-right">Lead</th>
                    <th></th>
                  </tr>
                </thead>
                <tbody>
                  {result.rows.map((r) => (
                    <tr
                      key={r.sku}
                      className={selectedSku === r.sku ? "bg-muted/60" : ""}
                      data-testid={`forecast-row-${r.sku}`}
                    >
                      <td className="font-mono font-medium">{r.sku}</td>
                      <td>{r.name}</td>
                      <td className="font-mono text-right text-muted-foreground">{r.total_required.toLocaleString()} {r.uom}</td>
                      <td className="font-mono text-right text-muted-foreground">{r.on_hand}</td>
                      <td className="font-mono text-right">
                        <span className={r.balance_to_go_total > 0 ? "text-blue-600 dark:text-blue-400 font-medium" : "text-emerald-600 dark:text-emerald-400"}>
                          {(r.balance_to_go_total ?? 0).toLocaleString()} {r.uom}
                        </span>
                      </td>
                      <td className="font-mono text-right">${r.total_value.toLocaleString()}</td>
                      <td className="font-mono">
                        {r.shortage_period ? (
                          <span className="text-red-600 dark:text-red-400 inline-flex items-center gap-1">
                            <AlertTriangle size={12} /> {r.shortage_period}
                          </span>
                        ) : (
                          <span className="text-emerald-600 dark:text-emerald-400">covered</span>
                        )}
                      </td>
                      <td className="text-sm">{r.supplier_name}</td>
                      <td className="font-mono text-right">{r.lead_time_days}d</td>
                      <td>
                        <button
                          onClick={() => setSelectedSku(r.sku)}
                          className="text-xs font-mono text-blue-600 dark:text-blue-400 hover:underline"
                          data-testid={`forecast-inspect-${r.sku}`}
                        >
                          inspect
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </CardContent>
          </Card>

          {/* Period chart for selected */}
          {selected && (
            <Card className="rounded-sm shadow-none border-border">
              <CardHeader className="border-b border-border py-4">
                <CardTitle className="text-sm font-medium uppercase tracking-wider font-mono text-muted-foreground">
                  {selected.sku} — projected on-hand vs requirement
                </CardTitle>
              </CardHeader>
              <CardContent className="p-4 h-80">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={chartData} margin={{ top: 10, right: 16, bottom: 0, left: -10 }}>
                    <CartesianGrid strokeDasharray="2 2" stroke="hsl(var(--border))" />
                    <XAxis dataKey="period" tick={{ fontSize: 10, fontFamily: "IBM Plex Mono" }} stroke="hsl(var(--muted-foreground))" />
                    <YAxis tick={{ fontSize: 10, fontFamily: "IBM Plex Mono" }} stroke="hsl(var(--muted-foreground))" />
                    <Tooltip
                      contentStyle={{
                        background: "hsl(var(--popover))",
                        border: "1px solid hsl(var(--border))",
                        borderRadius: 2,
                        fontFamily: "IBM Plex Mono",
                        fontSize: 12,
                      }}
                    />
                    <Legend wrapperStyle={{ fontSize: 11, fontFamily: "IBM Plex Mono" }} />
                    <Line type="monotone" dataKey="required" name="Gross required" stroke="hsl(var(--chart-4))" strokeWidth={2} dot={false} />
                    <Line type="monotone" dataKey="balance_to_go" name="Balance to go" stroke="hsl(var(--chart-1))" strokeWidth={2} dot={false} />
                    <Line type="monotone" dataKey="on_hand" name="Projected on-hand" stroke="hsl(var(--chart-2))" strokeWidth={2} dot={false} />
                    <Line type="monotone" dataKey="safety" name="Safety stock" stroke="hsl(var(--chart-3))" strokeDasharray="4 3" strokeWidth={1.5} dot={false} />
                  </LineChart>
                </ResponsiveContainer>
              </CardContent>
            </Card>
          )}
        </>
      )}

      {!result && (
        <div className="border border-dashed border-border rounded-sm p-10 text-center text-sm text-muted-foreground">
          Configure parameters and run a forecast to see projected requirements, shortages, and AI insights.
        </div>
      )}
    </div>
  );
}
