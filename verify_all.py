import os
import tempfile
from hisab_engine import HisabEngine
from parser import parse_message
from dashboard_gen import generate_hisab_card


def test_parser() -> None:
    assert parse_message("Bipini 1000 deila") == {
        "action": "deposit",
        "member": "Bipini",
        "amount": 1000.0,
    }
    assert parse_message("Muna Bhai nijara 500 extra deila") == {
        "action": "deposit",
        "member": "Muna Bhai",
        "amount": 500.0,
    }
    assert parse_message("Ration 2500 kinili") == {
        "action": "expense",
        "item": "Ration",
        "amount": 2500.0,
        "by": None,
    }
    assert parse_message("Chicken 3000 add kara") == {
        "action": "expense",
        "item": "Chicken",
        "amount": 3000.0,
        "by": None,
    }
    assert parse_message("gadi bhada advance 3000") == {
        "action": "expense",
        "item": "gadi bhada advance",
        "amount": 3000.0,
        "by": None,
    }
    assert parse_message("hisab") == {"action": "summary"}
    assert parse_message("undo") == {"action": "undo"}
    assert parse_message("Kana khabara bhai?") is None
    print("GATE 1 PASSED: Message Parser")


def test_engine_and_dashboard() -> None:
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = os.path.join(tmpdir, "test_hisab.db")
        card_path = os.path.join(tmpdir, "test_card.png")

        engine = HisabEngine(db_path)
        engine.add_deposit("Bipini", 3000)
        engine.add_deposit("Muna Bhai", 2000)
        engine.add_expense("Ration", 2500, paid_by="Bipini")
        engine.add_expense("Chicken", 1500, paid_by="Muna Bhai")

        summary = engine.get_summary()
        assert summary["total_deposit"] == 5000.0
        assert summary["total_expense"] == 4000.0
        assert summary["per_head"] == 2000.0
        assert summary["balance"] == 1000.0
        assert len(summary["members"]) == 2

        removed = engine.undo_last()
        assert removed is not None
        assert removed["item"] == "Chicken"
        assert engine.get_summary()["total_expense"] == 2500.0

        out = generate_hisab_card(
            title="KORAPUT TOUR - TEST",
            subtitle="Verification Card",
            total_deposit=summary["total_deposit"],
            total_expense=summary["total_expense"],
            members=summary["members"],
            recent_expenses=summary["recent_expenses"],
            output_path=card_path,
        )
        assert os.path.exists(out) and os.path.getsize(out) > 1000
        print("GATE 2 PASSED: Hisab Engine & Dashboard Card")


def test_web_app() -> None:
    from app import app, ADMIN_PIN

    client = app.test_client()
    # 1. Public view loads
    r = client.get("/")
    assert r.status_code == 200
    assert b"KORAPUT TOUR - LIVE HISAB" in r.data

    # 2. Admin login works
    r = client.post("/login", data={"pin": ADMIN_PIN}, follow_redirects=True)
    assert r.status_code == 200
    assert b"Admin mode unlocked!" in r.data

    # 3. Add deposit & expense via web form
    r = client.post("/add", data={"text": "Bipini 1000 deila"}, follow_redirects=True)
    assert r.status_code == 200
    assert b"Added Deposit: Bipini" in r.data

    r = client.post("/add", data={"text": "gadi bhada advance 3000"}, follow_redirects=True)
    assert r.status_code == 200
    assert b"Added Expense:" in r.data

    # 4. Download PNG card works
    r = client.get("/card.png")
    assert r.status_code == 200
    assert len(r.data) > 1000

    # 5. Undo works
    r = client.get("/undo", follow_redirects=True)
    assert r.status_code == 200
    assert b"Undone:" in r.data
    r = client.get("/undo", follow_redirects=True)
    assert r.status_code == 200
    print("GATE 3 PASSED: Web App (Public View, Admin Login, Add, Card PNG, Undo)")


if __name__ == "__main__":
    test_parser()
    test_engine_and_dashboard()
    test_web_app()
    print("ALL GATES PASSED (Exit Code 0)")
