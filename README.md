# Blue Ridge Supply Co. — Custom ERP / Business Suite (DEMO)

Everything a small business needs in one system: inventory, customers,
sales, invoicing and reports. Built with **Flask + Python + SQLite** only.

**This is a DEMO.** The business, all customers, products, sales and
invoices are fictional sample data only. There are no real payments:
marking an invoice paid only updates the record — "Demo — no payment
taken" — and there are no card fields anywhere in this project.

## Demo login

| | |
|---|---|
| Email | `demo@erp.com` |
| Password | `demo123` |

The demo user is an Admin.

## How to run

```bash
pip install -r requirements.txt
python3 app.py
```

Then open **http://127.0.0.1:5000** in your browser and sign in with the
demo login above.

Tip: if your system Python refuses `pip install` (externally managed
environment), use a virtual environment first:

```bash
python3 -m venv venv
source venv/bin/activate   # on Windows: venv\Scripts\activate
pip install -r requirements.txt
python3 app.py
```

The database (`erp.db`) is created automatically on first run with
fictional sample data. Delete `erp.db` and restart the app to reset
the sample data.

## What is inside

- **Dashboard** (`/dashboard`) — totals for customers, products, sales
  revenue, inventory value, open invoices and outstanding balance,
  low-stock alerts, recent sales, overdue invoices, and Chart.js charts
  for sales by month and sales by category.
- **Inventory** (`/inventory`) — 12 products across 4 categories with SKU,
  stock, reorder level, cost and sale price. Low-stock items are flagged.
  Add or edit a product, or adjust stock up and down.
- **Customers** (`/customers`) — add and view customers, with each
  customer's total spent and amount still owed.
- **Sales** (`/sales`) — record a sale with up to three product lines.
  Stock is checked first and decremented when the sale is saved, so a
  sale can never take more than is on hand.
- **Invoices** (`/invoices`) — create an invoice from a customer with
  line items, status Unpaid / Paid / Overdue, and mark an invoice paid.
  (Demo only — no money moves, the record is just updated.)
- **Reports** (`/reports`) — sales by product and by category, total
  revenue, total invoiced, paid vs outstanding, and inventory value
  overall and by category.

## Sample data

Fictional only: the business is "Blue Ridge Supply Co.", a fictional
general store. 8 customers, 12 products across 4 categories (Hardware,
Home & Garden, Kitchen, Outdoor), 6 sales, 6 invoices. Phone numbers
in the sample data are fictional, in the (336) 555-xxxx range.

Numbers, all worked out from the seed data:

- **Total sales revenue: $626.76** (6 sales)
  - November 2026: $393.86 (4 sales) · December 2026: $232.90 (2 sales)
  - By category: Hardware $237.92 · Outdoor $169.93 · Kitchen $124.96 ·
    Home & Garden $93.95
- **Inventory value: $2,086.25** (after the sample sales took stock)
- **Invoices total: $561.78** — Paid $181.93 (2 invoices), Outstanding
  $379.85 (2 Unpaid + 2 Overdue)
- **Low stock: 3 products** — Cordless Drill (6 left, reorder at 10),
  Bird Feeder (4 left, reorder at 8), Insulated Water Bottle (3 left,
  reorder at 10)

## Tests

```bash
python3 -m pytest test_app.py -v
```

or

```bash
python3 test_app.py
```

The tests use Flask's test client and cover login, the dashboard totals,
inventory and low-stock flags, adding a customer, recording a sale
(including the stock decrement and the not-enough-stock check),
creating an invoice, marking an invoice paid, adjusting stock, and the
reports page totals.

## Files

- `app.py` — the whole Flask app: routes, SQLite database, sample data.
- `templates/` — Jinja templates (Bootstrap and Chart.js via CDN).
- `requirements.txt` — Flask only.
- `test_app.py` — tests using the Flask test client.

## Built by

Melanie Kennon — junior Python developer. Flask, Python and SQLite.
