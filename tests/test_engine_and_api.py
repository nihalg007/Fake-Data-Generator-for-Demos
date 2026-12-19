"""Comprehensive verification suite for the synthetic data engine, exporters, DB reset, and Mock REST API."""

from __future__ import annotations

import io
import json
import re
import time
import zipfile
from datetime import date

from fastapi.testclient import TestClient
from openpyxl import load_workbook

from app.engine import generate_dataset
from app.exporters import export_csv, export_json, export_sql, export_xlsx
from app.main import app
from app.presets import get_presets


def test_deterministic_seeding_is_exact():
    preset = get_presets()["ecommerce"]
    data_a, _ = generate_dataset(preset)
    data_b, _ = generate_dataset(preset)
    assert data_a == data_b

    changed = preset.model_copy(deep=True)
    changed.seed = 999
    data_c, _ = generate_dataset(changed)
    assert data_a["customers"][0]["customer_id"] != data_c["customers"][0]["customer_id"]


def test_correlations_localization_and_zero_pii():
    preset = get_presets()["ecommerce"]
    data, stats = generate_dataset(preset)

    assert stats["locale"] == "en_IN"
    assert stats["safe_email_domains"] is True

    # Customers: correlated name <-> email & safe RFC 2606 domain & +91 phone
    for cust in data["customers"]:
        fn_slug = re.sub(r"[^a-z0-9]+", "", cust["first_name"].lower())
        ln_slug = re.sub(r"[^a-z0-9]+", "", cust["last_name"].lower())
        assert fn_slug in cust["email"]
        assert ln_slug in cust["email"]
        assert cust["email"].endswith((".example", ".test"))
        assert cust["phone"].startswith("+91 ")
        assert cust["full_name"] == f"{cust['first_name']} {cust['last_name']}"
        assert len(cust["postal_code"]) == 6

    # Orders: ship_date > order_date when not Cancelled, NULL when Cancelled
    cust_ids = {c["customer_id"] for c in data["customers"]}
    for order in data["orders"]:
        assert order["customer_id"] in cust_ids
        assert order["currency"] == "INR"
        assert re.match(r"^ORD-2026-\d{5}$", order["order_code"])
        if order["status"] == "Cancelled":
            assert order["ship_date"] is None
        else:
            assert order["ship_date"] is not None
            assert date.fromisoformat(order["ship_date"]) > date.fromisoformat(order["order_date"])

    # Order Items: referential integrity & derived line_total formula
    order_ids = {o["order_id"] for o in data["orders"]}
    product_ids = {p["product_id"] for p in data["products"]}
    for item in data["order_items"]:
        assert item["order_id"] in order_ids
        assert item["product_id"] in product_ids
        expected = round(item["quantity"] * item["unit_price"], 2)
        assert abs(item["line_total"] - expected) < 0.01


def test_weighted_distribution_approximates_targets():
    preset = get_presets()["ecommerce"].model_copy(deep=True)
    orders_tbl = next(t for t in preset.tables if t.name == "orders")
    orders_tbl.row_count = 3000
    data, _ = generate_dataset(preset)

    counts = {}
    for row in data["orders"]:
        counts[row["status"]] = counts.get(row["status"], 0) + 1
    total = len(data["orders"])
    assert 0.65 <= counts["Completed"] / total <= 0.75
    assert 0.15 <= counts["Pending"] / total <= 0.25
    assert 0.06 <= counts["Cancelled"] / total <= 0.14


def test_edge_cases_and_100k_scale_performance():
    preset = get_presets()["fintech"].model_copy(deep=True)
    data, _ = generate_dataset(preset)
    txns = data["transactions"]
    # Preset defines 300 base rows + 4 edge case rows
    assert len(txns) == 304

    # Benchmark 100,000 rows single table
    bench = get_presets()["ecommerce"].model_copy(deep=True)
    bench.tables = [bench.tables[0]]
    bench.tables[0].row_count = 100000
    t0 = time.perf_counter()
    bdata, bstats = generate_dataset(bench)
    elapsed = time.perf_counter() - t0
    assert len(bdata["customers"]) == 100000
    assert elapsed < 10.0, f"100k generation took too long: {elapsed:.2f}s"
    assert bstats["rows_per_sec"] > 10000


def test_exporters_csv_json_sql_xlsx():
    preset = get_presets()["ecommerce"]
    data, _ = generate_dataset(preset)

    # Single CSV
    raw_csv, media, fname = export_csv(data, "customers")
    assert fname == "customers.csv" and "text/csv" in media
    assert b"customer_id" in raw_csv

    # Multi-table ZIP CSV
    raw_zip, zmedia, _ = export_csv(data, None)
    assert zmedia == "application/zip"
    with zipfile.ZipFile(io.BytesIO(raw_zip)) as zf:
        assert set(zf.namelist()) == {"customers.csv", "products.csv", "orders.csv", "order_items.csv"}

    # JSON
    raw_json, _, _ = export_json(preset, data, None)
    parsed = json.loads(raw_json.decode("utf-8"))
    assert parsed["meta"]["seed"] == preset.seed
    assert len(parsed["data"]["customers"]) == 50

    # SQL dialects
    for dialect in ("postgresql", "mysql", "sqlite"):
        raw_sql, _, sname = export_sql(preset, data, dialect=dialect, include_create_table=True)
        sql_text = raw_sql.decode("utf-8")
        assert dialect in sname
        assert "CREATE TABLE" in sql_text
        assert "FOREIGN KEY" in sql_text
        assert "INSERT INTO" in sql_text

    # Excel (.xlsx)
    raw_xlsx, xmedia, xname = export_xlsx(preset, data, None)
    assert xname.endswith(".xlsx") and "spreadsheetml" in xmedia
    wb = load_workbook(io.BytesIO(raw_xlsx))
    assert "Metadata" in wb.sheetnames
    assert "customers" in wb.sheetnames
    assert wb["customers"].max_row == 51  # header + 50 rows


def test_api_endpoints_mock_crud_and_one_click_reset():
    with TestClient(app) as client:
        assert client.get("/api/health").status_code == 200
        assert len(client.get("/api/locales").json()) == 5
        presets = client.get("/api/presets").json()
        assert "ecommerce" in presets

        # Static index loads cleanly
        idx = client.get("/")
        assert idx.status_code == 200
        assert "Fake Data Generator" in idx.text

        # Generate preview endpoint
        gen_res = client.post(
            "/api/generate",
            json={"dataset": presets["ecommerce"]["schema"], "preview_limit": 10},
        )
        assert gen_res.status_code == 200
        assert len(gen_res.json()["tables"]["customers"]) == 10

        # Built-in DB should be seeded; test live mock REST CRUD
        list_res = client.get("/api/mock/products?page=1&limit=5")
        assert list_res.status_code == 200
        initial_total = list_res.json()["total"]
        assert initial_total == 20

        # Create a product during a "live demo"
        new_prod = {
            "product_id": 9999,
            "sku": "SKU-DMO-9999",
            "product_name": "Live Demo Widget",
            "category": "Electronics",
            "unit_price": 1999.0,
            "stock_qty": 15,
            "in_stock": True,
        }
        create_res = client.post("/api/mock/products", json=new_prod)
        assert create_res.status_code == 201
        assert client.get("/api/mock/products/9999").status_code == 200

        # Update it
        upd_res = client.put("/api/mock/products/9999", json={"stock_qty": 99})
        assert upd_res.status_code == 200
        assert upd_res.json()["stock_qty"] == 99

        # One-click reset restores exact initial deterministic state
        reset_res = client.post("/api/db/reset")
        assert reset_res.status_code == 200
        assert client.get("/api/mock/products/9999").status_code == 404
        assert client.get("/api/mock/products?page=1&limit=5").json()["total"] == initial_total

        # Expanded customer GET returns related child orders
        first_cust = client.get("/api/mock/customers?page=1&limit=1").json()["data"][0]
        exp_res = client.get(f"/api/mock/customers/{first_cust['customer_id']}?expand=true")
        assert exp_res.status_code == 200
        assert "_relations" in exp_res.json()
