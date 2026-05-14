# FORGECAST — Manufacturing Raw Material Forecast System

A full-stack manufacturing MRP / raw-material forecast tool that consumes Infor LN-style data (mocked seed + CSV upload) and produces forward requirements, shortage alerts and AI-powered planner insights.

## Stack
- **Backend**: FastAPI · MongoDB (motor) · `emergentintegrations` for Claude Sonnet 4.5
- **Frontend**: React 19 · react-router-dom · shadcn/ui · recharts · next-themes (light + dark) · IBM Plex Sans / Mono

## Forecast methods
| Method | Logic |
| --- | --- |
| `kmi_balanced` (default) | Net-requirement MRP — Step 1 nets FG demand against on-hand + incoming with supply carry-forward, Step 2 explodes the balanced FG through the BOM, Step 3 nets parts gross against parts on-hand + incoming to produce a per-period **Balance to Go** quantity. |
| `bom_explosion` | Plan-driven gross BOM explosion. |
| `moving_average` | 4-period moving average of historical actuals. |
| `exp_smoothing` | Exponential smoothing (α = 0.4). |
| `ai_augmented` | 60 % plan / 40 % smoothed actual blend. |

## Modules
- **Dashboard** — KPI tiles (SKU counts, inventory value, shortages, open POs), demand-vs-plan chart, top-material value chart, shortage alert table.
- **Materials & Inventory** — searchable master with status (OK / LOW / BELOW SAFETY).
- **Bill of Materials** — recursive BOM tree per finished good (sub-assemblies → raw).
- **Production Plan** — add demand entries (actual / plan), 20-period pivot matrix.
- **Suppliers** — vendors, lead time, price, reliability.
- **Forecast** — method/horizon/granularity controls, Balanced FG table, parts table with Balance-to-Go, per-SKU inspect chart, AI insights panel.
- **Infor LN Import** — CSV upload for items / inventory / BOM / demand / suppliers.

## Project layout
```
backend/         FastAPI app, models, forecast engine, AI integration
frontend/        React app (CRA), shadcn/ui components, recharts dashboards
memory/PRD.md    Product requirements, backlog, change log
design_guidelines.json
```

## Run locally

### Backend
```bash
cd backend
pip install -r requirements.txt
# Create .env with: MONGO_URL, DB_NAME, CORS_ORIGINS, EMERGENT_LLM_KEY
uvicorn server:app --reload --host 0.0.0.0 --port 8001
```
The backend auto-seeds 12 SKUs, 17 BOM lines, 12 inventory records, 24 weeks of demand and 7 suppliers on first start.

### Frontend
```bash
cd frontend
yarn
# .env: REACT_APP_BACKEND_URL=http://localhost:8001
yarn start
```

## Key API endpoints (all prefixed with `/api`)
- `GET  /dashboard/kpis`
- `GET  /items`, `POST /items`
- `GET  /inventory`
- `GET  /bom`, `GET /bom/tree/{sku}`
- `GET  /demand`, `POST /demand`
- `GET  /suppliers`
- `POST /forecast`              — body `{ method, horizon, granularity }`
- `GET  /forecast/latest`
- `POST /ai-insights`           — Claude-generated narrative for the latest forecast
- `POST /upload-csv?kind=...`   — kind ∈ items | inventory | bom | demand | suppliers
- `POST /seed?force=true`

## Notes
- Infor LN integration is currently **mocked** via seed data + CSV upload. A live ION / API connection is a planned next step (see `memory/PRD.md`).
- The Universal LLM key (`EMERGENT_LLM_KEY`) is read from `backend/.env`. It is NOT committed to this repo — provision your own before running.

---

Built on the [Emergent](https://emergent.sh) platform.
