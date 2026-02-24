from html import escape
from urllib.parse import parse_qs
from wsgiref.simple_server import make_server

from workshop_manager import WorkshopManager


def layout(title: str, body: str, msg: str = "", err: str = "") -> str:
    banner = ""
    if msg:
        banner += f'<div class="alert ok">{escape(msg)}</div>'
    if err:
        banner += f'<div class="alert err">{escape(err)}</div>'
    return f"""<!doctype html>
<html>
<head>
  <meta charset='utf-8' />
  <meta name='viewport' content='width=device-width, initial-scale=1' />
  <title>{escape(title)} - Car Workshop Manager</title>
  <link rel='stylesheet' href='/static/style.css' />
</head>
<body>
<header>
  <h1>🚗 Car Workshop Manager</h1>
  <nav>
    <a href='/'>Dashboard</a>
    <a href='/inventory'>Inventory</a>
    <a href='/billing'>Create Bill</a>
    <a href='/bills'>Bills</a>
  </nav>
</header>
<main>{banner}{body}</main>
</body>
</html>"""


def parse_post(environ):
    size = int(environ.get("CONTENT_LENGTH") or 0)
    raw = environ["wsgi.input"].read(size).decode("utf-8") if size else ""
    return parse_qs(raw)


def redirect(start_response, location: str):
    start_response("302 Found", [("Location", location)])
    return [b""]


def app(environ, start_response):
    manager = WorkshopManager()
    path = environ.get("PATH_INFO", "/")
    method = environ.get("REQUEST_METHOD", "GET")
    query = parse_qs(environ.get("QUERY_STRING", ""))
    msg = query.get("msg", [""])[0]
    err = query.get("err", [""])[0]

    if path == "/static/style.css":
        with open("style.css", "rb") as f:
            css = f.read()
        start_response("200 OK", [("Content-Type", "text/css; charset=utf-8")])
        return [css]

    if path == "/":
        inv = manager.list_inventory()
        bills = manager.list_bills()
        low = manager.low_stock_items()
        value = sum(row["quantity"] * row["unit_price"] for row in inv)
        recent = "".join(
            f"<tr><td><a href='/bills/{b['id']}'>#{b['id']}</a></td><td>{escape(b['customer_name'])}</td><td>{escape(b['vehicle_number'])}</td><td>₹ {b['total_amount']:.2f}</td><td>{escape(b['created_at'])}</td></tr>"
            for b in bills[:8]
        ) or "<tr><td colspan='5'>No bills yet.</td></tr>"
        low_rows = "".join(
            f"<tr><td>{escape(r['part_name'])}</td><td>{escape(r['car_model'])}</td><td>{r['quantity']}</td><td>{r['low_stock_threshold']}</td></tr>"
            for r in low[:8]
        ) or "<tr><td colspan='4'>No low-stock parts.</td></tr>"
        body = f"""
<section class='cards'>
  <div class='card'><h3>Total Parts</h3><p>{len(inv)}</p></div>
  <div class='card'><h3>Total Units</h3><p>{sum(r['quantity'] for r in inv)}</p></div>
  <div class='card'><h3>Inventory Value</h3><p>₹ {value:.2f}</p></div>
</section>
<section><h2>Low Stock Alerts</h2>
<table><tr><th>Part</th><th>Car</th><th>Qty</th><th>Threshold</th></tr>{low_rows}</table></section>
<section><h2>Recent Bills</h2>
<table><tr><th>ID</th><th>Customer</th><th>Vehicle</th><th>Total</th><th>Date</th></tr>{recent}</table></section>
"""
        html = layout("Dashboard", body, msg, err)
        start_response("200 OK", [("Content-Type", "text/html; charset=utf-8")])
        return [html.encode()]

    if path == "/inventory" and method == "GET":
        inv = manager.list_inventory()
        opts = "".join(f"<option value='{r['id']}'>{escape(r['part_name'])} ({escape(r['car_model'])})</option>" for r in inv)
        rows = "".join(
            f"<tr class='{'low' if r['quantity'] <= r['low_stock_threshold'] else ''}'><td>{escape(r['part_name'])}</td><td>{escape(r['car_model'])}</td><td>₹ {r['unit_price']:.2f}</td><td>{r['quantity']}</td><td>{r['low_stock_threshold']}</td><td>{escape(r['updated_at'])}</td></tr>"
            for r in inv
        ) or "<tr><td colspan='6'>No inventory records yet.</td></tr>"
        body = f"""
<section class='split'>
<form method='post' action='/inventory/add'>
<h2>Add New Part</h2>
<label>Part Name<input name='part' required /></label>
<label>Car Model<input name='car' required /></label>
<label>Unit Price<input type='number' step='0.01' name='price' min='0' required /></label>
<label>Opening Quantity<input type='number' name='qty' min='0' required /></label>
<label>Low Stock Threshold<input type='number' name='threshold' min='0' value='5' /></label>
<button>Add Part</button>
</form>
<form method='post' action='/inventory/restock'>
<h2>Receive Shipment / Restock</h2>
<label>Part<select name='id' required><option value=''>Select part</option>{opts}</select></label>
<label>Quantity Received<input type='number' name='qty' min='1' required /></label>
<label>New Unit Price (optional)<input type='number' step='0.01' name='price' min='0' /></label>
<button>Update Stock</button>
</form>
</section>
<section><h2>Current Inventory</h2>
<table><tr><th>Part</th><th>Car</th><th>Price</th><th>Qty</th><th>Low Alert</th><th>Updated</th></tr>{rows}</table></section>
"""
        html = layout("Inventory", body, msg, err)
        start_response("200 OK", [("Content-Type", "text/html; charset=utf-8")])
        return [html.encode()]

    if path == "/inventory/add" and method == "POST":
        data = parse_post(environ)
        try:
            manager.add_part(
                data["part"][0].strip(),
                data["car"][0].strip(),
                float(data["price"][0]),
                int(data["qty"][0]),
                int(data.get("threshold", ["5"])[0]),
            )
            return redirect(start_response, "/inventory?msg=Part+added")
        except Exception:
            return redirect(start_response, "/inventory?err=Invalid+input+for+adding+part")

    if path == "/inventory/restock" and method == "POST":
        data = parse_post(environ)
        try:
            new_price = data.get("price", [""])[0].strip()
            manager.restock_part(
                int(data["id"][0]),
                int(data["qty"][0]),
                float(new_price) if new_price else None,
            )
            return redirect(start_response, "/inventory?msg=Stock+updated")
        except Exception:
            return redirect(start_response, "/inventory?err=Invalid+restock+details")

    if path == "/billing" and method == "GET":
        inv = manager.list_inventory()
        options = "".join(
            f"<option value='{r['id']}'>{escape(r['part_name'])} - {escape(r['car_model'])} (Stock: {r['quantity']}, ₹{r['unit_price']:.2f})</option>"
            for r in inv
        )
        body = f"""
<form method='post' action='/billing/create' id='bill-form'>
  <h2>Create Bill</h2>
  <div class='grid2'>
    <label>Customer Name<input name='customer' required /></label>
    <label>Vehicle Number<input name='vehicle' required /></label>
  </div>
  <h3>Parts Used</h3>
  <div id='lines'></div>
  <button type='button' onclick='addLine()'>+ Add Part</button>
  <button type='submit'>Create Bill & Deduct Inventory</button>
</form>
<template id='line-template'>
  <div class='line'>
    <label>Part<select name='part_id' required><option value=''>Select part</option>{options}</select></label>
    <label>Qty<input type='number' name='qty' min='1' required /></label>
    <button type='button' onclick='this.parentElement.remove()'>Remove</button>
  </div>
</template>
<script>
  function addLine() {{
    const t = document.getElementById('line-template');
    document.getElementById('lines').appendChild(t.content.cloneNode(true));
  }}
  addLine();
</script>
"""
        html = layout("Create Bill", body, msg, err)
        start_response("200 OK", [("Content-Type", "text/html; charset=utf-8")])
        return [html.encode()]

    if path == "/billing/create" and method == "POST":
        data = parse_post(environ)
        try:
            customer = data["customer"][0].strip()
            vehicle = data["vehicle"][0].strip()
            part_ids = data.get("part_id", [])
            qtys = data.get("qty", [])
            items = []
            for p, q in zip(part_ids, qtys):
                if p and q and int(q) > 0:
                    items.append((int(p), int(q)))
            bill_id, _ = manager.create_bill(customer, vehicle, items)
            return redirect(start_response, f"/bills/{bill_id}?msg=Bill+created")
        except Exception as ex:
            return redirect(start_response, f"/billing?err={escape(str(ex)).replace(' ', '+')}")

    if path == "/bills":
        bills = manager.list_bills()
        rows = "".join(
            f"<tr><td><a href='/bills/{b['id']}'>#{b['id']}</a></td><td>{escape(b['customer_name'])}</td><td>{escape(b['vehicle_number'])}</td><td>₹ {b['total_amount']:.2f}</td><td>{escape(b['created_at'])}</td></tr>"
            for b in bills
        ) or "<tr><td colspan='5'>No bills yet.</td></tr>"
        body = f"<h2>All Bills</h2><table><tr><th>ID</th><th>Customer</th><th>Vehicle</th><th>Total</th><th>Date</th></tr>{rows}</table>"
        html = layout("Bills", body, msg, err)
        start_response("200 OK", [("Content-Type", "text/html; charset=utf-8")])
        return [html.encode()]

    if path.startswith("/bills/"):
        try:
            bill_id = int(path.split("/")[-1])
            bill, items = manager.bill_details(bill_id)
            if not bill:
                return redirect(start_response, "/bills?err=Bill+not+found")
            rows = "".join(
                f"<tr><td>{escape(i['part_name'])}</td><td>{escape(i['car_model'])}</td><td>{i['quantity']}</td><td>₹ {i['unit_price']:.2f}</td><td>₹ {i['line_total']:.2f}</td></tr>"
                for i in items
            )
            body = f"""
<h2>Bill #{bill['id']}</h2>
<p><strong>Customer:</strong> {escape(bill['customer_name'])}</p>
<p><strong>Vehicle:</strong> {escape(bill['vehicle_number'])}</p>
<p><strong>Date:</strong> {escape(bill['created_at'])}</p>
<table><tr><th>Part</th><th>Car</th><th>Qty</th><th>Unit Price</th><th>Total</th></tr>{rows}</table>
<h3>Total: ₹ {bill['total_amount']:.2f}</h3>
"""
            html = layout("Bill Detail", body, msg, err)
            start_response("200 OK", [("Content-Type", "text/html; charset=utf-8")])
            return [html.encode()]
        except Exception:
            return redirect(start_response, "/bills?err=Invalid+bill+id")

    start_response("404 Not Found", [("Content-Type", "text/plain; charset=utf-8")])
    return [b"Not Found"]


if __name__ == "__main__":
    print("Starting Car Workshop Manager on http://127.0.0.1:8000")
    with make_server("0.0.0.0", 8000, app) as server:
        server.serve_forever()
