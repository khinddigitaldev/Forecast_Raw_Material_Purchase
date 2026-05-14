# FORGECAST — Raw Material Forecast System (Infor LN)

## Original Problem Statement
> manufacturing Raw Material Forecast System with source data from Infor LN

## User Choices (verbatim)
- "all modules 1 to 5" — interpreted as full scope across the suggested defaults.

## Architecture
- **Backend**: FastAPI (`/app/backend/server.py`) + MongoDB (motor). All routes under `/api`.
- **Frontend**: React 19 + react-router-dom + shadcn/ui + recharts + next-themes (light/dark).
- **Typography**: IBM Plex Sans (UI) + IBM Plex Mono (all numerics) via Google Fonts.
- **Design**: Swiss/industrial high-contrast (`/app/design_guidelines.json`).
- **Infor LN source**: mocked seed data on first boot + CSV upload endpoint (5 entities).
- **AI**: Claude Sonnet 4.5 via `emergentintegrations` using `EMERGENT_LLM_KEY`.

## User Personas
1. Production planner — needs forward visibility of raw-material requirements.
2. Buyer / procurement — needs reorder suggestions & supplier lead-time view.
3. Plant manager — needs KPI dashboard, shortage alerts, AI summary.

## Core Requirements (static)
- Master data: items, BOM, inventory, demand (actual+plan), suppliers
- Forecast: 4 methods (BOM explosion, moving average, exponential smoothing, AI-augmented blend)
- Output: per-period raw requirements, projected on-hand, shortage detection, reorder suggestion
- AI insights narrative
- CSV upload from Infor LN exports
- Dashboard with KPIs, charts, shortage list
- Light + dark theme toggle

## Implemented (2026-02-14)
- ✅ Backend: 14 endpoints across items, inventory, BOM (with recursive `/bom/tree/{sku}`), demand, suppliers, forecast, ai-insights, upload-csv, dashboard/kpis, seed
- ✅ Seed data: 12 items (3 FG, 2 SA, 7 RM), 17 BOM lines, 12 inventory recs, 24 weeks demand, 7 suppliers
- ✅ Forecast logic with BOM explosion (depth-capped recursion), scrap %, projected on-hand cascade, safety-stock-based shortage detection
- ✅ Claude AI insights with graceful fallback
- ✅ Frontend: 7 routes — Dashboard / Materials / BOM / Demand / Suppliers / Forecast / Import
- ✅ Theme toggle, data-testid coverage, sonner toasts, recharts visuals
- ✅ 100% backend + 100% frontend tests passing (iteration_1.json)

## Updated (2026-02-14 · v1.1)
- ✅ Added **KMI-style net-requirement MRP method** (now the default) matching user's diagram:
  - Step 1: Balanced FG = `Forecast − (On-hand + Incoming)` with supply carry-forward across periods
  - Step 2: BOM explosion uses Balanced FG (not gross demand) to derive parts gross requirement
  - Step 3: Balance-to-Go per part = `Parts gross − (Part on-hand + Part incoming)` with supply carry-forward
- ✅ Default horizon = 3 monthly buckets (Current / M+1 / M+2)
- ✅ Forecast page now shows Balanced FG matrix above the parts table, Balance-to-Go column on parts table, and 4-line inspect chart (Gross / Balance-to-go / Projected on-hand / Safety)
- ✅ 30/30 backend + 100% frontend tests passing (iteration_2.json)

## Backlog
### P1
- Persist forecast accuracy KPI (actual vs forecast retrospective)
- Multi-warehouse inventory (current model only WH-MAIN)
- Auth: add JWT/Google login when moving past demo
- ERP push-back: write recommended POs back to Infor LN via ION API

### P2
- Per-supplier price optimization (multi-source)
- Add index on `forecasts.created_at` for scale
- Migrate FastAPI events to `lifespan` handlers
- Row-limit/size validation on `/upload-csv`
- Split `server.py` into routers before adding more features

### P3
- CSV template downloads on Import page
- Export forecast results to Excel/CSV
- Email alerts for new shortages

## Next Tasks
- Awaiting user feedback. Possible enhancements: revenue-side (subscription tiers per plant), shareable forecast snapshot URLs, supplier scorecards.
