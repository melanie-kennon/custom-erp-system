"""Tests for Blue Ridge Supply Co. — Custom ERP / Business Suite demo.
Run with:  python3 -m pytest test_app.py -v   or   python3 test_app.py
"""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import app as app_module  # noqa: E402

TEST_DB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "test_erp.db")


@pytest.fixture()
def client():
    app_module.DATABASE = TEST_DB
    if os.path.exists(TEST_DB):
        os.remove(TEST_DB)
    app_module.app.config["TESTING"] = True
    with app_module.app.app_context():
        app_module.init_db()
    with app_module.app.test_client() as c:
        yield c
    if os.path.exists(TEST_DB):
        os.remove(TEST_DB)


def login(client):
    return client.post("/login",
                       data={"email": "demo@erp.com", "password": "demo123"},
                       follow_redirects=True)


def test_login_page_loads(client):
    r = client.get("/login")
    assert r.status_code == 200
    assert b"Blue Ridge Supply Co." in r.data
    assert b"demo@erp.com" in r.data


def test_wrong_login_fails(client):
    r = client.post("/login",
                    data={"email": "demo@erp.com", "password": "wrong"},
                    follow_redirects=True)
    assert b"Wrong email or password" in r.data


def test_demo_login_works(client):
    r = login(client)
    assert r.status_code == 200
    assert b"Dashboard" in r.data


def test_dashboard_requires_login(client):
    r = client.get("/dashboard", follow_redirects=False)
    assert r.status_code == 302
    assert "/login" in r.headers["Location"]


def test_dashboard_shows_totals(client):
    login(client)
    r = client.get("/dashboard")
    assert r.status_code == 200
    assert b"$626.76" in r.data  # total sales revenue
    assert b"$2,086.25" in r.data  # inventory value
    assert b"$379.85" in r.data  # outstanding invoice balance
    assert b"Cordless Drill" in r.data  # low-stock item on dashboard


def test_inventory_lists_products_and_flags_low_stock(client):
    login(client)
    r = client.get("/inventory")
    assert r.status_code == 200
    for name in [b"Claw Hammer", b"Cordless Drill", b"Cast Iron Skillet",
                 b"Insulated Water Bottle", b"Bird Feeder"]:
        assert name in r.data
    assert b"Low stock" in r.data
    assert b"$2,086.25" in r.data


def test_customers_page_lists_sample_customers(client):
    login(client)
    r = client.get("/customers")
    assert r.status_code == 200
    assert b"Grace Harper" in r.data
    assert b"(336) 555-0111" in r.data
    assert b"Tom Adams" in r.data


def test_add_customer_works(client):
    login(client)
    r = client.post("/customers",
                    data={"name": "Nina Cole", "email": "nina.cole@example.com",
                          "phone": "(336) 555-0199", "address": "1 Test Way, Eden, NC"},
                    follow_redirects=True)
    assert r.status_code == 200
    assert b"Nina Cole" in r.data
    assert b"(336) 555-0199" in r.data


def test_record_sale_decrements_stock(client):
    login(client)
    # Claw Hammer starts at 22 in stock after the sample sales.
    before = client.get("/inventory")
    assert b"Claw Hammer" in before.data
    r = client.post("/sales/new",
                    data={"customer_id": "1", "sale_date": "2026-12-07",
                          "product_1": "1", "qty_1": "2",
                          "product_2": "", "qty_2": "0",
                          "product_3": "", "qty_3": "0"},
                    follow_redirects=True)
    assert r.status_code == 200
    assert b"Sale recorded" in r.data
    with app_module.app.app_context():
        app_module.DATABASE = TEST_DB
        row = app_module.get_db().execute(
            "SELECT stock FROM products WHERE id = 1").fetchone()
        assert row["stock"] == 20  # 22 - 2


def test_sale_refuses_more_than_stock(client):
    login(client)
    # Insulated Water Bottle has only 3 in stock.
    r = client.post("/sales/new",
                    data={"customer_id": "1", "sale_date": "2026-12-07",
                          "product_1": "12", "qty_1": "99",
                          "product_2": "", "qty_2": "0",
                          "product_3": "", "qty_3": "0"},
                    follow_redirects=True)
    assert b"Not enough stock" in r.data


def test_create_invoice_works(client):
    login(client)
    r = client.post("/invoices/new",
                    data={"customer_id": "2", "invoice_date": "2026-12-07",
                          "due_date": "2026-12-21",
                          "product_1": "3", "qty_1": "2",
                          "product_2": "", "qty_2": "0",
                          "product_3": "", "qty_3": "0"},
                    follow_redirects=True)
    assert r.status_code == 200
    assert b"Invoice created" in r.data
    assert b"$19.98" in r.data  # 2 x Work Gloves at $9.99
    assert b"Unpaid" in r.data


def test_mark_invoice_paid_works(client):
    login(client)
    # Invoice 3 starts Unpaid ($89.97).
    r = client.post("/invoices/3/pay", follow_redirects=True)
    assert r.status_code == 200
    assert b"marked Paid" in r.data
    assert b"Demo \xe2\x80\x94 no payment taken" in r.data
    page = client.get("/invoices")
    assert b"$289.88" in page.data  # outstanding was $379.85, now $379.85 - $89.97


def test_reports_page_shows_revenue_totals(client):
    login(client)
    r = client.get("/reports")
    assert r.status_code == 200
    assert b"$626.76" in r.data  # total sales revenue
    assert b"$561.78" in r.data  # total invoiced
    assert b"$181.93" in r.data  # paid
    assert b"$379.85" in r.data  # outstanding
    assert b"$2,086.25" in r.data  # inventory value
    assert b"Hardware" in r.data
    assert b"$237.92" in r.data  # Hardware category revenue


def test_adjust_stock_works(client):
    login(client)
    r = client.post("/inventory/6/adjust", data={"adjustment": "5"},
                    follow_redirects=True)
    assert r.status_code == 200
    assert b"now 9" in r.data  # Bird Feeder was 4, +5 = 9


def test_logout_returns_to_login(client):
    login(client)
    r = client.get("/logout", follow_redirects=True)
    assert b"Log in" in r.data


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-v"]))
