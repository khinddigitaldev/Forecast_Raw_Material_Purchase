import React from "react";
import { NavLink, useLocation } from "react-router-dom";
import {
  LayoutDashboard,
  Boxes,
  Network,
  CalendarRange,
  Truck,
  LineChart,
  Upload,
  Sun,
  Moon,
  Factory,
} from "lucide-react";
import { useTheme } from "next-themes";
import { Button } from "@/components/ui/button";

const NAV = [
  { to: "/", label: "Dashboard", icon: LayoutDashboard, end: true },
  { to: "/materials", label: "Materials & Inventory", icon: Boxes },
  { to: "/bom", label: "Bill of Materials", icon: Network },
  { to: "/demand", label: "Production Plan", icon: CalendarRange },
  { to: "/suppliers", label: "Suppliers", icon: Truck },
  { to: "/forecast", label: "Forecast", icon: LineChart },
  { to: "/import", label: "Infor LN Import", icon: Upload },
];

export default function AppShell({ children }) {
  const { theme, setTheme } = useTheme();
  const loc = useLocation();
  const current = NAV.find((n) => (n.end ? loc.pathname === n.to : loc.pathname.startsWith(n.to)));

  return (
    <div className="min-h-screen flex bg-background text-foreground">
      <aside
        className="hidden md:flex w-64 shrink-0 border-r border-border flex-col"
        data-testid="sidebar"
      >
        <div className="h-16 px-5 flex items-center gap-2 border-b border-border">
          <div className="h-8 w-8 bg-foreground text-background flex items-center justify-center rounded-sm">
            <Factory size={18} strokeWidth={2.5} />
          </div>
          <div className="leading-tight">
            <div className="text-sm font-semibold tracking-tight">FORGECAST</div>
            <div className="text-[10px] uppercase tracking-widest text-muted-foreground font-mono">
              Infor LN · MRP
            </div>
          </div>
        </div>
        <nav className="flex-1 py-4 px-3 space-y-1">
          {NAV.map((n) => (
            <NavLink
              key={n.to}
              to={n.to}
              end={n.end}
              data-testid={`nav-${n.label.toLowerCase().replace(/\s+/g, "-")}`}
              className={({ isActive }) =>
                `flex items-center gap-3 px-3 py-2 rounded-sm text-sm transition-colors ${
                  isActive
                    ? "bg-foreground text-background font-medium"
                    : "text-muted-foreground hover:bg-muted hover:text-foreground"
                }`
              }
            >
              <n.icon size={16} />
              <span>{n.label}</span>
            </NavLink>
          ))}
        </nav>
        <div className="p-3 border-t border-border text-[10px] uppercase tracking-widest font-mono text-muted-foreground">
          v1.0 · Plant#01
        </div>
      </aside>

      <main className="flex-1 min-w-0 flex flex-col">
        <header className="h-16 border-b border-border flex items-center justify-between px-5 md:px-8">
          <div>
            <div className="text-[10px] uppercase tracking-widest text-muted-foreground font-mono">
              {current?.label || "Module"}
            </div>
            <h1 className="text-lg md:text-xl font-semibold tracking-tight" data-testid="page-title">
              {current?.label || "FORGECAST"}
            </h1>
          </div>
          <div className="flex items-center gap-2">
            <div className="hidden md:flex items-center gap-2 px-3 py-1.5 border border-border rounded-sm">
              <span className="dot bg-emerald-500" />
              <span className="text-xs font-mono uppercase tracking-wider text-muted-foreground">
                LN · synced
              </span>
            </div>
            <Button
              variant="outline"
              size="icon"
              data-testid="theme-toggle"
              onClick={() => setTheme(theme === "dark" ? "light" : "dark")}
              className="rounded-sm"
            >
              {theme === "dark" ? <Sun size={16} /> : <Moon size={16} />}
            </Button>
          </div>
        </header>
        <div className="flex-1 p-5 md:p-8 fade-up">{children}</div>
      </main>
    </div>
  );
}
