# Car Workshop Manager (User-Friendly Web App + CLI)

A simple software package for car service workshops to keep inventory and billing connected.

## Best way to use (no coding needed)
This package now includes a very simple web interface.

### Start the software
```bash
python3 app_web.py
```

Open in browser:
- `http://localhost:8000`

### What workshop staff can do from the UI
- Add new spare parts by part name + car model.
- Update stock when shipment arrives.
- Create customer bills with multiple parts.
- Automatically deduct used parts from inventory.
- See dashboard, low-stock alerts, bill history, and bill details.

## CLI (optional, for advanced users)
```bash
python3 workshop_manager.py --help
```

## Data storage
SQLite database file: `workshop.db` (auto-created in project folder).
