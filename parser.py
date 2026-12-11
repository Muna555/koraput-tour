import re
from typing import Optional


DEPOSIT_KEYWORDS = (
    "deila",
    "dela",
    "deichi",
    "paid",
    "deposit",
    "jama",
    "gave",
)

EXPENSE_KEYWORDS = (
    "kinili",
    "kina",
    "add kara",
    "add",
    "kharcha",
    "expense",
    "spent",
    "bill",
    "bhada",
    "advance",
    "rent",
    "booking",
    "ticket",
    "hotel",
)


def parse_message(text: str) -> Optional[dict]:
    """
    Parse an Odia/English WhatsApp message into a structured hisab action.
    Returns None if the message is normal chat and not a hisab command/entry.
    """
    if not text or not text.strip():
        return None

    clean = text.strip()
    lower = clean.lower()

    # 1. Direct commands
    if lower in ("hisab", "/hisab", "status", "summary", "hisab dekha"):
        return {"action": "summary"}
    if lower in ("undo", "/undo", "bhul hela", "cancel last"):
        return {"action": "undo"}
    if lower in ("help", "/help", "hisab help"):
        return {"action": "help"}

    # Must contain a number (amount) to be a financial entry
    amt_match = re.search(r"(\d+(?:\.\d+)?)", clean)
    if not amt_match:
        return None

    amount = float(amt_match.group(1))
    if amount <= 0:
        return None

    # Extract text before the number as the subject (member or item)
    before_num = clean[: amt_match.start()].strip()
    after_num = clean[amt_match.end() :].strip().lower()

    # Check deposit keywords
    if any(kw in lower for kw in DEPOSIT_KEYWORDS):
        # Clean filler words like "nijara", "extra"
        name = re.sub(
            r"\b(nijara|extra|rupees|rs|inr)\b", "", before_num, flags=re.IGNORECASE
        ).strip()
        if not name:
            return None
        return {"action": "deposit", "member": name, "amount": amount}

    # Check expense keywords OR fallback "<item> <amount>"
    if any(kw in lower for kw in EXPENSE_KEYWORDS) or before_num:
        item = re.sub(
            r"\b(for|rupees|rs|inr|add|kara)\b", "", before_num, flags=re.IGNORECASE
        ).strip()
        if not item:
            item = "Misc Expense"
        # Optional "by <name>" at the end
        by_match = re.search(r"\bby\s+([a-zA-Z\s]+)$", after_num)
        paid_by = by_match.group(1).strip() if by_match else None
        return {"action": "expense", "item": item, "amount": amount, "by": paid_by}

    return None
