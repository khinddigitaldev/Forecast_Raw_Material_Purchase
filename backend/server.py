"""Manufacturing Raw Material Forecast System - Backend
Source data: Infor LN (mock + CSV upload)
"""
from fastapi import FastAPI, APIRouter, UploadFile, File, HTTPException
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import io
import logging
import math
import uuid
from pathlib import Path
from datetime import datetime, timezone, timedelta
from typing import List, Optional, Dict, Any, Literal
from pydantic import BaseModel, Field, ConfigDict
import pandas as pd

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / ".env")

mongo_url = os.environ["MONGO_URL"]
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ["DB_NAME"]]

app = FastAPI(title="Raw Material Forecast API")
api = APIRouter(prefix="/api")

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("rmf")


# ---------------- Models ----------------
class Item(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    sku: str
    name: str
    item_type: Literal["finished", "raw", "subassembly"] = "raw"
    uom: str = "EA"
    unit_cost: float = 0.0
    safety_stock: float = 0.0
    moq: float = 0.0


class InventoryRecord(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    sku: str
    warehouse: str = "WH-MAIN"
    on_hand: float = 0.0
    on_order: float = 0.0
    updated_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class BOMLine(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    parent_sku: str
    component_sku: str
    qty_per: float
    scrap_pct: float = 0.0


class DemandRecord(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    sku: str
    period: str  # YYYY-Www or YYYY-MM
    qty: float
    type: Literal["actual", "plan"] = "plan"


class Supplier(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    code: str
    name: str
    sku: str
    lead_time_days: int = 14
    price: float = 0.0
    reliability: float = 0.95


class ForecastRequest(BaseModel):
    method: Literal["kmi_balanced", "bom_explosion", "moving_average", "exp_smoothing", "ai_augmented"] = "kmi_balanced"
    horizon: int = 3  # periods
    granularity: Literal["weekly", "monthly"] = "monthly"


# ---------------- Helpers ----------------
def _doc(obj: BaseModel) -> dict:
    return obj.model_dump()


def iso_week(d: datetime) -> str:
    iso = d.isocalendar()
    return f"{iso.year}-W{iso.week:02d}"


def add_periods(start: datetime, n: int, granularity: str) -> List[str]:
    out = []
    cur = start
    for _ in range(n):
        if granularity == "weekly":
            out.append(iso_week(cur))
            cur = cur + timedelta(days=7)
        else:
            out.append(cur.strftime("%Y-%m"))
            # advance ~30 days
            y, m = cur.year, cur.month + 1
            if m > 12:
                m = 1
                y += 1
            cur = cur.replace(year=y, month=m, day=1)
    return out


# ---------------- Seed Data (Infor LN style mock) ----------------
SEED_ITEMS = [
    # Finished goods
    {"sku": "FG-PUMP-A1", "name": "Centrifugal Pump A1", "item_type": "finished", "uom": "EA", "unit_cost": 850.0, "safety_stock": 5, "moq": 1},
    {"sku": "FG-VALVE-B2", "name": "Ball Valve B2", "item_type": "finished", "uom": "EA", "unit_cost": 220.0, "safety_stock": 10, "moq": 1},
    {"sku": "FG-MOTOR-C3", "name": "AC Motor C3 (5kW)", "item_type": "finished", "uom": "EA", "unit_cost": 1250.0, "safety_stock": 3, "moq": 1},
    # Sub-assemblies
    {"sku": "SA-IMPELLER", "name": "Impeller Assembly", "item_type": "subassembly", "uom": "EA", "unit_cost": 180.0, "safety_stock": 20, "moq": 5},
    {"sku": "SA-HOUSING", "name": "Pump Housing", "item_type": "subassembly", "uom": "EA", "unit_cost": 95.0, "safety_stock": 25, "moq": 10},
    # Raw materials
    {"sku": "RM-STEEL-304", "name": "Stainless Steel 304 Sheet", "item_type": "raw", "uom": "KG", "unit_cost": 4.20, "safety_stock": 500, "moq": 200},
    {"sku": "RM-ALU-6061", "name": "Aluminum 6061 Bar", "item_type": "raw", "uom": "KG", "unit_cost": 3.10, "safety_stock": 300, "moq": 100},
    {"sku": "RM-COPPER-W", "name": "Copper Winding Wire", "item_type": "raw", "uom": "KG", "unit_cost": 9.80, "safety_stock": 150, "moq": 50},
    {"sku": "RM-BEARING", "name": "Precision Bearing 6205", "item_type": "raw", "uom": "EA", "unit_cost": 8.50, "safety_stock": 200, "moq": 100},
    {"sku": "RM-RUBBER", "name": "EPDM Rubber Seal", "item_type": "raw", "uom": "EA", "unit_cost": 1.20, "safety_stock": 500, "moq": 250},
    {"sku": "RM-BOLT-M8", "name": "Bolt M8x40 Grade 8.8", "item_type": "raw", "uom": "EA", "unit_cost": 0.30, "safety_stock": 2000, "moq": 1000},
    {"sku": "RM-PAINT", "name": "Industrial Epoxy Paint", "item_type": "raw", "uom": "L", "unit_cost": 12.50, "safety_stock": 80, "moq": 20},
]

SEED_BOM = [
    # Pump A1
    {"parent_sku": "FG-PUMP-A1", "component_sku": "SA-IMPELLER", "qty_per": 1, "scrap_pct": 0.02},
    {"parent_sku": "FG-PUMP-A1", "component_sku": "SA-HOUSING", "qty_per": 1, "scrap_pct": 0.01},
    {"parent_sku": "FG-PUMP-A1", "component_sku": "RM-BEARING", "qty_per": 2, "scrap_pct": 0.05},
    {"parent_sku": "FG-PUMP-A1", "component_sku": "RM-RUBBER", "qty_per": 4, "scrap_pct": 0.10},
    {"parent_sku": "FG-PUMP-A1", "component_sku": "RM-BOLT-M8", "qty_per": 12, "scrap_pct": 0.02},
    {"parent_sku": "FG-PUMP-A1", "component_sku": "RM-PAINT", "qty_per": 0.4, "scrap_pct": 0.15},
    # Sub-assembly explosions
    {"parent_sku": "SA-IMPELLER", "component_sku": "RM-STEEL-304", "qty_per": 2.5, "scrap_pct": 0.08},
    {"parent_sku": "SA-HOUSING", "component_sku": "RM-STEEL-304", "qty_per": 5.0, "scrap_pct": 0.05},
    {"parent_sku": "SA-HOUSING", "component_sku": "RM-PAINT", "qty_per": 0.2, "scrap_pct": 0.10},
    # Valve B2
    {"parent_sku": "FG-VALVE-B2", "component_sku": "RM-STEEL-304", "qty_per": 1.8, "scrap_pct": 0.05},
    {"parent_sku": "FG-VALVE-B2", "component_sku": "RM-RUBBER", "qty_per": 2, "scrap_pct": 0.08},
    {"parent_sku": "FG-VALVE-B2", "component_sku": "RM-BOLT-M8", "qty_per": 6, "scrap_pct": 0.02},
    # Motor C3
    {"parent_sku": "FG-MOTOR-C3", "component_sku": "RM-COPPER-W", "qty_per": 3.2, "scrap_pct": 0.06},
    {"parent_sku": "FG-MOTOR-C3", "component_sku": "RM-STEEL-304", "qty_per": 4.5, "scrap_pct": 0.04},
    {"parent_sku": "FG-MOTOR-C3", "component_sku": "RM-ALU-6061", "qty_per": 2.0, "scrap_pct": 0.05},
    {"parent_sku": "FG-MOTOR-C3", "component_sku": "RM-BEARING", "qty_per": 2, "scrap_pct": 0.03},
    {"parent_sku": "FG-MOTOR-C3", "component_sku": "RM-BOLT-M8", "qty_per": 8, "scrap_pct": 0.02},
]

SEED_INVENTORY = [
    {"sku": "RM-STEEL-304", "on_hand": 1850, "on_order": 500},
    {"sku": "RM-ALU-6061", "on_hand": 240, "on_order": 0},
    {"sku": "RM-COPPER-W", "on_hand": 90, "on_order": 100},
    {"sku": "RM-BEARING", "on_hand": 340, "on_order": 0},
    {"sku": "RM-RUBBER", "on_hand": 1200, "on_order": 0},
    {"sku": "RM-BOLT-M8", "on_hand": 8400, "on_order": 0},
    {"sku": "RM-PAINT", "on_hand": 55, "on_order": 40},
    {"sku": "SA-IMPELLER", "on_hand": 18, "on_order": 0},
    {"sku": "SA-HOUSING", "on_hand": 22, "on_order": 0},
    {"sku": "FG-PUMP-A1", "on_hand": 8, "on_order": 0},
    {"sku": "FG-VALVE-B2", "on_hand": 14, "on_order": 0},
    {"sku": "FG-MOTOR-C3", "on_hand": 4, "on_order": 0},
]

SEED_SUPPLIERS = [
    {"code": "SUP-001", "name": "NordicSteel AB", "sku": "RM-STEEL-304", "lead_time_days": 21, "price": 4.10, "reliability": 0.97},
    {"code": "SUP-002", "name": "AluTrade GmbH", "sku": "RM-ALU-6061", "lead_time_days": 18, "price": 3.05, "reliability": 0.92},
    {"code": "SUP-003", "name": "CopperWire Co.", "sku": "RM-COPPER-W", "lead_time_days": 28, "price": 9.50, "reliability": 0.88},
    {"code": "SUP-004", "name": "BearingWorks Ltd", "sku": "RM-BEARING", "lead_time_days": 14, "price": 8.20, "reliability": 0.95},
    {"code": "SUP-005", "name": "SealPro Industries", "sku": "RM-RUBBER", "lead_time_days": 10, "price": 1.15, "reliability": 0.98},
    {"code": "SUP-006", "name": "FastenAll Corp.", "sku": "RM-BOLT-M8", "lead_time_days": 7, "price": 0.28, "reliability": 0.99},
    {"code": "SUP-007", "name": "ChemCoat BV", "sku": "RM-PAINT", "lead_time_days": 12, "price": 12.10, "reliability": 0.94},
]


def _build_seed_demand() -> List[dict]:
    """Generate 12 weeks of historical + 12 weeks plan demand for finished goods."""
    today = datetime.now(timezone.utc)
    # Start 12 weeks ago
    start = today - timedelta(weeks=12)
    rows = []
    base = {"FG-PUMP-A1": 20, "FG-VALVE-B2": 45, "FG-MOTOR-C3": 12}
    for fg, b in base.items():
        d = start
        for w in range(24):
            iso = d.isocalendar()
            period = f"{iso.year}-W{iso.week:02d}"
            # add some seasonality + noise
            qty = b + int(5 * math.sin(w / 3.0)) + (w % 4)
            rows.append({
                "sku": fg,
                "period": period,
                "qty": max(0, qty),
                "type": "actual" if w < 12 else "plan",
            })
            d = d + timedelta(days=7)
    return rows


# ---------------- Seed Endpoint ----------------
@api.post("/seed")
async def seed_data(force: bool = False):
    existing = await db.items.count_documents({})
    if existing and not force:
        return {"status": "skipped", "message": "Data already seeded", "items": existing}
    # wipe
    for coll in ["items", "bom", "inventory", "demand", "suppliers", "forecasts"]:
        await db[coll].delete_many({})
    await db.items.insert_many([_doc(Item(**i)) for i in SEED_ITEMS])
    await db.bom.insert_many([_doc(BOMLine(**b)) for b in SEED_BOM])
    await db.inventory.insert_many([_doc(InventoryRecord(**inv)) for inv in SEED_INVENTORY])
    await db.demand.insert_many([_doc(DemandRecord(**d)) for d in _build_seed_demand()])
    await db.suppliers.insert_many([_doc(Supplier(**s)) for s in SEED_SUPPLIERS])
    return {
        "status": "ok",
        "items": len(SEED_ITEMS),
        "bom_lines": len(SEED_BOM),
        "inventory": len(SEED_INVENTORY),
        "suppliers": len(SEED_SUPPLIERS),
    }


# ---------------- Master Data ----------------
@api.get("/items", response_model=List[Item])
async def list_items(item_type: Optional[str] = None):
    q = {"item_type": item_type} if item_type else {}
    docs = await db.items.find(q, {"_id": 0}).to_list(1000)
    return docs


@api.post("/items", response_model=Item)
async def create_item(item: Item):
    await db.items.insert_one(_doc(item))
    return item


@api.get("/inventory")
async def list_inventory():
    inv = await db.inventory.find({}, {"_id": 0}).to_list(2000)
    items = {i["sku"]: i for i in await db.items.find({}, {"_id": 0}).to_list(2000)}
    out = []
    for rec in inv:
        meta = items.get(rec["sku"], {})
        out.append({
            **rec,
            "name": meta.get("name", rec["sku"]),
            "uom": meta.get("uom", "EA"),
            "safety_stock": meta.get("safety_stock", 0),
            "unit_cost": meta.get("unit_cost", 0),
            "item_type": meta.get("item_type", "raw"),
        })
    return out


@api.get("/bom")
async def list_bom():
    return await db.bom.find({}, {"_id": 0}).to_list(5000)


@api.get("/bom/tree/{sku}")
async def bom_tree(sku: str):
    bom = await db.bom.find({}, {"_id": 0}).to_list(5000)
    items = {i["sku"]: i for i in await db.items.find({}, {"_id": 0}).to_list(2000)}
    def build(parent: str, depth: int = 0):
        children = [b for b in bom if b["parent_sku"] == parent]
        return [{
            "sku": c["component_sku"],
            "name": items.get(c["component_sku"], {}).get("name", c["component_sku"]),
            "qty_per": c["qty_per"],
            "scrap_pct": c["scrap_pct"],
            "item_type": items.get(c["component_sku"], {}).get("item_type", "raw"),
            "children": build(c["component_sku"], depth + 1) if depth < 5 else [],
        } for c in children]
    return {"sku": sku, "name": items.get(sku, {}).get("name", sku), "children": build(sku)}


@api.get("/demand")
async def list_demand(sku: Optional[str] = None):
    q = {"sku": sku} if sku else {}
    return await db.demand.find(q, {"_id": 0}).sort("period", 1).to_list(10000)


@api.post("/demand", response_model=DemandRecord)
async def add_demand(d: DemandRecord):
    await db.demand.insert_one(_doc(d))
    return d


@api.get("/suppliers")
async def list_suppliers():
    return await db.suppliers.find({}, {"_id": 0}).to_list(2000)


# ---------------- BOM Explosion + Forecasting ----------------
async def _get_bom_index() -> Dict[str, List[dict]]:
    bom = await db.bom.find({}, {"_id": 0}).to_list(5000)
    idx: Dict[str, List[dict]] = {}
    for b in bom:
        idx.setdefault(b["parent_sku"], []).append(b)
    return idx


def explode(bom_idx: Dict[str, List[dict]], parent: str, qty: float, depth: int = 0) -> Dict[str, float]:
    """Return dict of raw/component sku -> total qty required."""
    out: Dict[str, float] = {}
    if depth > 6:
        return out
    for line in bom_idx.get(parent, []):
        eff_qty = qty * line["qty_per"] * (1 + line.get("scrap_pct", 0))
        out[line["component_sku"]] = out.get(line["component_sku"], 0) + eff_qty
        # recurse
        sub = explode(bom_idx, line["component_sku"], eff_qty, depth + 1)
        for k, v in sub.items():
            out[k] = out.get(k, 0) + v
    return out


def moving_average(values: List[float], window: int = 4) -> float:
    if not values:
        return 0.0
    w = min(window, len(values))
    return sum(values[-w:]) / w


def exp_smoothing(values: List[float], alpha: float = 0.4) -> float:
    if not values:
        return 0.0
    s = values[0]
    for v in values[1:]:
        s = alpha * v + (1 - alpha) * s
    return s


@api.post("/forecast")
async def run_forecast(req: ForecastRequest):
    items = {i["sku"]: i for i in await db.items.find({}, {"_id": 0}).to_list(2000)}
    inv = {r["sku"]: r for r in await db.inventory.find({}, {"_id": 0}).to_list(2000)}
    sup = {s["sku"]: s for s in await db.suppliers.find({}, {"_id": 0}).to_list(2000)}
    bom_idx = await _get_bom_index()
    demand = await db.demand.find({}, {"_id": 0}).sort("period", 1).to_list(20000)

    # Build period list
    today = datetime.now(timezone.utc)
    future_periods = add_periods(today, req.horizon, req.granularity)

    # Forecast finished-goods demand per period (gross)
    fg_skus = [s for s, i in items.items() if i["item_type"] == "finished"]
    fg_forecast: Dict[str, Dict[str, float]] = {fg: {} for fg in fg_skus}

    for fg in fg_skus:
        actuals = [d for d in demand if d["sku"] == fg and d["type"] == "actual"]
        plans = [d for d in demand if d["sku"] == fg and d["type"] == "plan"]
        actual_vals = [a["qty"] for a in actuals]
        plan_map = {p["period"]: p["qty"] for p in plans}

        for p in future_periods:
            if req.method in ("kmi_balanced", "bom_explosion"):
                fg_forecast[fg][p] = plan_map.get(p, moving_average(actual_vals))
            elif req.method == "moving_average":
                fg_forecast[fg][p] = moving_average(actual_vals, window=4)
            elif req.method == "exp_smoothing":
                fg_forecast[fg][p] = exp_smoothing(actual_vals, alpha=0.4)
            elif req.method == "ai_augmented":
                base = exp_smoothing(actual_vals, alpha=0.5)
                p_val = plan_map.get(p, base)
                fg_forecast[fg][p] = 0.6 * p_val + 0.4 * base

    # ---- KMI Step 1: Net FG demand against FG on-hand + incoming (carry forward) ----
    balanced_fg: Dict[str, Dict[str, float]] = {fg: {} for fg in fg_skus}
    for fg in fg_skus:
        fg_on_hand = inv.get(fg, {}).get("on_hand", 0)
        fg_on_order = inv.get(fg, {}).get("on_order", 0)
        supply = fg_on_hand + fg_on_order  # supply pool that carries forward
        for p in future_periods:
            need = fg_forecast[fg].get(p, 0)
            if req.method == "kmi_balanced":
                net = max(0, need - supply)
                supply = max(0, supply - need)
            else:
                # Other methods do not net at FG level — explode gross demand
                net = need
            balanced_fg[fg][p] = round(net, 2)

    # ---- KMI Step 2: Explode balanced FG through BOM into parts (gross requirement) ----
    parts_gross: Dict[str, Dict[str, float]] = {}
    for fg, per in balanced_fg.items():
        for period, qty in per.items():
            if qty <= 0:
                continue
            exploded = explode(bom_idx, fg, qty)
            for sku, q in exploded.items():
                parts_gross.setdefault(sku, {}).setdefault(period, 0)
                parts_gross[sku][period] += q

    # Ensure every component sku is present even with zero demand
    component_skus = set(parts_gross.keys())
    for fg in fg_skus:
        for line in bom_idx.get(fg, []):
            component_skus.add(line["component_sku"])

    # ---- KMI Step 3: Net parts against parts on-hand + incoming (carry forward) ----
    rows = []
    shortages = []
    for sku in component_skus:
        item = items.get(sku, {})
        if item.get("item_type") not in ("raw", "subassembly"):
            continue
        on_hand = inv.get(sku, {}).get("on_hand", 0)
        on_order = inv.get(sku, {}).get("on_order", 0)
        safety = item.get("safety_stock", 0)
        supply = on_hand + on_order
        period_rows = []
        shortage_period = None
        total_btg = 0.0
        for p in future_periods:
            gross = round(parts_gross.get(sku, {}).get(p, 0), 2)
            if req.method == "kmi_balanced":
                btg = max(0, gross - supply)
                supply = max(0, supply - gross)
                projected = round(supply, 2)
            else:
                supply = supply - gross
                btg = max(0, -supply + safety) if supply < safety else 0
                projected = round(supply, 2)
            is_short = projected < safety
            if is_short and shortage_period is None:
                shortage_period = p
            total_btg += btg
            period_rows.append({
                "period": p,
                "required": gross,
                "balance_to_go": round(btg, 2),
                "projected_on_hand": projected,
                "below_safety": is_short,
            })
        total_req = round(sum(parts_gross.get(sku, {}).values()), 2)
        supplier = sup.get(sku, {})
        rows.append({
            "sku": sku,
            "name": item.get("name", sku),
            "uom": item.get("uom", "EA"),
            "item_type": item.get("item_type", "raw"),
            "on_hand": on_hand,
            "on_order": on_order,
            "safety_stock": safety,
            "total_required": total_req,
            "balance_to_go_total": round(total_btg, 2),
            "unit_cost": item.get("unit_cost", 0),
            "total_value": round(total_btg * item.get("unit_cost", 0), 2)
                if req.method == "kmi_balanced"
                else round(total_req * item.get("unit_cost", 0), 2),
            "supplier_name": supplier.get("name", "—"),
            "lead_time_days": supplier.get("lead_time_days", 0),
            "periods": period_rows,
            "shortage_period": shortage_period,
        })
        if shortage_period or total_btg > 0:
            reorder_qty = max(item.get("moq", 0), round(total_btg + safety, 0)) if req.method == "kmi_balanced" \
                else max(item.get("moq", 0), round(total_req - on_hand - on_order + safety, 0))
            if reorder_qty > 0:
                shortages.append({
                    "sku": sku,
                    "name": item.get("name", sku),
                    "first_short_period": shortage_period or next((pr["period"] for pr in period_rows if pr["balance_to_go"] > 0), future_periods[0]),
                    "deficit": round(total_btg, 2),
                    "recommended_reorder_qty": reorder_qty,
                    "supplier_name": supplier.get("name", "—"),
                    "lead_time_days": supplier.get("lead_time_days", 0),
                })

    rows.sort(key=lambda r: r["total_value"], reverse=True)

    run_id = str(uuid.uuid4())
    summary = {
        "id": run_id,
        "method": req.method,
        "horizon": req.horizon,
        "granularity": req.granularity,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "periods": future_periods,
        "rows": rows,
        "shortages": shortages,
        "fg_forecast": fg_forecast,
        "balanced_fg": balanced_fg,
    }
    await db.forecasts.insert_one({**summary})
    summary.pop("_id", None)
    return summary


@api.get("/forecast/latest")
async def latest_forecast():
    doc = await db.forecasts.find_one({}, {"_id": 0}, sort=[("created_at", -1)])
    return doc or {}


# ---------------- AI Insights ----------------
class InsightRequest(BaseModel):
    forecast_id: Optional[str] = None


@api.post("/ai-insights")
async def ai_insights(req: InsightRequest):
    if req.forecast_id:
        fc = await db.forecasts.find_one({"id": req.forecast_id}, {"_id": 0})
    else:
        fc = await db.forecasts.find_one({}, {"_id": 0}, sort=[("created_at", -1)])
    if not fc:
        raise HTTPException(404, "No forecast available. Run a forecast first.")

    # Build a compact summary for the LLM
    top_rows = sorted(fc["rows"], key=lambda r: r["total_value"], reverse=True)[:8]
    summary_lines = [
        f"Method: {fc['method']}, Horizon: {fc['horizon']} {fc['granularity']}",
        f"Periods: {', '.join(fc['periods'])}",
        "",
        "Top raw materials by procurement value:",
    ]
    for r in top_rows:
        btg = r.get("balance_to_go_total", r.get("total_required", 0))
        summary_lines.append(
            f"- {r['sku']} ({r['name']}): balance_to_go {btg} {r['uom']} (gross need {r['total_required']}), on-hand {r['on_hand']}, supplier {r['supplier_name']} ({r['lead_time_days']}d), shortage_at={r['shortage_period'] or 'none'}"
        )
    if fc["shortages"]:
        summary_lines.append("\nShortages detected:")
        for s in fc["shortages"][:8]:
            summary_lines.append(
                f"- {s['sku']} first short at {s['first_short_period']}, reorder ~{s['recommended_reorder_qty']} via {s['supplier_name']} ({s['lead_time_days']}d)"
            )
    else:
        summary_lines.append("\nNo shortages detected in horizon.")

    prompt = "\n".join(summary_lines)

    try:
        from emergentintegrations.llm.chat import LlmChat, UserMessage
        chat = LlmChat(
            api_key=os.environ["EMERGENT_LLM_KEY"],
            session_id=f"rmf-insight-{fc.get('id', uuid.uuid4())}",
            system_message=(
                "You are a senior supply chain planner advising a manufacturing operations team. "
                "Given a raw-material forecast summary, produce concise, actionable insights. "
                "Use plain language. Output 4-6 bullet points: 1) headline risk, "
                "2) critical SKUs requiring reorder this week, 3) lead-time concerns, "
                "4) cost optimization opportunities, 5) data quality / assumption caveats. "
                "Do not invent numbers; only use the data given. Keep under 220 words."
            ),
        ).with_model("anthropic", "claude-sonnet-4-5-20250929")
        resp = await chat.send_message(UserMessage(text=prompt))
        return {"insight": resp, "forecast_id": fc.get("id")}
    except Exception as e:
        logger.exception("AI insights failed")
        # Graceful fallback (no key / network issue)
        fallback = "AI insight unavailable. Summary:\n" + prompt
        return {"insight": fallback, "error": str(e), "forecast_id": fc.get("id")}


# ---------------- CSV Upload (Infor LN style) ----------------
@api.post("/upload-csv")
async def upload_csv(kind: str, file: UploadFile = File(...)):
    """kind: items | inventory | bom | demand | suppliers"""
    content = await file.read()
    try:
        df = pd.read_csv(io.BytesIO(content))
    except Exception as e:
        raise HTTPException(400, f"Invalid CSV: {e}")
    records = df.to_dict(orient="records")
    if not records:
        return {"status": "empty", "inserted": 0}

    kind = kind.lower()
    if kind == "items":
        docs = [_doc(Item(**{k: v for k, v in r.items() if pd.notna(v)})) for r in records]
        await db.items.delete_many({"sku": {"$in": [d["sku"] for d in docs]}})
        await db.items.insert_many(docs)
    elif kind == "inventory":
        docs = [_doc(InventoryRecord(**{k: v for k, v in r.items() if pd.notna(v)})) for r in records]
        await db.inventory.delete_many({"sku": {"$in": [d["sku"] for d in docs]}})
        await db.inventory.insert_many(docs)
    elif kind == "bom":
        docs = [_doc(BOMLine(**{k: v for k, v in r.items() if pd.notna(v)})) for r in records]
        await db.bom.insert_many(docs)
    elif kind == "demand":
        docs = [_doc(DemandRecord(**{k: v for k, v in r.items() if pd.notna(v)})) for r in records]
        await db.demand.insert_many(docs)
    elif kind == "suppliers":
        docs = [_doc(Supplier(**{k: v for k, v in r.items() if pd.notna(v)})) for r in records]
        await db.suppliers.delete_many({"code": {"$in": [d["code"] for d in docs]}})
        await db.suppliers.insert_many(docs)
    else:
        raise HTTPException(400, f"Unknown kind: {kind}")
    return {"status": "ok", "kind": kind, "inserted": len(docs)}


# ---------------- Dashboard KPIs ----------------
@api.get("/dashboard/kpis")
async def kpis():
    total_skus = await db.items.count_documents({})
    raw_skus = await db.items.count_documents({"item_type": "raw"})
    fg_skus = await db.items.count_documents({"item_type": "finished"})
    suppliers = await db.suppliers.count_documents({})
    inv_docs = await db.inventory.find({}, {"_id": 0}).to_list(2000)
    items = {i["sku"]: i for i in await db.items.find({}, {"_id": 0}).to_list(2000)}
    inv_value = sum(rec["on_hand"] * items.get(rec["sku"], {}).get("unit_cost", 0) for rec in inv_docs)
    open_pos = sum(1 for rec in inv_docs if rec.get("on_order", 0) > 0)
    # latest forecast
    fc = await db.forecasts.find_one({}, {"_id": 0}, sort=[("created_at", -1)])
    shortages = len(fc["shortages"]) if fc else 0
    forecast_value = sum(r["total_value"] for r in fc["rows"]) if fc else 0
    return {
        "total_skus": total_skus,
        "raw_skus": raw_skus,
        "fg_skus": fg_skus,
        "suppliers": suppliers,
        "inventory_value": round(inv_value, 2),
        "open_pos": open_pos,
        "shortages": shortages,
        "forecast_value": round(forecast_value, 2),
        "has_forecast": fc is not None,
    }


@api.get("/")
async def root():
    return {"name": "Raw Material Forecast API", "status": "ok"}


# ---------------- Wire up ----------------
app.include_router(api)
app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get("CORS_ORIGINS", "*").split(","),
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
async def _autoseed():
    if await db.items.count_documents({}) == 0:
        logger.info("Auto-seeding initial Infor LN mock data...")
        await db.items.insert_many([_doc(Item(**i)) for i in SEED_ITEMS])
        await db.bom.insert_many([_doc(BOMLine(**b)) for b in SEED_BOM])
        await db.inventory.insert_many([_doc(InventoryRecord(**inv)) for inv in SEED_INVENTORY])
        await db.demand.insert_many([_doc(DemandRecord(**d)) for d in _build_seed_demand()])
        await db.suppliers.insert_many([_doc(Supplier(**s)) for s in SEED_SUPPLIERS])


@app.on_event("shutdown")
async def shutdown():
    client.close()
