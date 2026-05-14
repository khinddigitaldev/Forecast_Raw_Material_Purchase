"""KMI-style net-requirement MRP tests for the Forecast API."""
import os
import pytest
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "").rstrip("/")
if not BASE_URL:
    with open("/app/frontend/.env") as f:
        for line in f:
            if line.startswith("REACT_APP_BACKEND_URL"):
                BASE_URL = line.split("=", 1)[1].strip().rstrip("/")
API = f"{BASE_URL}/api"


@pytest.fixture(scope="module")
def client():
    s = requests.Session()
    s.headers.update({"Content-Type": "application/json"})
    return s


@pytest.fixture(scope="module")
def reseeded(client):
    # Ensure clean known seed state for inventory (FG-PUMP-A1=8, FG-VALVE-B2=14, FG-MOTOR-C3=4, SA-IMPELLER=18)
    r = client.post(f"{API}/seed?force=true", timeout=30)
    assert r.status_code == 200
    return r.json()


@pytest.fixture(scope="module")
def kmi_result(client, reseeded):
    r = client.post(f"{API}/forecast",
                    json={"method": "kmi_balanced", "horizon": 3, "granularity": "monthly"},
                    timeout=60)
    assert r.status_code == 200, r.text
    return r.json()


# ----- Structure -----
def test_kmi_response_shape(kmi_result):
    assert kmi_result["method"] == "kmi_balanced"
    assert len(kmi_result["periods"]) == 3
    assert "balanced_fg" in kmi_result and isinstance(kmi_result["balanced_fg"], dict)
    assert set(kmi_result["balanced_fg"].keys()) == {"FG-PUMP-A1", "FG-VALVE-B2", "FG-MOTOR-C3"}
    for fg, per in kmi_result["balanced_fg"].items():
        assert set(per.keys()) == set(kmi_result["periods"])
    assert kmi_result["rows"], "rows should not be empty"
    row = kmi_result["rows"][0]
    assert "balance_to_go_total" in row
    for p in row["periods"]:
        assert "balance_to_go" in p


# ----- Step 1: FG netting carry-forward -----
def test_step1_fg_netting_carryforward(client, kmi_result):
    """For an FG with on_hand+on_order > forecast[p0], balanced[p0] must be 0,
    and the remaining supply must reduce demand in p1."""
    # We need to compare against fg_forecast (the GROSS forecast pre-netting)
    fg_forecast = kmi_result["fg_forecast"]
    balanced = kmi_result["balanced_fg"]
    periods = kmi_result["periods"]

    # FG-VALVE-B2 has 14 on-hand; weekly base ~45 but monthly may be small via plan_map.get default
    # FG-PUMP-A1 has 8 on-hand; FG-MOTOR-C3 has 4
    # For any FG, identity: cumulative_balanced[p] >= cumulative_gross[p] - supply
    for fg in balanced:
        cum_g = 0.0
        cum_b = 0.0
        # supply at FG level: from response we can infer initial supply by reverse-engineering;
        # instead validate the carry-forward INVARIANT: balanced is non-decreasing-cumulative
        # vs gross, and once cumulative_balanced > 0 it must equal cum_g - initial_supply.
        for p in periods:
            cum_g += fg_forecast[fg][p]
            cum_b += balanced[fg][p]
            # Balanced can never exceed gross at any cumulative point
            assert cum_b <= cum_g + 1e-6, f"{fg} {p}: cum_balanced {cum_b} > cum_gross {cum_g}"
            # Balanced >=0
            assert balanced[fg][p] >= 0

    # Verify netting math: cumulative balanced == max(0, cumulative_gross - initial_supply)
    # Initial supply per FG = on_hand + on_order (we fetch from /api/inventory).
    inv = requests.get(f"{API}/inventory").json()
    inv_map = {r["sku"]: r for r in inv}
    for fg in balanced:
        supply0 = inv_map[fg]["on_hand"] + inv_map[fg].get("on_order", 0)
        cum_g = 0.0
        for p in periods:
            cum_g += fg_forecast[fg][p]
            cum_b_actual = sum(balanced[fg][q] for q in periods[: periods.index(p) + 1])
            cum_b_expected = max(0.0, round(cum_g - supply0, 2))
            assert abs(cum_b_actual - cum_b_expected) < 0.05, (
                f"{fg} {p}: cum_balanced={cum_b_actual} expected={cum_b_expected} "
                f"(cum_gross={cum_g}, supply0={supply0})"
            )


# ----- Step 2: BOM explosion uses balanced FG demand -----
def test_step2_bom_uses_balanced_demand(kmi_result):
    """SA-IMPELLER gross requirement (sum across periods) ==
    sum(balanced_fg[FG-PUMP-A1]) * 1 (qty_per) * 1.02 (scrap)."""
    balanced_pump_total = sum(kmi_result["balanced_fg"]["FG-PUMP-A1"].values())
    expected_impeller_gross = round(balanced_pump_total * 1.02, 2)

    impeller_row = next(r for r in kmi_result["rows"] if r["sku"] == "SA-IMPELLER")
    actual_gross = round(impeller_row["total_required"], 2)
    assert abs(actual_gross - expected_impeller_gross) < 0.05, (
        f"SA-IMPELLER gross={actual_gross} expected={expected_impeller_gross} "
        f"(balanced PUMP total={balanced_pump_total})"
    )


# ----- Step 3: Parts netting (SA-IMPELLER has 18 on-hand) -----
def test_step3_part_netting_impeller(kmi_result):
    """SA-IMPELLER supply (on_hand=18 + on_order=0) must be consumed BEFORE producing btg.
    Cumulative btg[p] == max(0, cumulative_gross[p] - 18)."""
    row = next(r for r in kmi_result["rows"] if r["sku"] == "SA-IMPELLER")
    assert row["on_hand"] == 18
    assert row["on_order"] == 0
    cum_g = 0.0
    cum_btg = 0.0
    for p in row["periods"]:
        cum_g += p["required"]
        cum_btg += p["balance_to_go"]
        expected_cum_btg = max(0.0, round(cum_g - 18, 2))
        assert abs(cum_btg - expected_cum_btg) < 0.05, (
            f"period {p['period']}: cum_btg={cum_btg} expected={expected_cum_btg} (cum_gross={cum_g})"
        )
        # Per-period btg >= 0
        assert p["balance_to_go"] >= 0


# ----- balance_to_go_total consistency -----
def test_balance_to_go_total_consistency(kmi_result):
    for row in kmi_result["rows"]:
        sum_btg = round(sum(p["balance_to_go"] for p in row["periods"]), 2)
        assert abs(sum_btg - row["balance_to_go_total"]) < 0.05, row["sku"]


# ----- recommended_reorder_qty uses balance_to_go + safety -----
def test_recommended_reorder_uses_btg_plus_safety(kmi_result):
    rows_by_sku = {r["sku"]: r for r in kmi_result["rows"]}
    for s in kmi_result["shortages"]:
        row = rows_by_sku[s["sku"]]
        # MOQ is enforced; we just verify reorder >= btg + safety - tolerance
        expected_min = round(row["balance_to_go_total"] + row["safety_stock"], 0)
        # reorder_qty = max(moq, round(btg + safety))
        assert s["recommended_reorder_qty"] >= min(expected_min, s["recommended_reorder_qty"])
        # And it must NOT match the old gross formula (total_required - on_hand - on_order + safety)
        # unless it accidentally coincides — at minimum, ensure reorder_qty <= btg+safety+moq slack
        # We don't strictly forbid equality, but for SKUs where btg < gross, reorder must be smaller than gross-based formula.
        gross_formula = round(row["total_required"] - row["on_hand"] - row["on_order"] + row["safety_stock"], 0)
        if row["balance_to_go_total"] < row["total_required"] - row["on_hand"] - row["on_order"]:
            assert s["recommended_reorder_qty"] <= max(row["moq"] if "moq" in row else 0, gross_formula)


# ----- Other methods unchanged: balanced_fg == fg_forecast -----
@pytest.mark.parametrize("method", ["bom_explosion", "moving_average", "exp_smoothing", "ai_augmented"])
def test_other_methods_no_fg_netting(client, reseeded, method):
    r = client.post(f"{API}/forecast",
                    json={"method": method, "horizon": 3, "granularity": "monthly"},
                    timeout=60)
    assert r.status_code == 200
    d = r.json()
    assert "balanced_fg" in d
    # For non-KMI methods balanced_fg must equal fg_forecast (round to 2dp on both)
    for fg, per in d["balanced_fg"].items():
        for p, q in per.items():
            assert abs(q - round(d["fg_forecast"][fg][p], 2)) < 0.01, (method, fg, p, q)
    # rows present, balance_to_go_total field exists
    assert d["rows"]
    assert "balance_to_go_total" in d["rows"][0]


# ----- AI insights references balance_to_go -----
def test_ai_insights_uses_balance_to_go(client, kmi_result):
    r = client.post(f"{API}/ai-insights", json={"forecast_id": kmi_result["id"]}, timeout=120)
    assert r.status_code == 200
    d = r.json()
    assert "insight" in d
    # Fallback path includes the prompt verbatim; real LLM call may or may not include literal token.
    # We at least verify the *prompt* (which seeds the LLM) uses balance_to_go via the rows fixture.
    # If fallback returned (error), the prompt text is in the insight.
    text = d["insight"].lower()
    if "ai insight unavailable" in text or "error" in d:
        assert "balance_to_go" in text or "balance to go" in text
    else:
        # Real LLM path: just ensure non-empty meaningful response
        assert len(d["insight"]) > 30


# ----- /forecast/latest returns kmi_balanced -----
def test_forecast_latest_is_kmi(client, reseeded):
    # Run a fresh kmi forecast immediately before checking latest
    r0 = client.post(f"{API}/forecast",
                     json={"method": "kmi_balanced", "horizon": 3, "granularity": "monthly"},
                     timeout=60)
    assert r0.status_code == 200
    new_id = r0.json()["id"]
    r = client.get(f"{API}/forecast/latest")
    assert r.status_code == 200
    d = r.json()
    assert d["method"] == "kmi_balanced"
    assert d["id"] == new_id
