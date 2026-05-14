import React, { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import {
  AlertTriangle,
  Boxes,
  DollarSign,
  Factory,
  TrendingUp,
  Truck,
  ArrowRight,
} from "lucide-react";
import {
  ResponsiveContainer,
  LineChart,
  Line,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  BarChart,
  Bar,
  Legend,
} from "recharts";
import { Link } from "react-router-dom";

const Stat = ({ label, value, sub, icon: Icon, tone = "default", testid }) => (
  <Card
    className="rounded-sm shadow-none border-border"
    data-testid={testid}
  >
    <CardContent className="p-5">
      <div className="flex items-start justify-between">
        <div>
          <div className="text-[10px] uppercase tracking-widest text-muted-foreground font-mono">
            {label}
          </div>
          <div className="mt-2 text-3xl font-semibold font-mono tabular-nums tracking-tight">
            {value}
          </div>
          {sub && (
            <div className="mt-1 text-xs text-muted-foreground font-mono">{sub}</div>
          )}
        </div>
        <div
          className={`p-2 rounded-sm border border-border ${
            tone === "danger"
              ? "text-red-600 dark:text-red-400"
              : tone === "accent"
              ? "text-blue-600 dark:text-blue-400"
              : "text-muted-foreground"
          }`}
        >
          <Icon size={18} />
        </div>
      </div>
    </CardContent>
  </Card>
);

export default function Dashboard() {
  const [kpis, setKpis] = useState(null);
  const [demand, setDemand] = useState([]);
  const [latest, setLatest] = useState(null);

  const load = async () => {
    const [k, d, fc] = await Promise.all([
      api.get("/dashboard/kpis").then((r) => r.data),
      api.get("/demand").then((r) => r.data),
      api.get("/forecast/latest").then((r) => r.data),
    ]);
    setKpis(k);
    setDemand(d);
    setLatest(fc && fc.rows ? fc : null);
  };

  useEffect(() => {
    load();
  }, []);

  // Aggregate finished-goods demand by period
  const demandSeries = (() => {
    const map = {};
    demand.forEach((d) => {
      if (!map[d.period]) map[d.period] = { period: d.period, actual: 0, plan: 0 };
      map[d.period][d.type === "actual" ? "actual" : "plan"] += d.qty;
    });
    return Object.values(map).sort((a, b) => a.period.localeCompare(b.period));
  })();

  // Top 5 raw materials by forecast value from latest
  const topRaw = (latest?.rows || [])
    .filter((r) => r.item_type === "raw")
    .sort((a, b) => b.total_value - a.total_value)
    .slice(0, 6)
    .map((r) => ({ name: r.sku, value: r.total_value, req: r.total_required }));

  return (
    <div className="space-y-6" data-testid="dashboard-root">
      {/* Hero strip */}
      <div className="relative border border-border rounded-sm overflow-hidden">
        <div className="grid-bg absolute inset-0 opacity-40 pointer-events-none" />
        <div className="relative p-6 md:p-8 flex flex-col md:flex-row md:items-end justify-between gap-4">
          <div>
            <div className="text-[10px] uppercase tracking-widest text-muted-foreground font-mono">
              Plant Operations · Real-time
            </div>
            <h2 className="mt-1 text-2xl md:text-3xl font-semibold tracking-tight">
              Raw material outlook for the next quarter
            </h2>
            <p className="mt-2 max-w-2xl text-sm text-muted-foreground">
              Live signal from Infor LN — production plans, BOMs and on-hand stock are
              exploded into forward requirements across {latest?.horizon || 12} {latest?.granularity || "weekly"} buckets.
            </p>
          </div>
          <Link to="/forecast">
            <Button className="rounded-sm" data-testid="run-forecast-cta">
              Run forecast <ArrowRight size={14} className="ml-2" />
            </Button>
          </Link>
        </div>
      </div>

      {/* KPIs */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <Stat
          label="Total SKUs"
          value={kpis?.total_skus ?? "—"}
          sub={`${kpis?.raw_skus ?? 0} raw · ${kpis?.fg_skus ?? 0} finished`}
          icon={Boxes}
          testid="kpi-total-skus"
        />
        <Stat
          label="Inventory Value"
          value={kpis ? `$${kpis.inventory_value.toLocaleString()}` : "—"}
          sub={`${kpis?.open_pos ?? 0} open POs`}
          icon={DollarSign}
          tone="accent"
          testid="kpi-inventory-value"
        />
        <Stat
          label="Shortages"
          value={kpis?.shortages ?? 0}
          sub={kpis?.has_forecast ? "in current forecast" : "run a forecast"}
          icon={AlertTriangle}
          tone={kpis?.shortages ? "danger" : "default"}
          testid="kpi-shortages"
        />
        <Stat
          label="Suppliers"
          value={kpis?.suppliers ?? "—"}
          sub="active vendors"
          icon={Truck}
          testid="kpi-suppliers"
        />
      </div>

      {/* Charts */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <Card className="lg:col-span-2 rounded-sm shadow-none border-border">
          <CardHeader className="border-b border-border py-4">
            <CardTitle className="text-sm font-medium uppercase tracking-wider font-mono text-muted-foreground flex items-center gap-2">
              <TrendingUp size={14} /> Finished-goods demand · actual vs plan
            </CardTitle>
          </CardHeader>
          <CardContent className="p-4 h-72">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={demandSeries} margin={{ top: 12, right: 12, bottom: 0, left: -10 }}>
                <CartesianGrid strokeDasharray="2 2" stroke="hsl(var(--border))" />
                <XAxis
                  dataKey="period"
                  tick={{ fontSize: 10, fontFamily: "IBM Plex Mono" }}
                  stroke="hsl(var(--muted-foreground))"
                />
                <YAxis
                  tick={{ fontSize: 10, fontFamily: "IBM Plex Mono" }}
                  stroke="hsl(var(--muted-foreground))"
                />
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
                <Line
                  type="monotone"
                  dataKey="actual"
                  stroke="hsl(var(--chart-1))"
                  strokeWidth={2}
                  dot={false}
                />
                <Line
                  type="monotone"
                  dataKey="plan"
                  stroke="hsl(var(--chart-3))"
                  strokeWidth={2}
                  strokeDasharray="4 3"
                  dot={false}
                />
              </LineChart>
            </ResponsiveContainer>
          </CardContent>
        </Card>

        <Card className="rounded-sm shadow-none border-border">
          <CardHeader className="border-b border-border py-4">
            <CardTitle className="text-sm font-medium uppercase tracking-wider font-mono text-muted-foreground flex items-center gap-2">
              <Factory size={14} /> Top raw materials · forecast $
            </CardTitle>
          </CardHeader>
          <CardContent className="p-4 h-72">
            {topRaw.length === 0 ? (
              <div className="h-full flex flex-col items-center justify-center text-center gap-3">
                <p className="text-sm text-muted-foreground">
                  No forecast yet. Run one to see top-spend materials.
                </p>
                <Link to="/forecast">
                  <Button size="sm" variant="outline" className="rounded-sm">
                    Open forecast
                  </Button>
                </Link>
              </div>
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={topRaw} layout="vertical" margin={{ left: 10, right: 10 }}>
                  <CartesianGrid strokeDasharray="2 2" stroke="hsl(var(--border))" />
                  <XAxis type="number" tick={{ fontSize: 10, fontFamily: "IBM Plex Mono" }} stroke="hsl(var(--muted-foreground))" />
                  <YAxis
                    type="category"
                    dataKey="name"
                    width={110}
                    tick={{ fontSize: 10, fontFamily: "IBM Plex Mono" }}
                    stroke="hsl(var(--muted-foreground))"
                  />
                  <Tooltip
                    contentStyle={{
                      background: "hsl(var(--popover))",
                      border: "1px solid hsl(var(--border))",
                      borderRadius: 2,
                      fontFamily: "IBM Plex Mono",
                      fontSize: 12,
                    }}
                  />
                  <Bar dataKey="value" fill="hsl(var(--chart-1))" />
                </BarChart>
              </ResponsiveContainer>
            )}
          </CardContent>
        </Card>
      </div>

      {/* Shortages list */}
      <Card className="rounded-sm shadow-none border-border">
        <CardHeader className="border-b border-border py-4">
          <CardTitle className="text-sm font-medium uppercase tracking-wider font-mono text-muted-foreground flex items-center gap-2">
            <AlertTriangle size={14} /> Shortage alerts
          </CardTitle>
        </CardHeader>
        <CardContent className="p-0">
          {!latest?.shortages?.length ? (
            <div className="p-8 text-sm text-muted-foreground text-center">
              No shortages detected in the current forecast horizon.
            </div>
          ) : (
            <table className="tbl">
              <thead>
                <tr>
                  <th>SKU</th>
                  <th>Material</th>
                  <th>First short</th>
                  <th>Deficit</th>
                  <th>Reorder qty</th>
                  <th>Supplier</th>
                  <th>Lead time</th>
                </tr>
              </thead>
              <tbody>
                {latest.shortages.map((s) => (
                  <tr key={s.sku} data-testid={`shortage-row-${s.sku}`}>
                    <td className="font-mono">{s.sku}</td>
                    <td>{s.name}</td>
                    <td className="font-mono">{s.first_short_period}</td>
                    <td className="font-mono text-red-600 dark:text-red-400">
                      {s.deficit}
                    </td>
                    <td className="font-mono">{s.recommended_reorder_qty}</td>
                    <td>{s.supplier_name}</td>
                    <td className="font-mono">{s.lead_time_days}d</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
