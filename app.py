"""
Blue Ridge Supply Co. — Custom ERP / Business Suite (DEMO)
Flask + Python + SQLite only. Inventory, customers, sales, invoicing
and reports in one small-business system.

This is a DEMO. The business, all customers, products, sales and
invoices are fictional sample data only. There are no real payments:
marking an invoice paid only updates the record — "Demo — no payment
taken" — and there are no card fields anywhere.
"""
import os
import sqlite3
from datetime import date
from functools import wraps

from flask import (Flask, flash, g, redirect, render_template, request,
                   session, url_for)
from werkzeug.security import check_password_hash, generate_password_hash

app = Flask(__name__)
app.secret_key = "erp-demo-secret-key-change-me"
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATABASE = os.path.join(BASE_DIR, "erp.db")

DEMO_EMAIL = "demo@erp.com"
DEMO_PASSWORD = "demo123"
BUSINESS_NAME = "Blue Ridge Supply Co."

# ---------------------------------------------------------------- database
def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DATABASE)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(exc=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    db = get_db()
    db.executescript("""
        DROP TABLE IF EXISTS invoice_items;
        DROP TABLE IF EXISTS invoices;
        DROP TABLE IF EXISTS sale_items;
        DROP TABLE IF EXISTS sales;
        DROP TABLE IF EXISTS products;
        DROP TABLE IF EXISTS customers;
        DROP TABLE IF EXISTS users;

        CREATE TABLE users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            role TEXT NOT NULL
        );
        CREATE TABLE customers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT,
            phone TEXT,
            address TEXT
        );
        CREATE TABLE products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            sku TEXT UNIQUE NOT NULL,
            name TEXT NOT NULL,
            category TEXT NOT NULL,
            stock INTEGER NOT NULL DEFAULT 0,
            reorder_level INTEGER NOT NULL DEFAULT 0,
            cost REAL NOT NULL,
            price REAL NOT NULL
        );
        CREATE TABLE sales (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            customer_id INTEGER,
            sale_date TEXT NOT NULL,
            total REAL NOT NULL,
            FOREIGN KEY (customer_id) REFERENCES customers (id)
        );
        CREATE TABLE sale_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            sale_id INTEGER,
            product_id INTEGER,
            qty INTEGER NOT NULL,
            unit_price REAL NOT NULL,
            FOREIGN KEY (sale_id) REFERENCES sales (id),
            FOREIGN KEY (product_id) REFERENCES products (id)
        );
        CREATE TABLE invoices (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            customer_id INTEGER,
            sale_id INTEGER,
            invoice_date TEXT NOT NULL,
            due_date TEXT NOT NULL,
            status TEXT NOT NULL,
            total REAL NOT NULL,
            FOREIGN KEY (customer_id) REFERENCES customers (id),
            FOREIGN KEY (sale_id) REFERENCES sales (id)
        );
        CREATE TABLE invoice_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            invoice_id INTEGER,
            product_id INTEGER,
            qty INTEGER NOT NULL,
            unit_price REAL NOT NULL,
            FOREIGN KEY (invoice_id) REFERENCES invoices (id),
            FOREIGN KEY (product_id) REFERENCES products (id)
        );
    """)

    # --- fictional seed data (all names / numbers are made up) ---
    pw = generate_password_hash(DEMO_PASSWORD)
    db.execute(
        "INSERT INTO users (name, email, password, role) VALUES (?, ?, ?, ?)",
        ("Demo Admin", DEMO_EMAIL, pw, "Admin"))

    # phone numbers are fictional, in the (336) 555-xxxx range
    customers = [
        ("Grace Harper", "grace.harper@example.com", "(336) 555-0111", "14 Oak Lane, Eden, NC"),
        ("Daniel Brooks", "daniel.brooks@example.com", "(336) 555-0112", "82 Maple St, Eden, NC"),
        ("Priya Patel", "priya.patel@example.com", "(336) 555-0113", "5 Birch Ct, Eden, NC"),
        ("Marcus Lee", "marcus.lee@example.com", "(336) 555-0114", "301 Pine Ave, Eden, NC"),
        ("Sofia Carter", "sofia.carter@example.com", "(336) 555-0115", "77 Cedar Rd, Eden, NC"),
        ("Ethan Reed", "ethan.reed@example.com", "(336) 555-0116", "19 Willow Dr, Eden, NC"),
        ("Maya Johnson", "maya.johnson@example.com", "(336) 555-0117", "240 Elm St, Eden, NC"),
        ("Tom Adams", "tom.adams@example.com", "(336) 555-0118", "8 Spruce Way, Eden, NC"),
    ]
    db.executemany(
        "INSERT INTO customers (name, email, phone, address) VALUES (?, ?, ?, ?)",
        customers)

    # (sku, name, category, stock, reorder_level, cost, price)
    # Stock below is the starting stock BEFORE the sample sales are applied.
    products = [
        ("HRD-001", "Claw Hammer", "Hardware", 24, 10, 9.50, 18.99),
        ("HRD-002", "Cordless Drill", "Hardware", 8, 10, 42.00, 79.99),
        ("HRD-003", "Work Gloves", "Hardware", 40, 15, 4.25, 9.99),
        ("GAR-001", "Garden Hose 50ft", "Home & Garden", 15, 8, 14.00, 29.99),
        ("GAR-002", "Potting Soil 40lb", "Home & Garden", 30, 12, 6.50, 12.99),
        ("GAR-003", "Bird Feeder", "Home & Garden", 5, 8, 11.00, 24.99),
        ("KIT-001", "Cast Iron Skillet", "Kitchen", 18, 6, 16.00, 34.99),
        ("KIT-002", "Chef's Knife Set", "Kitchen", 10, 5, 22.00, 49.99),
        ("KIT-003", "Mixing Bowl Set", "Kitchen", 22, 10, 8.00, 19.99),
        ("OUT-001", "Camping Lantern", "Outdoor", 12, 6, 13.50, 27.99),
        ("OUT-002", "Folding Camp Chair", "Outdoor", 20, 8, 15.00, 32.99),
        ("OUT-003", "Insulated Water Bottle", "Outdoor", 6, 10, 7.25, 15.99),
    ]
    db.executemany(
        "INSERT INTO products (sku, name, category, stock, reorder_level, cost, price) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)", products)
    price_by_id = {i + 1: p[6] for i, p in enumerate(products)}

    # (customer_id, sale_date, [(product_id, qty), ...])
    sales = [
        (1, "2026-11-03", [(1, 2), (2, 1)]),
        (3, "2026-11-10", [(5, 3), (6, 1)]),
        (2, "2026-11-18", [(8, 1), (9, 2)]),
        (5, "2026-11-25", [(11, 2), (10, 2)]),
        (4, "2026-12-01", [(2, 1), (3, 4)]),
        (7, "2026-12-05", [(7, 1), (12, 3), (4, 1)]),
    ]
    sale_ids = []
    for customer_id, sale_date, items in sales:
        total = round(sum(price_by_id[pid] * qty for pid, qty in items), 2)
        cur = db.execute(
            "INSERT INTO sales (customer_id, sale_date, total) VALUES (?, ?, ?)",
            (customer_id, sale_date, total))
        sale_id = cur.lastrowid
        sale_ids.append(sale_id)
        for pid, qty in items:
            db.execute(
                "INSERT INTO sale_items (sale_id, product_id, qty, unit_price) "
                "VALUES (?, ?, ?, ?)",
                (sale_id, pid, qty, price_by_id[pid]))
            # a sale decrements stock
            db.execute("UPDATE products SET stock = stock - ? WHERE id = ?",
                       (qty, pid))

    # (customer_id, sale_id or None, invoice_date, due_date, status, items)
    # Invoice totals are the line items added up, so they match the sales
    # they come from. Invoice 6 is a standalone invoice (no sale).
    invoices = [
        (1, sale_ids[0], "2026-11-03", "2026-11-18", "Paid", [(1, 2), (2, 1)]),
        (3, sale_ids[1], "2026-11-10", "2026-11-25", "Paid", [(5, 3), (6, 1)]),
        (2, sale_ids[2], "2026-11-18", "2026-12-20", "Unpaid", [(8, 1), (9, 2)]),
        (5, sale_ids[3], "2026-11-25", "2026-12-22", "Unpaid", [(11, 2), (10, 2)]),
        (4, sale_ids[4], "2026-12-01", "2026-11-30", "Overdue", [(2, 1), (3, 4)]),
        (8, None, "2026-12-03", "2026-11-28", "Overdue", [(10, 1), (3, 2)]),
    ]
    for customer_id, sale_id, inv_date, due_date, status, items in invoices:
        total = round(sum(price_by_id[pid] * qty for pid, qty in items), 2)
        cur = db.execute(
            "INSERT INTO invoices (customer_id, sale_id, invoice_date, due_date, "
            "status, total) VALUES (?, ?, ?, ?, ?, ?)",
            (customer_id, sale_id, inv_date, due_date, status, total))
        inv_id = cur.lastrowid
        for pid, qty in items:
            db.execute(
                "INSERT INTO invoice_items (invoice_id, product_id, qty, unit_price) "
                "VALUES (?, ?, ?, ?)",
                (inv_id, pid, qty, price_by_id[pid]))
    db.commit()


def ensure_db():
    if not os.path.exists(DATABASE):
        with app.app_context():
            init_db()


# ---------------------------------------------------------------- auth
def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped


@app.route("/")
def index():
    if "user_id" in session:
        return redirect(url_for("dashboard"))
    return redirect(url_for("login"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = get_db().execute(
            "SELECT * FROM users WHERE email = ?", (email,)).fetchone()
        if user and check_password_hash(user["password"], password):
            session["user_id"] = user["id"]
            session["user_name"] = user["name"]
            session["user_role"] = user["role"]
            return redirect(url_for("dashboard"))
        flash("Wrong email or password. Try the demo login below.")
    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


# ---------------------------------------------------------------- helpers
def money(value):
    return "${:,.2f}".format(value or 0)


app.jinja_env.filters["money"] = money


def inventory_value(db):
    row = db.execute("SELECT SUM(stock * cost) AS v FROM products").fetchone()
    return round(row["v"] or 0, 2)


def total_revenue(db):
    row = db.execute("SELECT SUM(total) AS v FROM sales").fetchone()
    return round(row["v"] or 0, 2)


def outstanding_balance(db):
    row = db.execute(
        "SELECT SUM(total) AS v FROM invoices WHERE status != 'Paid'").fetchone()
    return round(row["v"] or 0, 2)


def form_lines(form, prefix="product"):
    """Read up to 3 product/qty lines from a form. Returns [(product_id, qty)]."""
    lines = []
    for i in (1, 2, 3):
        pid = (form.get(f"{prefix}_{i}") or "").strip()
        qty = (form.get(f"qty_{i}") or "").strip()
        if pid and qty:
            try:
                lines.append((int(pid), int(qty)))
            except ValueError:
                pass
    return lines


# ---------------------------------------------------------------- dashboard
@app.route("/dashboard")
@login_required
def dashboard():
    db = get_db()
    customers_n = db.execute("SELECT COUNT(*) c FROM customers").fetchone()["c"]
    products_n = db.execute("SELECT COUNT(*) c FROM products").fetchone()["c"]
    sales_n = db.execute("SELECT COUNT(*) c FROM sales").fetchone()["c"]
    invoices_n = db.execute("SELECT COUNT(*) c FROM invoices").fetchone()["c"]
    open_inv = db.execute(
        "SELECT COUNT(*) c FROM invoices WHERE status != 'Paid'").fetchone()["c"]
    revenue = total_revenue(db)
    inv_value = inventory_value(db)
    outstanding = outstanding_balance(db)
    low_stock = db.execute(
        "SELECT * FROM products WHERE stock <= reorder_level ORDER BY stock").fetchall()
    recent_sales = db.execute(
        "SELECT s.*, c.name AS customer_name FROM sales s "
        "LEFT JOIN customers c ON c.id = s.customer_id "
        "ORDER BY s.sale_date DESC LIMIT 5").fetchall()
    overdue = db.execute(
        "SELECT i.*, c.name AS customer_name FROM invoices i "
        "LEFT JOIN customers c ON c.id = i.customer_id "
        "WHERE i.status = 'Overdue' ORDER BY i.due_date").fetchall()
    # Chart data: sales by month and sales by category.
    by_month = db.execute(
        "SELECT substr(sale_date, 1, 7) AS month, SUM(total) AS total "
        "FROM sales GROUP BY month ORDER BY month").fetchall()
    by_category = db.execute(
        "SELECT p.category AS category, SUM(si.qty * si.unit_price) AS total "
        "FROM sale_items si JOIN products p ON p.id = si.product_id "
        "GROUP BY p.category ORDER BY total DESC").fetchall()
    stats = {
        "customers": customers_n, "products": products_n, "sales": sales_n,
        "invoices": invoices_n, "open_invoices": open_inv, "revenue": revenue,
        "inventory_value": inv_value, "outstanding": outstanding,
        "low_stock_count": len(low_stock),
    }
    return render_template("dashboard.html", stats=stats, low_stock=low_stock,
                           recent_sales=recent_sales, overdue=overdue,
                           by_month=by_month, by_category=by_category)


# ---------------------------------------------------------------- inventory
@app.route("/inventory")
@login_required
def inventory():
    db = get_db()
    products = db.execute(
        "SELECT * FROM products ORDER BY category, name").fetchall()
    inv_value = inventory_value(db)
    return render_template("inventory.html", products=products,
                           inventory_value=inv_value)


@app.route("/inventory/add", methods=["GET", "POST"])
@login_required
def add_product():
    db = get_db()
    if request.method == "POST":
        try:
            db.execute(
                "INSERT INTO products (sku, name, category, stock, reorder_level, cost, price) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (request.form["sku"].strip(), request.form["name"].strip(),
                 request.form["category"].strip(),
                 int(request.form["stock"]), int(request.form["reorder_level"]),
                 float(request.form["cost"]), float(request.form["price"])))
            db.commit()
            flash("Product added.")
            return redirect(url_for("inventory"))
        except (ValueError, sqlite3.IntegrityError):
            flash("Could not add that product — check the SKU is unique and the numbers are valid.")
    return render_template("product_form.html", product=None,
                           title="Add Product")


@app.route("/inventory/<int:product_id>/edit", methods=["GET", "POST"])
@login_required
def edit_product(product_id):
    db = get_db()
    product = db.execute("SELECT * FROM products WHERE id = ?",
                         (product_id,)).fetchone()
    if product is None:
        flash("Product not found.")
        return redirect(url_for("inventory"))
    if request.method == "POST":
        try:
            db.execute(
                "UPDATE products SET sku=?, name=?, category=?, stock=?, "
                "reorder_level=?, cost=?, price=? WHERE id=?",
                (request.form["sku"].strip(), request.form["name"].strip(),
                 request.form["category"].strip(),
                 int(request.form["stock"]), int(request.form["reorder_level"]),
                 float(request.form["cost"]), float(request.form["price"]),
                 product_id))
            db.commit()
            flash("Product updated.")
            return redirect(url_for("inventory"))
        except (ValueError, sqlite3.IntegrityError):
            flash("Could not save — check the SKU is unique and the numbers are valid.")
    return render_template("product_form.html", product=product,
                           title="Edit Product")


@app.route("/inventory/<int:product_id>/adjust", methods=["POST"])
@login_required
def adjust_stock(product_id):
    db = get_db()
    product = db.execute("SELECT * FROM products WHERE id = ?",
                         (product_id,)).fetchone()
    if product is None:
        flash("Product not found.")
        return redirect(url_for("inventory"))
    try:
        change = int(request.form.get("adjustment", "0"))
    except ValueError:
        flash("Adjustment must be a whole number.")
        return redirect(url_for("inventory"))
    new_stock = max(0, product["stock"] + change)
    db.execute("UPDATE products SET stock = ? WHERE id = ?",
               (new_stock, product_id))
    db.commit()
    flash(f"Stock for {product['name']} is now {new_stock}.")
    return redirect(url_for("inventory"))


# ---------------------------------------------------------------- customers
@app.route("/customers", methods=["GET", "POST"])
@login_required
def customers():
    db = get_db()
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        if not name:
            flash("A customer needs a name.")
        else:
            db.execute(
                "INSERT INTO customers (name, email, phone, address) VALUES (?, ?, ?, ?)",
                (name, request.form.get("email", "").strip(),
                 request.form.get("phone", "").strip(),
                 request.form.get("address", "").strip()))
            db.commit()
            flash(f"Customer {name} added.")
        return redirect(url_for("customers"))
    rows = db.execute("SELECT * FROM customers ORDER BY name").fetchall()
    out = []
    for c in rows:
        spent = db.execute(
            "SELECT COALESCE(SUM(total), 0) AS v FROM sales WHERE customer_id = ?",
            (c["id"],)).fetchone()["v"]
        owed = db.execute(
            "SELECT COALESCE(SUM(total), 0) AS v FROM invoices "
            "WHERE customer_id = ? AND status != 'Paid'",
            (c["id"],)).fetchone()["v"]
        out.append({"customer": c, "spent": round(spent, 2), "owed": round(owed, 2)})
    return render_template("customers.html", items=out)


# ---------------------------------------------------------------- sales
@app.route("/sales")
@login_required
def sales():
    db = get_db()
    rows = db.execute(
        "SELECT s.*, c.name AS customer_name FROM sales s "
        "LEFT JOIN customers c ON c.id = s.customer_id "
        "ORDER BY s.sale_date DESC").fetchall()
    out = []
    for s in rows:
        items = db.execute(
            "SELECT si.*, p.name AS product_name FROM sale_items si "
            "JOIN products p ON p.id = si.product_id WHERE si.sale_id = ?",
            (s["id"],)).fetchall()
        out.append({"sale": s, "items": items})
    return render_template("sales.html", items=out)


@app.route("/sales/new", methods=["GET", "POST"])
@login_required
def new_sale():
    db = get_db()
    if request.method == "POST":
        customer_id = int(request.form["customer_id"])
        lines = form_lines(request.form)
        if not lines:
            flash("Add at least one product line.")
            return redirect(url_for("new_sale"))
        # Check stock first so a sale never takes more than is on hand.
        for pid, qty in lines:
            p = db.execute("SELECT * FROM products WHERE id = ?", (pid,)).fetchone()
            if p is None or qty <= 0:
                flash("Check the product lines — quantities must be above zero.")
                return redirect(url_for("new_sale"))
            if p["stock"] < qty:
                flash(f"Not enough stock of {p['name']} "
                      f"({p['stock']} on hand, {qty} asked for).")
                return redirect(url_for("new_sale"))
        total = round(sum(
            db.execute("SELECT price FROM products WHERE id = ?", (pid,)).fetchone()["price"] * qty
            for pid, qty in lines), 2)
        sale_date = request.form.get("sale_date") or date.today().isoformat()
        cur = db.execute(
            "INSERT INTO sales (customer_id, sale_date, total) VALUES (?, ?, ?)",
            (customer_id, sale_date, total))
        sale_id = cur.lastrowid
        for pid, qty in lines:
            price = db.execute("SELECT price FROM products WHERE id = ?",
                               (pid,)).fetchone()["price"]
            db.execute(
                "INSERT INTO sale_items (sale_id, product_id, qty, unit_price) "
                "VALUES (?, ?, ?, ?)", (sale_id, pid, qty, price))
            db.execute("UPDATE products SET stock = stock - ? WHERE id = ?",
                       (qty, pid))
        db.commit()
        flash(f"Sale recorded — ${total:.2f}. Stock updated.")
        return redirect(url_for("sales"))
    customers = db.execute("SELECT * FROM customers ORDER BY name").fetchall()
    products = db.execute("SELECT * FROM products ORDER BY name").fetchall()
    return render_template("sale_form.html", customers=customers,
                           products=products)


# ---------------------------------------------------------------- invoices
@app.route("/invoices")
@login_required
def invoices():
    db = get_db()
    rows = db.execute(
        "SELECT i.*, c.name AS customer_name FROM invoices i "
        "LEFT JOIN customers c ON c.id = i.customer_id "
        "ORDER BY i.invoice_date DESC").fetchall()
    out = []
    for inv in rows:
        items = db.execute(
            "SELECT ii.*, p.name AS product_name FROM invoice_items ii "
            "JOIN products p ON p.id = ii.product_id WHERE ii.invoice_id = ?",
            (inv["id"],)).fetchall()
        out.append({"invoice": inv, "items": items})
    paid = db.execute(
        "SELECT COALESCE(SUM(total), 0) AS v FROM invoices WHERE status = 'Paid'").fetchone()["v"]
    outstanding = outstanding_balance(db)
    return render_template("invoices.html", items=out,
                           paid=round(paid, 2), outstanding=outstanding)


@app.route("/invoices/new", methods=["GET", "POST"])
@login_required
def new_invoice():
    db = get_db()
    if request.method == "POST":
        customer_id = int(request.form["customer_id"])
        lines = form_lines(request.form)
        if not lines:
            flash("Add at least one line item.")
            return redirect(url_for("new_invoice"))
        for pid, qty in lines:
            if qty <= 0 or db.execute(
                    "SELECT id FROM products WHERE id = ?", (pid,)).fetchone() is None:
                flash("Check the line items — quantities must be above zero.")
                return redirect(url_for("new_invoice"))
        total = round(sum(
            db.execute("SELECT price FROM products WHERE id = ?", (pid,)).fetchone()["price"] * qty
            for pid, qty in lines), 2)
        inv_date = request.form.get("invoice_date") or date.today().isoformat()
        due_date = request.form.get("due_date") or date.today().isoformat()
        cur = db.execute(
            "INSERT INTO invoices (customer_id, sale_id, invoice_date, due_date, "
            "status, total) VALUES (?, ?, ?, ?, 'Unpaid', ?)",
            (customer_id, None, inv_date, due_date, total))
        inv_id = cur.lastrowid
        for pid, qty in lines:
            price = db.execute("SELECT price FROM products WHERE id = ?",
                               (pid,)).fetchone()["price"]
            db.execute(
                "INSERT INTO invoice_items (invoice_id, product_id, qty, unit_price) "
                "VALUES (?, ?, ?, ?)", (inv_id, pid, qty, price))
        db.commit()
        flash(f"Invoice created — ${total:.2f}, Unpaid.")
        return redirect(url_for("invoices"))
    customers = db.execute("SELECT * FROM customers ORDER BY name").fetchall()
    products = db.execute("SELECT * FROM products ORDER BY name").fetchall()
    return render_template("invoice_form.html", customers=customers,
                           products=products)


@app.route("/invoices/<int:invoice_id>/pay", methods=["POST"])
@login_required
def pay_invoice(invoice_id):
    db = get_db()
    inv = db.execute("SELECT * FROM invoices WHERE id = ?",
                     (invoice_id,)).fetchone()
    if inv is None:
        flash("Invoice not found.")
    else:
        # Demo only: no money moves here, this just updates the record.
        db.execute("UPDATE invoices SET status = 'Paid' WHERE id = ?",
                   (invoice_id,))
        db.commit()
        flash(f"Invoice #{invoice_id} marked Paid. Demo — no payment taken.")
    return redirect(url_for("invoices"))


# ---------------------------------------------------------------- reports
@app.route("/reports")
@login_required
def reports():
    db = get_db()
    revenue = total_revenue(db)
    inv_value = inventory_value(db)
    outstanding = outstanding_balance(db)
    paid = db.execute(
        "SELECT COALESCE(SUM(total), 0) AS v FROM invoices WHERE status = 'Paid'").fetchone()["v"]
    inv_total = db.execute(
        "SELECT COALESCE(SUM(total), 0) AS v FROM invoices").fetchone()["v"]
    by_product = db.execute(
        "SELECT p.name AS name, p.category AS category, "
        "SUM(si.qty) AS qty, SUM(si.qty * si.unit_price) AS total "
        "FROM sale_items si JOIN products p ON p.id = si.product_id "
        "GROUP BY p.id ORDER BY total DESC").fetchall()
    by_category = db.execute(
        "SELECT p.category AS category, SUM(si.qty) AS qty, "
        "SUM(si.qty * si.unit_price) AS total "
        "FROM sale_items si JOIN products p ON p.id = si.product_id "
        "GROUP BY p.category ORDER BY total DESC").fetchall()
    stock_by_category = db.execute(
        "SELECT category, COUNT(*) AS products, SUM(stock) AS units, "
        "SUM(stock * cost) AS value FROM products GROUP BY category").fetchall()
    return render_template("reports.html", revenue=revenue,
                           inventory_value=inv_value, outstanding=outstanding,
                           paid=round(paid, 2), invoice_total=round(inv_total, 2),
                           by_product=by_product, by_category=by_category,
                           stock_by_category=stock_by_category)


if __name__ == "__main__":
    ensure_db()
    app.run(debug=True)
