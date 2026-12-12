"""Seed script for the FinCollect Ops & Dialer sandbox SQLite database."""

from __future__ import annotations

import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent / "sandbox.db"


def init_sandbox_db() -> None:
    if DB_PATH.exists():
        DB_PATH.unlink()

    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    cur.executescript(
        """
        CREATE TABLE customers (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            phone TEXT NOT NULL,
            whatsapp_opt_in INTEGER NOT NULL DEFAULT 1,
            dnd_enabled INTEGER NOT NULL DEFAULT 0
        );

        CREATE TABLE loans (
            id TEXT PRIMARY KEY,
            customer_id TEXT NOT NULL,
            branch TEXT NOT NULL,
            assigned_agent_id TEXT NOT NULL,
            principal REAL NOT NULL,
            outstanding_amount REAL NOT NULL,
            overdue_days INTEGER NOT NULL,
            status TEXT NOT NULL,
            FOREIGN KEY (customer_id) REFERENCES customers(id)
        );

        CREATE TABLE payments (
            id TEXT PRIMARY KEY,
            loan_id TEXT NOT NULL,
            payment_date TEXT NOT NULL,
            amount REAL NOT NULL,
            status TEXT NOT NULL, -- SETTLED | REVERSED | FAILED | PENDING
            channel TEXT NOT NULL,
            FOREIGN KEY (loan_id) REFERENCES loans(id)
        );

        CREATE TABLE daily_settlements (
            id TEXT PRIMARY KEY,
            settlement_date TEXT NOT NULL,
            settled_amount REAL NOT NULL,
            reconciled_by TEXT NOT NULL
        );

        CREATE TABLE call_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            agent_id TEXT NOT NULL,
            customer_id TEXT NOT NULL,
            attempted_at TEXT NOT NULL,
            outcome TEXT NOT NULL,
            duration_sec INTEGER NOT NULL
        );
        """
    )

    cur.executemany(
        "INSERT INTO customers (id, name, phone, whatsapp_opt_in, dnd_enabled) VALUES (?, ?, ?, ?, ?)",
        [
            ("cust_1041", "Aarav Mehta", "+919876501041", 1, 0),
            ("cust_1042", "Priya Nair", "+919876501042", 1, 0),
            ("cust_1043", "Rohan Kulkarni", "+919876501043", 0, 0),
            ("cust_1044", "Sneha Verma", "+919876501044", 1, 1),
        ],
    )

    cur.executemany(
        "INSERT INTO loans (id, customer_id, branch, assigned_agent_id, principal, outstanding_amount, overdue_days, status) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        [
            ("loan_201", "cust_1041", "MUMBAI_WEST", "agent_07", 50000.0, 25000.0, 45, "OVERDUE"),
            ("loan_202", "cust_1042", "MUMBAI_WEST", "agent_07", 30000.0, 20000.0, 18, "OVERDUE"),
            ("loan_203", "cust_1043", "DELHI_NCR", "agent_12", 40000.0, 15000.0, 62, "OVERDUE"),
            ("loan_204", "cust_1044", "DELHI_NCR", "agent_12", 20000.0, 0.0, 0, "CLOSED"),
        ],
    )

    # On 2026-12-12: SETTLED = 25000 + 20000 = 45000; REVERSED = 15000; FAILED = 5000 -> total raw = 65000!
    cur.executemany(
        "INSERT INTO payments (id, loan_id, payment_date, amount, status, channel) VALUES (?, ?, ?, ?, ?, ?)",
        [
            ("pay_901", "loan_201", "2026-12-12", 25000.0, "SETTLED", "UPI"),
            ("pay_902", "loan_202", "2026-12-12", 20000.0, "SETTLED", "NEFT"),
            ("pay_903", "loan_203", "2026-12-12", 15000.0, "REVERSED", "CARD"),
            ("pay_904", "loan_201", "2026-12-12", 5000.0, "FAILED", "UPI"),
            ("pay_900", "loan_204", "2026-12-11", 20000.0, "SETTLED", "UPI"),
        ],
    )

    cur.executemany(
        "INSERT INTO daily_settlements (id, settlement_date, settled_amount, reconciled_by) VALUES (?, ?, ?, ?)",
        [
            ("set_01", "2026-12-12", 45000.0, "finance_reconciler"),
            ("set_00", "2026-12-11", 20000.0, "finance_reconciler"),
        ],
    )

    cur.executemany(
        "INSERT INTO call_logs (agent_id, customer_id, attempted_at, outcome, duration_sec) VALUES (?, ?, ?, ?, ?)",
        [
            ("agent_07", "cust_1041", "2026-12-12T11:15:00+05:30", "CONNECTED_PTP", 245),
            ("agent_07", "cust_1042", "2026-12-12T19:14:00+05:30", "BLOCKED_COMPLIANCE_WINDOW_19_00", 0),
            ("agent_12", "cust_1043", "2026-12-12T16:40:00+05:30", "NO_ANSWER", 30),
        ],
    )

    conn.commit()
    conn.close()
    print(f"Initialized sandbox DB at {DB_PATH}")


if __name__ == "__main__":
    init_sandbox_db()
