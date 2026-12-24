import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AS_OF = "2026-12-21"
VERIFIED = {
    "purchase_orders": 2400,
    "total_spend_sar": 189470000,
    "after_the_fact_sar": 12040000,
    "compliant_spend_pct": 93.65,
    "first_time_right_pct": 63.79,
    "duplicate_exposure_sar": 1480000,
    "late_payment_pct": 25.12,
    "invoice_block_pct": 16.54,
    "early_7d_sar": 41180000,
    "jeddah_early_sar": 40060000,
    "jeddah_nondiscount_sar": 39570000,
    "missed_discounts_sar": 301910,
    "discount_capture_pct": 11.45,
    "discount_eligible_pos": 332,
    "eastern_pos": 205,
    "eastern_price_cases": 58,
    "eastern_resolution_days": 11.48,
}

# Fixed exercise clock. Invoice IDs, suppliers other than Eastern Tools, dates and
# line values below describe invented records, independently of the ARIS totals.
INVOICES = [
    ("SIM-001", "Harbor Industrial", "Jeddah", "HB-100", 185000, 185000, 1, "2026-12-24", "2027-01-07", 0, None, None, "Open"),
    ("SIM-002", "Red Sea Logistics", "Jeddah", "RS-200", 92000, 92000, 1, "2026-12-23", "2027-01-03", 0, None, None, "Open"),
    ("SIM-003", "Harbor Industrial", "Jeddah", "HB-104", 120000, 120000, 1, "2027-01-07", "2027-01-08", 200, "2026-12-28", None, "Open"),
    ("SIM-004", "Gulf Office Supply", "Riyadh", "GO-052", 48000, 48000, 1, "2027-01-04", "2027-01-06", 150, "2026-12-26", None, "Open"),
    ("SIM-005", "Red Sea Logistics", "Jeddah", "RS-201", 64000, 64000, 1, None, "2026-12-18", 200, "2026-12-05", "2026-12-16", "Paid"),
    ("SIM-006", "Eastern Tools & Spares", "Dammam", "ET-401", 125, 149, 240, None, "2027-01-06", 0, None, None, "Price blocked"),
    ("SIM-007", "Eastern Tools & Spares", "Dammam", "ET-402", 380, 415, 80, None, "2027-01-10", 200, "2026-12-27", None, "Price blocked"),
    ("SIM-008", "Eastern Tools & Spares", "Dammam", "ET-403", 260, 260, 75, "2027-01-04", "2027-01-04", 0, None, None, "Open"),
    ("SIM-009", "Gulf Office Supply", "Riyadh", "GO-090", 33750, 33750, 1, None, "2026-12-11", 0, None, "2026-12-11", "Paid"),
    ("SIM-010", "Gulf Office Supply", "Riyadh", "go 090", 33750, 33750, 1, "2026-12-24", "2027-01-05", 0, None, None, "Open"),
    ("SIM-011", "Harbor Industrial", "Jeddah", "HB-099", 36000, 36000, 1, None, "2026-12-18", 100, "2026-12-08", "2026-12-07", "Paid"),
]


@contextmanager
def db():
    path = Path(os.getenv("RIMAL_DB", ROOT / "data" / "rimal.sqlite3"))
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path, timeout=10)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    try:
        with connection:
            yield connection
    finally:
        connection.close()


def init_db():
    with db() as connection:
        connection.executescript("""
            CREATE TABLE IF NOT EXISTS synthetic_invoices (
                id TEXT PRIMARY KEY, supplier TEXT NOT NULL, city TEXT NOT NULL,
                reference TEXT NOT NULL, po_price INTEGER NOT NULL,
                invoice_price INTEGER NOT NULL, quantity INTEGER NOT NULL,
                scheduled TEXT, due TEXT NOT NULL, discount_bps INTEGER NOT NULL,
                discount_deadline TEXT, paid TEXT, status TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS runs (
                id INTEGER PRIMARY KEY, prompt TEXT NOT NULL, result TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS approvals (
                id INTEGER PRIMARY KEY, run_id INTEGER NOT NULL REFERENCES runs(id),
                tool TEXT NOT NULL, proposal TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'Pending', reviewer TEXT, note TEXT,
                reviewed_at TEXT
            );
            CREATE TABLE IF NOT EXISTS audit (
                id INTEGER PRIMARY KEY, event TEXT NOT NULL, detail TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
        """)
        connection.executemany(
            "INSERT OR IGNORE INTO synthetic_invoices VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
            INVOICES,
        )


def invoices(connection):
    return [dict(row) for row in connection.execute("SELECT * FROM synthetic_invoices ORDER BY id")]
