import React from "react";
import "@/App.css";
import { BrowserRouter, Routes, Route } from "react-router-dom";
import { ThemeProvider } from "next-themes";
import { Toaster } from "sonner";
import AppShell from "@/components/AppShell";
import Dashboard from "@/pages/Dashboard";
import Materials from "@/pages/Materials";
import BOM from "@/pages/BOM";
import Demand from "@/pages/Demand";
import Suppliers from "@/pages/Suppliers";
import Forecast from "@/pages/Forecast";
import ImportLN from "@/pages/ImportLN";

function App() {
  return (
    <ThemeProvider attribute="class" defaultTheme="light" enableSystem={false}>
      <BrowserRouter>
        <AppShell>
          <Routes>
            <Route path="/" element={<Dashboard />} />
            <Route path="/materials" element={<Materials />} />
            <Route path="/bom" element={<BOM />} />
            <Route path="/demand" element={<Demand />} />
            <Route path="/suppliers" element={<Suppliers />} />
            <Route path="/forecast" element={<Forecast />} />
            <Route path="/import" element={<ImportLN />} />
          </Routes>
        </AppShell>
        <Toaster
          position="top-right"
          toastOptions={{
            style: {
              fontFamily: "IBM Plex Mono",
              fontSize: 12,
              borderRadius: 2,
            },
          }}
        />
      </BrowserRouter>
    </ThemeProvider>
  );
}

export default App;
