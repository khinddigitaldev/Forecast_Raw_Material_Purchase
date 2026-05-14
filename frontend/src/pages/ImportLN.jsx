import React, { useState } from "react";
import { api } from "@/lib/api";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { toast } from "sonner";
import { Upload, FileText } from "lucide-react";

const KINDS = [
  { v: "items", label: "Items / Material master", cols: "sku,name,item_type,uom,unit_cost,safety_stock,moq" },
  { v: "inventory", label: "Inventory snapshot", cols: "sku,warehouse,on_hand,on_order" },
  { v: "bom", label: "BOM lines", cols: "parent_sku,component_sku,qty_per,scrap_pct" },
  { v: "demand", label: "Demand / production plan", cols: "sku,period,qty,type" },
  { v: "suppliers", label: "Suppliers", cols: "code,name,sku,lead_time_days,price,reliability" },
];

export default function ImportLN() {
  const [kind, setKind] = useState("items");
  const [file, setFile] = useState(null);
  const [busy, setBusy] = useState(false);

  const meta = KINDS.find((k) => k.v === kind);

  const upload = async () => {
    if (!file) return toast.error("Pick a CSV file first");
    setBusy(true);
    try {
      const fd = new FormData();
      fd.append("file", file);
      const r = await api.post(`/upload-csv?kind=${kind}`, fd, {
        headers: { "Content-Type": "multipart/form-data" },
      });
      toast.success(`Imported ${r.data.inserted} ${kind} records`);
      setFile(null);
    } catch (e) {
      toast.error(e.response?.data?.detail || "Upload failed");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-5 max-w-3xl" data-testid="import-root">
      <Card className="rounded-sm shadow-none border-border">
        <CardHeader className="border-b border-border py-4">
          <CardTitle className="text-sm font-medium uppercase tracking-wider font-mono text-muted-foreground flex items-center gap-2">
            <Upload size={14} /> Infor LN CSV import
          </CardTitle>
        </CardHeader>
        <CardContent className="p-6 space-y-4">
          <p className="text-sm text-muted-foreground">
            Export data from Infor LN as CSV and import here. The system supports five entity
            types; each requires specific columns.
          </p>

          <div>
            <label className="text-[10px] uppercase tracking-widest font-mono text-muted-foreground">Entity</label>
            <Select value={kind} onValueChange={setKind}>
              <SelectTrigger className="rounded-sm font-mono mt-1" data-testid="import-kind">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {KINDS.map((k) => (
                  <SelectItem key={k.v} value={k.v}>{k.label}</SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>

          <div className="border border-border rounded-sm p-4 bg-muted/40">
            <div className="text-[10px] uppercase tracking-widest font-mono text-muted-foreground mb-1">
              Required columns
            </div>
            <code className="text-xs font-mono">{meta.cols}</code>
          </div>

          <div>
            <label className="text-[10px] uppercase tracking-widest font-mono text-muted-foreground">CSV file</label>
            <div className="mt-2 border-2 border-dashed border-border rounded-sm p-6 text-center">
              <input
                type="file"
                accept=".csv"
                onChange={(e) => setFile(e.target.files?.[0] || null)}
                className="hidden"
                id="csv-file"
                data-testid="import-file"
              />
              <label htmlFor="csv-file" className="cursor-pointer inline-flex flex-col items-center gap-2">
                <FileText size={28} className="text-muted-foreground" />
                <span className="text-sm font-mono">
                  {file ? file.name : "Click to choose CSV"}
                </span>
              </label>
            </div>
          </div>

          <Button onClick={upload} disabled={busy || !file} className="rounded-sm" data-testid="import-submit">
            {busy ? "Uploading..." : "Import to MongoDB"}
          </Button>
        </CardContent>
      </Card>
    </div>
  );
}
