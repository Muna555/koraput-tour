import os
import sqlite3
from datetime import datetime
from typing import Optional

try:
    import psycopg2
    import psycopg2.extras
except ImportError:
    psycopg2 = None


class HisabEngine:
    """SQLite/PostgreSQL-backed group expense and deposit manager for Koraput Tour."""

    def __init__(self, db_path: str = "hisab.db"):
        self.database_url = os.environ.get("DATABASE_URL", "").strip()
        if self.database_url.startswith("postgres://"):
            self.database_url = self.database_url.replace("postgres://", "postgresql://", 1)
        self.use_pg = bool(self.database_url and psycopg2 is not None)
        self.db_path = db_path
        self._init_db()

    def _connect(self):
        if self.use_pg:
            return psycopg2.connect(self.database_url)
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _ph(self, count: int = 1) -> str:
        token = "%s" if self.use_pg else "?"
        return ", ".join([token] * count)

    def _init_db(self) -> None:
        with self._connect() as conn:
            cur = conn.cursor()
            if self.use_pg:
                cur.execute(
                    """
                    CREATE TABLE IF NOT EXISTS members (
                        id SERIAL PRIMARY KEY,
                        name TEXT UNIQUE NOT NULL
                    )
                    """
                )
                cur.execute(
                    """
                    CREATE TABLE IF NOT EXISTS transactions (
                        id SERIAL PRIMARY KEY,
                        tx_type TEXT NOT NULL,
                        member_name TEXT,
                        item TEXT,
                        amount REAL NOT NULL,
                        created_at TEXT NOT NULL
                    )
                    """
                )
            else:
                cur.execute(
                    """
                    CREATE TABLE IF NOT EXISTS members (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        name TEXT UNIQUE NOT NULL
                    )
                    """
                )
                cur.execute(
                    """
                    CREATE TABLE IF NOT EXISTS transactions (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        tx_type TEXT NOT NULL,
                        member_name TEXT,
                        item TEXT,
                        amount REAL NOT NULL,
                        created_at TEXT NOT NULL
                    )
                    """
                )
            conn.commit()

    def ensure_member(self, name: str) -> str:
        clean = name.strip().title()
        with self._connect() as conn:
            cur = conn.cursor()
            if self.use_pg:
                cur.execute(
                    "INSERT INTO members (name) VALUES (%s) ON CONFLICT (name) DO NOTHING",
                    (clean,),
                )
            else:
                cur.execute(
                    "INSERT OR IGNORE INTO members (name) VALUES (?)",
                    (clean,),
                )
            conn.commit()
        return clean

    def add_deposit(self, member_name: str, amount: float) -> dict:
        clean_name = self.ensure_member(member_name)
        now = datetime.now().isoformat(timespec="seconds")
        with self._connect() as conn:
            cur = conn.cursor()
            if self.use_pg:
                cur.execute(
                    """
                    INSERT INTO transactions (tx_type, member_name, item, amount, created_at)
                    VALUES ('deposit', %s, 'Deposit', %s, %s) RETURNING id
                    """,
                    (clean_name, float(amount), now),
                )
                tx_id = cur.fetchone()[0]
            else:
                cur.execute(
                    """
                    INSERT INTO transactions (tx_type, member_name, item, amount, created_at)
                    VALUES ('deposit', ?, 'Deposit', ?, ?)
                    """,
                    (clean_name, float(amount), now),
                )
                tx_id = cur.lastrowid
            conn.commit()
        return {"id": tx_id, "type": "deposit", "member": clean_name, "amount": amount}

    def add_expense(
        self, item: str, amount: float, paid_by: Optional[str] = None
    ) -> dict:
        clean_item = item.strip().title()
        clean_by = self.ensure_member(paid_by) if paid_by else "Group Pool"
        now = datetime.now().isoformat(timespec="seconds")
        with self._connect() as conn:
            cur = conn.cursor()
            if self.use_pg:
                cur.execute(
                    """
                    INSERT INTO transactions (tx_type, member_name, item, amount, created_at)
                    VALUES ('expense', %s, %s, %s, %s) RETURNING id
                    """,
                    (clean_by, clean_item, float(amount), now),
                )
                tx_id = cur.fetchone()[0]
            else:
                cur.execute(
                    """
                    INSERT INTO transactions (tx_type, member_name, item, amount, created_at)
                    VALUES ('expense', ?, ?, ?, ?)
                    """,
                    (clean_by, clean_item, float(amount), now),
                )
                tx_id = cur.lastrowid
            conn.commit()
        return {
            "id": tx_id,
            "type": "expense",
            "item": clean_item,
            "by": clean_by,
            "amount": amount,
        }

    def undo_last(self) -> Optional[dict]:
        with self._connect() as conn:
            cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) if self.use_pg else conn.cursor()
            cur.execute("SELECT * FROM transactions ORDER BY id DESC LIMIT 1")
            row = cur.fetchone()
            if not row:
                return None
            row_dict = dict(row)
            p = "%s" if self.use_pg else "?"
            cur.execute(f"DELETE FROM transactions WHERE id = {p}", (row_dict["id"],))
            conn.commit()
            return row_dict

    def get_summary(self) -> dict:
        with self._connect() as conn:
            cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) if self.use_pg else conn.cursor()
            cur.execute("SELECT name FROM members ORDER BY id ASC")
            member_rows = cur.fetchall()
            cur.execute("SELECT * FROM transactions ORDER BY id ASC")
            tx_rows = cur.fetchall()

        deposits_by_member: dict[str, float] = {r["name"]: 0.0 for r in member_rows}
        total_deposit = 0.0
        total_expense = 0.0
        recent_expenses = []

        for tx in tx_rows:
            amt = float(tx["amount"])
            if tx["tx_type"] == "deposit":
                m = tx["member_name"]
                deposits_by_member[m] = deposits_by_member.get(m, 0.0) + amt
                total_deposit += amt
            elif tx["tx_type"] == "expense":
                total_expense += amt
                recent_expenses.append(
                    {
                        "item": tx["item"],
                        "amount": amt,
                        "by": tx["member_name"] or "Group Pool",
                    }
                )

        num_members = max(1, len(deposits_by_member))
        per_head = total_expense / num_members

        members = [
            {"name": name, "deposited": dep, "share": per_head}
            for name, dep in deposits_by_member.items()
        ]

        return {
            "total_deposit": total_deposit,
            "total_expense": total_expense,
            "per_head": per_head,
            "balance": total_deposit - total_expense,
            "members": members,
            "recent_expenses": list(reversed(recent_expenses[-5:])),
        }

    def get_all_transactions(self) -> list[dict]:
        with self._connect() as conn:
            cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) if self.use_pg else conn.cursor()
            cur.execute("SELECT * FROM transactions ORDER BY id DESC")
            return [dict(r) for r in cur.fetchall()]

    def update_transaction(self, tx_id: int, label: str, amount: float) -> bool:
        p = "%s" if self.use_pg else "?"
        with self._connect() as conn:
            cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) if self.use_pg else conn.cursor()
            cur.execute(f"SELECT tx_type FROM transactions WHERE id = {p}", (tx_id,))
            row = cur.fetchone()
            if not row:
                return False
            if row["tx_type"] == "deposit":
                clean = self.ensure_member(label)
                cur.execute(
                    f"UPDATE transactions SET member_name = {p}, amount = {p} WHERE id = {p}",
                    (clean, float(amount), tx_id),
                )
            else:
                cur.execute(
                    f"UPDATE transactions SET item = {p}, amount = {p} WHERE id = {p}",
                    (label.strip().title(), float(amount), tx_id),
                )
            conn.commit()
        return True

    def delete_transaction(self, tx_id: int) -> bool:
        p = "%s" if self.use_pg else "?"
        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute(f"DELETE FROM transactions WHERE id = {p}", (tx_id,))
            conn.commit()
            return cur.rowcount > 0

    def rename_member(self, old_name: str, new_name: str) -> bool:
        clean_new = new_name.strip().title()
        if not clean_new:
            return False
        p = "%s" if self.use_pg else "?"
        with self._connect() as conn:
            cur = conn.cursor()
            if self.use_pg:
                cur.execute(
                    "UPDATE members SET name = %s WHERE name = %s AND NOT EXISTS (SELECT 1 FROM members WHERE name = %s)",
                    (clean_new, old_name, clean_new),
                )
            else:
                cur.execute(
                    "UPDATE OR IGNORE members SET name = ? WHERE name = ?",
                    (clean_new, old_name),
                )
            cur.execute(
                f"UPDATE transactions SET member_name = {p} WHERE member_name = {p}",
                (clean_new, old_name),
            )
            conn.commit()
        return True

    def delete_member(self, name: str) -> bool:
        p = "%s" if self.use_pg else "?"
        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute(
                f"DELETE FROM transactions WHERE member_name = {p} AND tx_type = 'deposit'",
                (name,),
            )
            cur.execute(f"DELETE FROM members WHERE name = {p}", (name,))
            conn.commit()
            return cur.rowcount > 0

    def reset_all(self) -> None:
        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute("DELETE FROM transactions")
            cur.execute("DELETE FROM members")
            conn.commit()
