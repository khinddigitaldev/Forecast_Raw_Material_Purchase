import React, { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { toast } from "sonner";
import { Plus } from "lucide-react";

export default function Demand() {
  const [rows, setRows] = useState([]);
  const [fgs, setFgs] = useState([]);
  const [form, setForm] = useState({ sku: "", period: "", qty: 0, type: "plan" });

  const load = async () => {
    const [d, items] = await Promise.all([
      api.get("/demand").then((r) => r.data),
      api.get("/items", { params: { item_type: "finished" } }).then((r) => r.data),
    ]);
    setRows(d);
    setFgs(items);
    if (items[0] && !form.sku) setForm((f) => ({ ...f, sku: items[0].sku }));
  };

  useEffect(() => { load(); }, []); // eslint-disable-line

  const submit = async (e) => {
    e.preventDefault();
    if (!form.sku || !form.period || !form.qty) {
      toast.error("All fields required");
      return;
    }
    await api.post("/demand", { ...form, qty: Number(form.qty) });
    toast.success("Demand added");
    setForm({ ...form, period: "", qty: 0 });
    load();
  };

  // pivot table: rows by sku, columns by period (last 20 periods)
  const periods = Array.from(new Set(rows.map((r) => r.period))).sort().slice(-20);
  const skus = Array.from(new Set(rows.map((r) => r.sku)));
  const cell = (sku, period) => {
    const found = rows.find((r) => r.sku === sku && r.period === period);
    return found ? found : null;
  };

  return (
    <div className="space-y-5" data-testid="demand-root">
      <Card className="rounded-sm shadow-none border-border">
        <CardHeader className="border-b border-border py-4">
          <CardTitle className="text-sm font-medium uppercase tracking-wider font-mono text-muted-foreground">
            Add production plan / demand entry
          </CardTitle>
        </CardHeader>
        <CardContent className="p-5">
          <form onSubmit={submit} className="grid grid-cols-1 md:grid-cols-5 gap-3 items-end">
            <div>
              <label className="text-[10px] uppercase tracking-widest font-mono text-muted-foreground">SKU</label>
              <Select value={form.sku} onValueChange={(v) => setForm({ ...form, sku: v })}>
                <SelectTrigger className="rounded-sm font-mono mt-1" data-testid="demand-sku">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  {fgs.map((f) => (
                    <SelectItem key={f.sku} value={f.sku} className="font-mono">
                      {f.sku}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
            <div>
              <label className="text-[10px] uppercase tracking-widest font-mono text-muted-foreground">Period</label>
              <Input
                placeholder="2026-W10 or 2026-03"
                className="rounded-sm font-mono mt-1"
                value={form.period}
                onChange={(e) => setForm({ ...form, period: e.target.value })}
                data-testid="demand-period"
              />
            </div>
            <div>
              <label className="text-[10px] uppercase tracking-widest font-mono text-muted-foreground">Qty</label>
              <Input
                type="number"
                className="rounded-sm font-mono mt-1"
                value={form.qty}
                onChange={(e) => setForm({ ...form, qty: e.target.value })}
                data-testid="demand-qty"
              />
            </div>
            <div>
              <label className="text-[10px] uppercase tracking-widest font-mono text-muted-foreground">Type</label>
              <Select value={form.type} onValueChange={(v) => setForm({ ...form, type: v })}>
                <SelectTrigger className="rounded-sm font-mono mt-1" data-testid="demand-type">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="actual">Actual</SelectItem>
                  <SelectItem value="plan">Plan</SelectItem>
                </SelectContent>
              </Select>
            </div>
            <Button type="submit" className="rounded-sm" data-testid="demand-submit">
              <Plus size={14} className="mr-1" /> Add entry
            </Button>
          </form>
        </CardContent>
      </Card>

      <Card className="rounded-sm shadow-none border-border">
        <CardHeader className="border-b border-border py-4">
          <CardTitle className="text-sm font-medium uppercase tracking-wider font-mono text-muted-foreground">
            Demand matrix · last 20 periods
          </CardTitle>
        </CardHeader>
        <CardContent className="p-0 overflow-x-auto">
          <table className="tbl">
            <thead>
              <tr>
                <th className="sticky left-0 bg-muted/40">SKU</th>
                {periods.map((p) => (
                  <th key={p} className="text-right whitespace-nowrap font-mono">{p}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {skus.map((s) => (
                <tr key={s} data-testid={`demand-row-${s}`}>
                  <td className="font-mono font-medium sticky left-0 bg-background">{s}</td>
                  {periods.map((p) => {
                    const c = cell(s, p);
                    return (
                      <td key={p} className="text-right font-mono">
                        {c ? (
                          <span className={c.type === "plan" ? "text-blue-600 dark:text-blue-400" : ""}>
                            {c.qty}
                          </span>
                        ) : (
                          <span className="text-muted-foreground">—</span>
                        )}
                      </td>
                    );
                  })}
                </tr>
              ))}
            </tbody>
          </table>
          <div className="px-4 py-3 text-[10px] font-mono uppercase tracking-widest text-muted-foreground border-t border-border">
            Blue = plan · Black = actual
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
