# Car Workshop Inventory + Billing Package

A simple command-line software package for car service workshops to keep inventory and billing in sync.

## What this solves
- Keep spare-part inventory by part name and car model.
- Add stock manually when a new shipment arrives.
- Create customer bills with multiple parts used.
- Automatically deduct used parts from inventory at billing time.
- Track low stock items and bill history.

## Run
```bash
python3 workshop_manager.py --help
```

## Typical usage
```bash
# 1) Add parts
python3 workshop_manager.py add-part --part "Brake Pad" --car "Honda City" --price 1200 --qty 20 --threshold 5
python3 workshop_manager.py add-part --part "Oil Filter" --car "Hyundai i20" --price 450 --qty 30 --threshold 8

# 2) Receive new shipment
python3 workshop_manager.py restock --id 1 --qty 10

# 3) Create bill (deducts stock automatically)
python3 workshop_manager.py create-bill --customer "Amit" --vehicle "MH12AB1234" --item 1:2 --item 2:1

# 4) View reports
python3 workshop_manager.py inventory
python3 workshop_manager.py low-stock
python3 workshop_manager.py bills
python3 workshop_manager.py bill-detail --id 1
```

## Data storage
SQLite database file: `workshop.db` (auto-created in the project folder).
