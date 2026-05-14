import React, { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";

export default function Suppliers() {
  const [rows, setRows] = useState([]);
  useEffect(() => { api.get("/suppliers").then((r) => setRows(r.data)); }, []);

  return (
    <div className="space-y-5" data-testid="suppliers-root">
      <Card className="rounded-sm shadow-none border-border">
        <CardHeader className="border-b border-border py-4">
          <CardTitle className="text-sm font-medium uppercase tracking-wider font-mono text-muted-foreground">
            Suppliers · {rows.length}
          </CardTitle>
        </CardHeader>
        <CardContent className="p-0 overflow-x-auto">
          <table className="tbl">
            <thead>
              <tr>
                <th>Code</th>
                <th>Vendor</th>
                <th>Supplies SKU</th>
                <th className="text-right">Lead time</th>
                <th className="text-right">Unit $</th>
                <th className="text-right">Reliability</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((s) => (
                <tr key={s.code} data-testid={`supplier-row-${s.code}`}>
                  <td className="font-mono">{s.code}</td>
                  <td>{s.name}</td>
                  <td className="font-mono">{s.sku}</td>
                  <td className="font-mono text-right">{s.lead_time_days}d</td>
                  <td className="font-mono text-right">${s.price.toFixed(2)}</td>
                  <td className="font-mono text-right">
                    <span
                      className={
                        s.reliability >= 0.95
                          ? "text-emerald-600 dark:text-emerald-400"
                          : s.reliability >= 0.9
                          ? "text-amber-600 dark:text-amber-400"
                          : "text-red-600 dark:text-red-400"
                      }
                    >
                      {(s.reliability * 100).toFixed(1)}%
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </CardContent>
      </Card>
    </div>
  );
}
