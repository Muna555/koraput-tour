import sqlite3
from datetime import datetime
from typing import Optional


class HisabEngine:
    """SQLite-backed group expense and deposit manager for Koraput Tour."""

    def __init__(self, db_path: str = "hisab.db"):
        self.db_path = db_path
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS members (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT UNIQUE NOT NULL
                )
                """
            )
            conn.execute(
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

    def ensure_member(self, name: str) -> str:
        clean = name.strip().title()
        with self._connect() as conn:
            conn.execute(
                "INSERT OR IGNORE INTO members (name) VALUES (?)",
                (clean,),
            )
        return clean

    def add_deposit(self, member_name: str, amount: float) -> dict:
        clean_name = self.ensure_member(member_name)
        now = datetime.now().isoformat(timespec="seconds")
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO transactions (tx_type, member_name, item, amount, created_at)
                VALUES ('deposit', ?, 'Deposit', ?, ?)
                """,
                (clean_name, float(amount), now),
            )
            tx_id = cur.lastrowid
        return {"id": tx_id, "type": "deposit", "member": clean_name, "amount": amount}

    def add_expense(
        self, item: str, amount: float, paid_by: Optional[str] = None
    ) -> dict:
        clean_item = item.strip().title()
        clean_by = self.ensure_member(paid_by) if paid_by else "Group Pool"
        now = datetime.now().isoformat(timespec="seconds")
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO transactions (tx_type, member_name, item, amount, created_at)
                VALUES ('expense', ?, ?, ?, ?)
                """,
                (clean_by, clean_item, float(amount), now),
            )
            tx_id = cur.lastrowid
        return {
            "id": tx_id,
            "type": "expense",
            "item": clean_item,
            "by": clean_by,
            "amount": amount,
        }

    def undo_last(self) -> Optional[dict]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM transactions ORDER BY id DESC LIMIT 1"
            ).fetchone()
            if not row:
                return None
            conn.execute("DELETE FROM transactions WHERE id = ?", (row["id"],))
            return dict(row)

    def get_summary(self) -> dict:
        with self._connect() as conn:
            member_rows = conn.execute(
                "SELECT name FROM members ORDER BY id ASC"
            ).fetchall()
            tx_rows = conn.execute(
                "SELECT * FROM transactions ORDER BY id ASC"
            ).fetchall()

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
            {
                "name": name,
                "deposited": dep,
                "share": per_head,
            }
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
            rows = conn.execute(
                "SELECT * FROM transactions ORDER BY id DESC"
            ).fetchall()
        return [dict(r) for r in rows]

    def update_transaction(self, tx_id: int, label: str, amount: float) -> bool:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT tx_type FROM transactions WHERE id = ?", (tx_id,)
            ).fetchone()
            if not row:
                return False
            if row["tx_type"] == "deposit":
                clean = self.ensure_member(label)
                conn.execute(
                    "UPDATE transactions SET member_name = ?, amount = ? WHERE id = ?",
                    (clean, float(amount), tx_id),
                )
            else:
                conn.execute(
                    "UPDATE transactions SET item = ?, amount = ? WHERE id = ?",
                    (label.strip().title(), float(amount), tx_id),
                )
        return True

    def delete_transaction(self, tx_id: int) -> bool:
        with self._connect() as conn:
            cur = conn.execute("DELETE FROM transactions WHERE id = ?", (tx_id,))
            return cur.rowcount > 0

    def rename_member(self, old_name: str, new_name: str) -> bool:
        clean_new = new_name.strip().title()
        if not clean_new:
            return False
        with self._connect() as conn:
            conn.execute(
                "UPDATE OR IGNORE members SET name = ? WHERE name = ?",
                (clean_new, old_name),
            )
            conn.execute(
                "UPDATE transactions SET member_name = ? WHERE member_name = ?",
                (clean_new, old_name),
            )
        return True

    def delete_member(self, name: str) -> bool:
        with self._connect() as conn:
            conn.execute("DELETE FROM transactions WHERE member_name = ? AND tx_type = 'deposit'", (name,))
            cur = conn.execute("DELETE FROM members WHERE name = ?", (name,))
            return cur.rowcount > 0

    def reset_all(self) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM transactions")
            conn.execute("DELETE FROM members")
