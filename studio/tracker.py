"""CSV trackers for orders and outreach. Opens fine in Google Sheets / Excel."""
import csv
from datetime import date, datetime
from . import config

ORDER_FIELDS = [
    "order_id", "created", "customer", "whatsapp", "segment", "source",
    "friend_or_stranger", "package", "price", "recipient", "pronunciation",
    "occasion", "occasion_date", "relationship", "memories", "mood", "deadline",
    "status", "advance_paid", "balance_paid", "start", "end", "minutes",
    "revisions", "delivered", "review",
]
STATUSES = ["new", "advance_paid", "producing", "preview_sent", "paid_full", "delivered", "cancelled"]

OUTREACH_FIELDS = ["date", "channel", "segment", "name", "handle", "stage", "note"]
STAGES = ["sent", "replied", "interest", "sample", "paid"]


def _read(path, fields):
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _write(path, fields, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in fields})


def load_orders():
    return _read(config.ORDERS_CSV, ORDER_FIELDS)


def save_orders(rows):
    _write(config.ORDERS_CSV, ORDER_FIELDS, rows)


def get_order(order_id):
    for r in load_orders():
        if r["order_id"] == order_id:
            return r
    raise SystemExit(f"Order not found: {order_id}")


def update_order(order_id, **changes):
    rows = load_orders()
    for r in rows:
        if r["order_id"] == order_id:
            r.update({k: str(v) for k, v in changes.items()})
            save_orders(rows)
            return r
    raise SystemExit(f"Order not found: {order_id}")


def paid_count():
    return sum(1 for r in load_orders() if r["status"] in ("paid_full", "delivered"))


def price_for(package):
    """Launch price for first N paid Standard orders, else list price."""
    base = config.PACKAGES[package]["price"]
    if package in config.LAUNCH_PRICE and paid_count() < config.LAUNCH_SLOTS:
        return config.LAUNCH_PRICE[package]
    return base


def add_order(**fields):
    rows = load_orders()
    today = date.today().isoformat()
    n = sum(1 for r in rows if r["created"] == today) + 1
    order_id = f"{today.replace('-', '')}-{n:02d}"
    pkg = fields["package"]
    row = {
        "order_id": order_id, "created": today, "status": "new",
        "price": str(price_for(pkg)), "revisions": "0",
        "advance_paid": "0", "balance_paid": "0", **fields,
    }
    rows.append(row)
    save_orders(rows)
    return row


def log_outreach(channel, segment, name="", handle="", stage="sent", note=""):
    rows = _read(config.OUTREACH_CSV, OUTREACH_FIELDS)
    rows.append({"date": date.today().isoformat(), "channel": channel, "segment": segment,
                 "name": name, "handle": handle, "stage": stage, "note": note})
    _write(config.OUTREACH_CSV, OUTREACH_FIELDS, rows)


def load_outreach():
    return _read(config.OUTREACH_CSV, OUTREACH_FIELDS)


def now():
    return datetime.now().strftime("%Y-%m-%d %H:%M")
