"""Backend tests for Raw Material Forecast API."""
import os
import io
import pytest
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "").rstrip("/")
if not BASE_URL:
    # fallback to frontend env file
    try:
        with open("/app/frontend/.env") as f:
            for line in f:
                if line.startswith("REACT_APP_BACKEND_URL"):
                    BASE_URL = line.split("=", 1)[1].strip().rstrip("/")
    except Exception:
        pass

API = f"{BASE_URL}/api"


@pytest.fixture(scope="session")
def client():
    s = requests.Session()
    s.headers.update({"Content-Type": "application/json"})
    return s


# ---- Seed (ensure data) ----
def test_root(client):
    r = client.get(f"{API}/")
    assert r.status_code == 200


def test_seed_force(client):
    r = client.post(f"{API}/seed?force=true", timeout=30)
    assert r.status_code == 200
    data = r.json()
    assert data.get("status") in ("ok", "skipped")


# ---- Dashboard ----
def test_dashboard_kpis(client):
    r = client.get(f"{API}/dashboard/kpis")
    assert r.status_code == 200
    d = r.json()
    for k in ["total_skus", "raw_skus", "fg_skus", "suppliers", "inventory_value", "open_pos", "shortages"]:
        assert k in d
    assert d["total_skus"] >= 12
    assert d["fg_skus"] == 3
    assert d["suppliers"] == 7


# ---- Master data ----
def test_items_list(client):
    r = client.get(f"{API}/items")
    assert r.status_code == 200
    items = r.json()
    assert len(items) >= 12
    skus = {i["sku"] for i in items}
    assert "FG-PUMP-A1" in skus
    assert "RM-STEEL-304" in skus


def test_items_finished_filter(client):
    r = client.get(f"{API}/items", params={"item_type": "finished"})
    assert r.status_code == 200
    fg = r.json()
    assert len(fg) == 3
    assert all(i["item_type"] == "finished" for i in fg)


def test_inventory_enriched(client):
    r = client.get(f"{API}/inventory")
    assert r.status_code == 200
    inv = r.json()
    assert len(inv) >= 12
    rec = inv[0]
    for k in ["sku", "name", "uom", "safety_stock", "unit_cost", "on_hand"]:
        assert k in rec


def test_bom_list(client):
    r = client.get(f"{API}/bom")
    assert r.status_code == 200
    assert len(r.json()) >= 17


def test_bom_tree_recursive(client):
    r = client.get(f"{API}/bom/tree/FG-PUMP-A1")
    assert r.status_code == 200
    tree = r.json()
    assert tree["sku"] == "FG-PUMP-A1"
    child_skus = [c["sku"] for c in tree["children"]]
    assert "SA-IMPELLER" in child_skus
    assert "SA-HOUSING" in child_skus
    # Verify recursion: SA-IMPELLER must have RM-STEEL-304 child
    impeller = next(c for c in tree["children"] if c["sku"] == "SA-IMPELLER")
    sub_skus = [c["sku"] for c in impeller["children"]]
    assert "RM-STEEL-304" in sub_skus


def test_demand_list(client):
    r = client.get(f"{API}/demand")
    assert r.status_code == 200
    demand = r.json()
    # 3 finished goods * 24 weeks = 72
    assert len(demand) >= 72
    actuals = [d for d in demand if d["type"] == "actual"]
    plans = [d for d in demand if d["type"] == "plan"]
    assert len(actuals) >= 36
    assert len(plans) >= 36


def test_demand_create(client):
    payload = {"sku": "FG-PUMP-A1", "period": "2099-W01", "qty": 99, "type": "plan"}
    r = client.post(f"{API}/demand", json=payload)
    assert r.status_code == 200
    body = r.json()
    assert body["sku"] == payload["sku"]
    assert body["qty"] == 99
    # verify persistence
    r2 = client.get(f"{API}/demand", params={"sku": "FG-PUMP-A1"})
    periods = [d["period"] for d in r2.json()]
    assert "2099-W01" in periods


def test_suppliers(client):
    r = client.get(f"{API}/suppliers")
    assert r.status_code == 200
    s = r.json()
    assert len(s) == 7


# ---- Forecast ----
@pytest.mark.parametrize("method", ["bom_explosion", "moving_average", "exp_smoothing", "ai_augmented"])
def test_forecast_methods(client, method):
    r = client.post(f"{API}/forecast", json={"method": method, "horizon": 12, "granularity": "weekly"}, timeout=30)
    assert r.status_code == 200, r.text
    d = r.json()
    for k in ["rows", "shortages", "periods", "fg_forecast", "method"]:
        assert k in d
    assert d["method"] == method
    assert len(d["periods"]) == 12
    assert len(d["rows"]) > 0
    # rows should have per-period requirements
    assert "periods" in d["rows"][0]
    assert len(d["rows"][0]["periods"]) == 12


def test_forecast_latest(client):
    # ensure at least one exists
    client.post(f"{API}/forecast", json={"method": "bom_explosion", "horizon": 12, "granularity": "weekly"}, timeout=30)
    r = client.get(f"{API}/forecast/latest")
    assert r.status_code == 200
    d = r.json()
    assert "rows" in d
    assert "method" in d


# ---- AI Insights ----
def test_ai_insights(client):
    # ensure forecast exists
    client.post(f"{API}/forecast", json={"method": "bom_explosion", "horizon": 12, "granularity": "weekly"}, timeout=30)
    r = client.post(f"{API}/ai-insights", json={}, timeout=90)
    assert r.status_code == 200
    d = r.json()
    assert "insight" in d
    assert isinstance(d["insight"], str)
    assert len(d["insight"]) > 20


# ---- CSV upload ----
def test_upload_csv_items(client):
    csv = "sku,name,item_type,uom,unit_cost,safety_stock,moq\nTEST-RM-001,Test Raw 1,raw,KG,1.5,100,50\n"
    files = {"file": ("items.csv", io.BytesIO(csv.encode()), "text/csv")}
    # don't send Content-Type for multipart
    r = requests.post(f"{API}/upload-csv?kind=items", files=files)
    assert r.status_code == 200, r.text
    assert r.json()["inserted"] == 1
    # verify
    items = client.get(f"{API}/items").json()
    assert any(i["sku"] == "TEST-RM-001" for i in items)
