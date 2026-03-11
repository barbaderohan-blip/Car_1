import argparse
import sqlite3
from datetime import datetime
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent / "workshop.db"


class WorkshopManager:
    def __init__(self, db_path: Path = DB_PATH):
        self.conn = sqlite3.connect(db_path)
        self.conn.row_factory = sqlite3.Row
        self.create_tables()

    def create_tables(self):
        self.conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS inventory (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                part_name TEXT NOT NULL,
                car_model TEXT NOT NULL,
                unit_price REAL NOT NULL CHECK(unit_price >= 0),
                quantity INTEGER NOT NULL DEFAULT 0 CHECK(quantity >= 0),
                low_stock_threshold INTEGER NOT NULL DEFAULT 5,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS bills (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                customer_name TEXT NOT NULL,
                vehicle_number TEXT NOT NULL,
                created_at TEXT NOT NULL,
                total_amount REAL NOT NULL
            );

            CREATE TABLE IF NOT EXISTS bill_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                bill_id INTEGER NOT NULL,
                inventory_id INTEGER NOT NULL,
                quantity INTEGER NOT NULL,
                unit_price REAL NOT NULL,
                line_total REAL NOT NULL,
                FOREIGN KEY (bill_id) REFERENCES bills(id),
                FOREIGN KEY (inventory_id) REFERENCES inventory(id)
            );
            """
        )
        self.conn.commit()

    def add_part(self, part_name, car_model, unit_price, quantity, low_stock_threshold=5):
        now = datetime.now().strftime("%Y-%m-%d %H:%M")
        self.conn.execute(
            """
            INSERT INTO inventory (part_name, car_model, unit_price, quantity, low_stock_threshold, updated_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (part_name, car_model, unit_price, quantity, low_stock_threshold, now),
        )
        self.conn.commit()

    def restock_part(self, part_id, add_quantity, new_price=None):
        part = self.conn.execute("SELECT * FROM inventory WHERE id = ?", (part_id,)).fetchone()
        if not part:
            raise ValueError("Part ID not found")

        updated_qty = part["quantity"] + add_quantity
        updated_price = new_price if new_price is not None else part["unit_price"]
        now = datetime.now().strftime("%Y-%m-%d %H:%M")

        self.conn.execute(
            "UPDATE inventory SET quantity = ?, unit_price = ?, updated_at = ? WHERE id = ?",
            (updated_qty, updated_price, now, part_id),
        )
        self.conn.commit()

    def create_bill(self, customer_name, vehicle_number, items):
        """
        items: list of tuples (part_id, qty)
        """
        now = datetime.now().strftime("%Y-%m-%d %H:%M")
        bill_lines = []

        for part_id, qty in items:
            part = self.conn.execute("SELECT * FROM inventory WHERE id = ?", (part_id,)).fetchone()
            if not part:
                raise ValueError(f"Invalid part id: {part_id}")
            if qty <= 0:
                raise ValueError(f"Invalid quantity for part {part_id}")
            if part["quantity"] < qty:
                raise ValueError(
                    f"Not enough stock for {part['part_name']} ({part['car_model']}). "
                    f"Available: {part['quantity']}, required: {qty}"
                )

            line_total = qty * part["unit_price"]
            bill_lines.append((part, qty, line_total))

        if not bill_lines:
            raise ValueError("Bill must contain at least one item")

        total_amount = sum(line[2] for line in bill_lines)
        cursor = self.conn.cursor()
        try:
            cursor.execute(
                "INSERT INTO bills (customer_name, vehicle_number, created_at, total_amount) VALUES (?, ?, ?, ?)",
                (customer_name, vehicle_number, now, total_amount),
            )
            bill_id = cursor.lastrowid

            for part, qty, line_total in bill_lines:
                cursor.execute(
                    """
                    INSERT INTO bill_items (bill_id, inventory_id, quantity, unit_price, line_total)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (bill_id, part["id"], qty, part["unit_price"], line_total),
                )
                cursor.execute(
                    "UPDATE inventory SET quantity = quantity - ?, updated_at = ? WHERE id = ?",
                    (qty, now, part["id"]),
                )

            self.conn.commit()
            return bill_id, total_amount
        except Exception:
            self.conn.rollback()
            raise

    def list_inventory(self):
        return self.conn.execute(
            "SELECT * FROM inventory ORDER BY part_name, car_model"
        ).fetchall()

    def list_bills(self):
        return self.conn.execute("SELECT * FROM bills ORDER BY id DESC").fetchall()

    def bill_details(self, bill_id):
        bill = self.conn.execute("SELECT * FROM bills WHERE id = ?", (bill_id,)).fetchone()
        items = self.conn.execute(
            """
            SELECT bi.quantity, bi.unit_price, bi.line_total, i.part_name, i.car_model
            FROM bill_items bi
            JOIN inventory i ON i.id = bi.inventory_id
            WHERE bi.bill_id = ?
            """,
            (bill_id,),
        ).fetchall()
        return bill, items

    def low_stock_items(self):
        return self.conn.execute(
            "SELECT * FROM inventory WHERE quantity <= low_stock_threshold ORDER BY quantity ASC"
        ).fetchall()


def print_inventory(rows):
    if not rows:
        print("No inventory records found.")
        return
    print("\nInventory:")
    print("ID | Part | Car Model | Price | Qty | Threshold | Updated")
    for r in rows:
        print(
            f"{r['id']} | {r['part_name']} | {r['car_model']} | {r['unit_price']:.2f} | "
            f"{r['quantity']} | {r['low_stock_threshold']} | {r['updated_at']}"
        )


def parse_bill_items(raw_items):
    items = []
    for item in raw_items:
        part_id, qty = item.split(":", maxsplit=1)
        items.append((int(part_id), int(qty)))
    return items


def run_cli():
    parser = argparse.ArgumentParser(description="Car workshop inventory + billing manager")
    sub = parser.add_subparsers(dest="command")

    add_part = sub.add_parser("add-part", help="Add a new inventory part")
    add_part.add_argument("--part", required=True)
    add_part.add_argument("--car", required=True)
    add_part.add_argument("--price", required=True, type=float)
    add_part.add_argument("--qty", required=True, type=int)
    add_part.add_argument("--threshold", type=int, default=5)

    restock = sub.add_parser("restock", help="Increase stock of an existing part")
    restock.add_argument("--id", required=True, type=int)
    restock.add_argument("--qty", required=True, type=int)
    restock.add_argument("--price", type=float)

    bill = sub.add_parser("create-bill", help="Create a bill and deduct inventory")
    bill.add_argument("--customer", required=True)
    bill.add_argument("--vehicle", required=True)
    bill.add_argument(
        "--item",
        action="append",
        required=True,
        help="Bill item in format part_id:qty (example --item 1:2 --item 3:1)",
    )

    sub.add_parser("inventory", help="Show inventory")
    sub.add_parser("bills", help="Show bills")

    bill_detail = sub.add_parser("bill-detail", help="Show bill details")
    bill_detail.add_argument("--id", required=True, type=int)

    sub.add_parser("low-stock", help="Show low-stock inventory")

    args = parser.parse_args()
    manager = WorkshopManager()

    if args.command == "add-part":
        manager.add_part(args.part, args.car, args.price, args.qty, args.threshold)
        print("Part added.")
    elif args.command == "restock":
        manager.restock_part(args.id, args.qty, args.price)
        print("Stock updated.")
    elif args.command == "create-bill":
        items = parse_bill_items(args.item)
        bill_id, total = manager.create_bill(args.customer, args.vehicle, items)
        print(f"Bill #{bill_id} created. Total: {total:.2f}")
    elif args.command == "inventory":
        print_inventory(manager.list_inventory())
    elif args.command == "bills":
        bills = manager.list_bills()
        if not bills:
            print("No bills found.")
        for b in bills:
            print(f"#{b['id']} | {b['customer_name']} | {b['vehicle_number']} | {b['total_amount']:.2f} | {b['created_at']}")
    elif args.command == "bill-detail":
        bill_row, items = manager.bill_details(args.id)
        if not bill_row:
            print("Bill not found.")
            return
        print(f"Bill #{bill_row['id']} - {bill_row['customer_name']} ({bill_row['vehicle_number']})")
        for i in items:
            print(
                f"  {i['part_name']} ({i['car_model']}): qty={i['quantity']}, "
                f"unit={i['unit_price']:.2f}, total={i['line_total']:.2f}"
            )
        print(f"Total: {bill_row['total_amount']:.2f}")
    elif args.command == "low-stock":
        print_inventory(manager.low_stock_items())
    else:
        parser.print_help()


if __name__ == "__main__":
    run_cli()
