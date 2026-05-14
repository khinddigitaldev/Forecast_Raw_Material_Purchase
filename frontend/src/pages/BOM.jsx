import React, { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { ChevronDown, ChevronRight, Network } from "lucide-react";

function flatten(nodes, depth, parentPath, expanded, out) {
  for (let i = 0; i < nodes.length; i++) {
    const n = nodes[i];
    const path = parentPath + "/" + n.sku + ":" + i;
    out.push({ ...n, depth, path, hasChildren: n.children && n.children.length > 0 });
    if (expanded[path] && n.children && n.children.length > 0) {
      flatten(n.children, depth + 1, path, expanded, out);
    }
  }
}

export default function BOM() {
  const [fgs, setFgs] = useState([]);
  const [sku, setSku] = useState("");
  const [tree, setTree] = useState(null);
  const [expanded, setExpanded] = useState({});

  useEffect(() => {
    api.get("/items", { params: { item_type: "finished" } }).then((r) => {
      setFgs(r.data);
      if (r.data[0]) setSku(r.data[0].sku);
    });
  }, []);

  useEffect(() => {
    if (!sku) return;
    api.get(`/bom/tree/${sku}`).then((r) => {
      setTree(r.data);
      const exp = {};
      (r.data.children || []).forEach((c, i) => {
        exp["/root/" + c.sku + ":" + i] = true;
      });
      setExpanded(exp);
    });
  }, [sku]);

  const rows = [];
  if (tree) flatten(tree.children || [], 1, "/root", expanded, rows);

  const toggle = (path) =>
    setExpanded((e) => ({ ...e, [path]: !e[path] }));

  return (
    <div className="space-y-5" data-testid="bom-root">
      <Card className="rounded-sm shadow-none border-border">
        <CardHeader className="border-b border-border py-4 flex flex-row items-center justify-between space-y-0">
          <CardTitle className="text-sm font-medium uppercase tracking-wider font-mono text-muted-foreground flex items-center gap-2">
            <Network size={14} /> BOM explorer
          </CardTitle>
          <Select value={sku} onValueChange={setSku}>
            <SelectTrigger className="w-64 rounded-sm font-mono" data-testid="bom-select">
              <SelectValue placeholder="Pick a finished good" />
            </SelectTrigger>
            <SelectContent>
              {fgs.map((f) => (
                <SelectItem key={f.sku} value={f.sku} className="font-mono">
                  {f.sku} — {f.name}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </CardHeader>
        <CardContent className="p-4">
          {tree ? (
            <div>
              <div className="px-2 py-1.5 font-mono text-sm font-medium border-b border-border mb-2">
                {tree.sku} — {tree.name}
              </div>
              {rows.map((node) => (
                <div
                  key={node.path}
                  className="flex items-center gap-2 py-1.5 px-2 hover:bg-muted/60 rounded-sm cursor-pointer"
                  style={{ paddingLeft: 8 + node.depth * 18 }}
                  onClick={() => node.hasChildren && toggle(node.path)}
                  data-testid={`bom-node-${node.sku}`}
                >
                  {node.hasChildren ? (
                    expanded[node.path] ? <ChevronDown size={14} /> : <ChevronRight size={14} />
                  ) : (
                    <span className="w-3.5 inline-block" />
                  )}
                  <span className="font-mono text-sm">{node.sku}</span>
                  <span className="text-sm text-muted-foreground">— {node.name}</span>
                  <span className="ml-auto font-mono text-xs text-muted-foreground">
                    × {node.qty_per}
                    {node.scrap_pct ? ` (+${(node.scrap_pct * 100).toFixed(0)}% scrap)` : ""}
                  </span>
                </div>
              ))}
            </div>
          ) : (
            <div className="text-sm text-muted-foreground">No BOM selected.</div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
