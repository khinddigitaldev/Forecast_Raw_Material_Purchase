import React, { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Search } from "lucide-react";

export default function Materials() {
  const [rows, setRows] = useState([]);
  const [q, setQ] = useState("");

  useEffect(() => {
    api.get("/inventory").then((r) => setRows(r.data));
  }, []);

  const filtered = rows.filter((r) =>
    (r.sku + " " + r.name).toLowerCase().includes(q.toLowerCase())
  );

  const statusFor = (r) => {
    if (r.on_hand < r.safety_stock) return { label: "BELOW SAFETY", tone: "text-red-600 dark:text-red-400", dot: "bg-red-500" };
    if (r.on_hand < r.safety_stock * 1.5) return { label: "LOW", tone: "text-amber-600 dark:text-amber-400", dot: "bg-amber-500" };
    return { label: "OK", tone: "text-emerald-600 dark:text-emerald-400", dot: "bg-emerald-500" };
  };

  return (
    <div className="space-y-5" data-testid="materials-root">
      <Card className="rounded-sm shadow-none border-border">
        <CardHeader className="border-b border-border py-4 flex flex-row items-center justify-between space-y-0">
          <CardTitle className="text-sm font-medium uppercase tracking-wider font-mono text-muted-foreground">
            Material master · {filtered.length} items
          </CardTitle>
          <div className="relative">
            <Search size={14} className="absolute left-2 top-1/2 -translate-y-1/2 text-muted-foreground" />
            <Input
              value={q}
              onChange={(e) => setQ(e.target.value)}
              placeholder="Search SKU or name"
              className="pl-8 h-9 w-64 rounded-sm font-mono text-sm"
              data-testid="materials-search"
            />
          </div>
        </CardHeader>
        <CardContent className="p-0 overflow-x-auto">
          <table className="tbl">
            <thead>
              <tr>
                <th>SKU</th>
                <th>Name</th>
                <th>Type</th>
                <th className="text-right">On hand</th>
                <th className="text-right">On order</th>
                <th className="text-right">Safety</th>
                <th className="text-right">UoM</th>
                <th className="text-right">Unit $</th>
                <th>Status</th>
              </tr>
            </thead>
            <tbody>
              {filtered.map((r) => {
                const s = statusFor(r);
                return (
                  <tr key={r.sku} data-testid={`material-row-${r.sku}`}>
                    <td className="font-mono font-medium">{r.sku}</td>
                    <td>{r.name}</td>
                    <td>
                      <span className="font-mono text-[10px] uppercase tracking-wider px-1.5 py-0.5 border border-border rounded-sm">
                        {r.item_type}
                      </span>
                    </td>
                    <td className="font-mono text-right">{r.on_hand.toLocaleString()}</td>
                    <td className="font-mono text-right text-muted-foreground">{r.on_order}</td>
                    <td className="font-mono text-right text-muted-foreground">{r.safety_stock}</td>
                    <td className="font-mono text-right">{r.uom}</td>
                    <td className="font-mono text-right">${r.unit_cost.toFixed(2)}</td>
                    <td>
                      <span className="inline-flex items-center gap-2">
                        <span className={`dot ${s.dot}`} />
                        <span className={`text-xs font-mono ${s.tone}`}>{s.label}</span>
                      </span>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </CardContent>
      </Card>
    </div>
  );
}
