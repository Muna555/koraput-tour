import os
from flask import Flask, render_template_string, request, redirect, url_for, session, send_file

from hisab_engine import HisabEngine
from dashboard_gen import generate_hisab_card

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "koraput-tour-secret-2026")
ADMIN_PIN = os.environ.get("ADMIN_PIN", "3467")

engine = HisabEngine("hisab.db")

HTML_TEMPLATE = """
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Koraput Tour - Live Hisab</title>
  <style>
    body { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; background: #f1f5f9; margin: 0; padding: 0; color: #1e293b; font-size: 16px; }
    .header { background: #075e54; color: #fff; padding: 20px 16px; text-align: center; }
    .header h1 { margin: 0; font-size: 24px; }
    .header p { margin: 6px 0 0; font-size: 14px; color: #d1fae5; }
    .container { max-width: 680px; width: 100%; box-sizing: border-box; margin: 14px auto; padding: 0 12px 50px; }
    .grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; margin-bottom: 16px; }
    .card { background: #fff; border-radius: 12px; padding: 14px; box-shadow: 0 1px 3px rgba(0,0,0,0.08); margin-bottom: 12px; }
    .lbl { font-size: 12px; font-weight: 700; color: #64748b; text-transform: uppercase; }
    .val { font-size: 20px; font-weight: 800; margin-top: 4px; }
    .green { color: #16a34a; }
    .red { color: #dc2626; }
    .blue { color: #2563eb; }
    .sec-title { font-size: 17px; font-weight: 800; margin: 20px 0 10px; color: #334155; }
    .member-row { background: #fff; border-radius: 12px; padding: 14px; margin-bottom: 10px; box-shadow: 0 1px 2px rgba(0,0,0,0.06); }
    .member-top { display: flex; justify-content: space-between; align-items: center; font-weight: 700; font-size: 18px; }
    .member-sub { font-size: 14px; color: #64748b; margin-top: 4px; }
    .bar-bg { background: #e2e8f0; height: 10px; border-radius: 6px; margin-top: 10px; overflow: hidden; }
    .bar-fill { height: 100%; border-radius: 6px; }
    .badge { padding: 4px 10px; border-radius: 8px; font-size: 15px; font-weight: 700; }
    .badge-g { background: #dcfce7; color: #16a34a; }
    .badge-r { background: #fee2e2; color: #dc2626; }
    .exp-row { display: flex; justify-content: space-between; padding: 10px 0; border-bottom: 1px solid #f1f5f9; font-size: 16px; }
    .exp-row:last-child { border-bottom: none; }
    .btn { display: inline-block; background: #075e54; color: #fff; border: none; padding: 12px 18px; border-radius: 8px; font-weight: 700; cursor: pointer; text-decoration: none; font-size: 15px; }
    .btn-red { background: #dc2626; }
    .btn-sec { background: #475569; }
    .btn-sm { padding: 8px 12px; font-size: 13px; }
    input[type="text"], input[type="number"], input[type="password"] { width: 100%; box-sizing: border-box; padding: 12px; border: 1px solid #cbd5e1; border-radius: 8px; font-size: 16px; margin-bottom: 10px; }
    .msg { padding: 12px; border-radius: 8px; margin-bottom: 12px; font-size: 15px; font-weight: 600; background: #dbeafe; color: #1e40af; }
    .tabs { display: flex; gap: 6px; flex-wrap: wrap; margin-bottom: 14px; border-bottom: 2px solid #e2e8f0; padding-bottom: 10px; }
    .tab-btn { background: #e2e8f0; color: #334155; border: none; padding: 10px 14px; border-radius: 8px; font-weight: 700; font-size: 14px; cursor: pointer; }
    .tab-btn.active { background: #075e54; color: #fff; }
    .tab-pane { display: none; }
    .tab-pane.active { display: block; }
    .inline-form { display: flex; gap: 6px; align-items: center; margin-bottom: 8px; flex-wrap: wrap; }
    .inline-form input { margin-bottom: 0; flex: 1; min-width: 100px; }
  </style>
</head>
<body>
  <div class="header">
    <h1>KORAPUT TOUR - LIVE HISAB</h1>
    <p>{{ summary.members|length }} Members | Auto-updated Group Dashboard</p>
  </div>

  <div class="container">
    {% if message %}
      <div class="msg">{{ message }}</div>
    {% endif %}

    <div class="grid">
      <div class="card" style="margin-bottom:0;">
        <div class="lbl">Total Deposit</div>
        <div class="val green">Rs. {{ "{:,.0f}".format(summary.total_deposit) }}</div>
      </div>
      <div class="card" style="margin-bottom:0;">
        <div class="lbl">Total Expense</div>
        <div class="val red">Rs. {{ "{:,.0f}".format(summary.total_expense) }}</div>
      </div>
      <div class="card" style="margin-bottom:0;">
        <div class="lbl">Per Head</div>
        <div class="val blue">Rs. {{ "{:,.0f}".format(summary.per_head) }}</div>
      </div>
    </div>

    {% if is_admin %}
      <div class="card" style="border: 2px solid #075e54;">
        <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:10px;">
          <span class="lbl" style="color:#075e54;">Admin Panel (Sudarsan Bhai)</span>
          <a href="{{ url_for('logout') }}" class="btn btn-sec btn-sm">Lock Admin</a>
        </div>

        <div class="tabs">
          <button type="button" class="tab-btn active" onclick="openTab('tab-add-item', this)">+ Add Item</button>
          <button type="button" class="tab-btn" onclick="openTab('tab-add-member', this)">+ Add Member</button>
          <button type="button" class="tab-btn" onclick="openTab('tab-edit-items', this)">Edit Items</button>
          <button type="button" class="tab-btn" onclick="openTab('tab-edit-members', this)">Edit Members</button>
        </div>

        <!-- Tab 1: Add Item -->
        <div id="tab-add-item" class="tab-pane active">
          <form method="POST" action="{{ url_for('add_item') }}">
            <input type="text" name="item" placeholder="Item Name (e.g. Gadi Bhada Advance, Chicken)" required />
            <input type="number" step="any" name="amount" placeholder="Amount (Rs.)" required />
            <input type="text" name="paid_by" placeholder="Paid By (Optional, leave blank for Group Pool)" />
            <button type="submit" class="btn">Add Expense Item</button>
          </form>
        </div>

        <!-- Tab 2: Add Member -->
        <div id="tab-add-member" class="tab-pane">
          <form method="POST" action="{{ url_for('add_member') }}">
            <input type="text" name="member" placeholder="Member Name (e.g. Bipini, Muna Bhai)" required />
            <input type="number" step="any" name="amount" placeholder="Deposit Amount (Rs., e.g. 1000 or 0)" value="0" required />
            <button type="submit" class="btn">Add Member / Deposit</button>
          </form>
        </div>

        <!-- Tab 3: Edit Items -->
        <div id="tab-edit-items" class="tab-pane">
          {% for tx in transactions %}
            <form method="POST" action="{{ url_for('edit_tx', tx_id=tx.id) }}" class="inline-form">
              <span style="font-size:11px; font-weight:700; color:#64748b; width:55px;">{{ tx.tx_type|upper }}</span>
              <input type="text" name="label" value="{{ tx.member_name if tx.tx_type == 'deposit' else tx.item }}" required />
              <input type="number" step="any" name="amount" value="{{ tx.amount|int if tx.amount == tx.amount|int else tx.amount }}" style="max-width:100px;" required />
              <button type="submit" class="btn btn-sm">Save</button>
              <a href="{{ url_for('delete_tx', tx_id=tx.id) }}" class="btn btn-red btn-sm">Del</a>
            </form>
          {% else %}
            <div style="color:#64748b; font-size:13px;">No entries to edit yet.</div>
          {% endfor %}
        </div>

        <!-- Tab 4: Edit Members -->
        <div id="tab-edit-members" class="tab-pane">
          {% for m in summary.members %}
            <form method="POST" action="{{ url_for('rename_member') }}" class="inline-form">
              <input type="hidden" name="old_name" value="{{ m.name }}" />
              <input type="text" name="new_name" value="{{ m.name }}" required />
              <button type="submit" class="btn btn-sm">Rename</button>
              <a href="{{ url_for('delete_member', name=m.name) }}" class="btn btn-red btn-sm">Del</a>
            </form>
          {% else %}
            <div style="color:#64748b; font-size:13px;">No members to edit yet.</div>
          {% endfor %}
        </div>
      </div>
    {% endif %}

    <div class="sec-title">MEMBER-WISE HISAB</div>
    {% for m in summary.members %}
      {% set net = m.deposited - m.share %}
      {% set pct = (m.deposited / max_amt * 100) if max_amt > 0 else 5 %}
      <div class="member-row">
        <div class="member-top">
          <span>{{ m.name }}</span>
          <span class="badge {{ 'badge-g' if net >= 0 else 'badge-r' }}">
            {{ '+' if net >= 0 else '-' }}Rs. {{ "{:,.0f}".format(net|abs) }}
          </span>
        </div>
        <div class="member-sub">Paid: Rs. {{ "{:,.0f}".format(m.deposited) }} | Share: Rs. {{ "{:,.0f}".format(m.share) }}</div>
        <div class="bar-bg">
          <div class="bar-fill" style="width: {{ [pct, 5]|max }}%; background: {{ '#16a34a' if net >= 0 else '#dc2626' }};"></div>
        </div>
      </div>
    {% else %}
      <div class="card">No members yet. Admin can add members above.</div>
    {% endfor %}

    <div class="sec-title">RECENT EXPENSES</div>
    <div class="card">
      {% for e in summary.recent_expenses %}
        <div class="exp-row">
          <span>• {{ e.item }} ({{ e.by }})</span>
          <strong class="red">Rs. {{ "{:,.0f}".format(e.amount) }}</strong>
        </div>
      {% else %}
        <div style="color:#64748b; font-size:14px;">No expenses recorded yet.</div>
      {% endfor %}
    </div>

    <div style="margin-top: 16px;">
      <a href="{{ url_for('download_card') }}" class="btn">Download WhatsApp Card (PNG)</a>
    </div>

    {% if not is_admin %}
      <div class="card" style="margin-top: 20px;">
        <div class="lbl" style="margin-bottom: 6px;">Admin Login (Only for Editing)</div>
        <form method="POST" action="{{ url_for('login') }}" style="display:flex; gap:8px;">
          <input type="password" name="pin" placeholder="Enter Admin PIN" style="margin-bottom:0;" required />
          <button type="submit" class="btn btn-sec">Unlock</button>
        </form>
      </div>
    {% endif %}
  </div>

  <script>
    function openTab(tabId, btn) {
      document.querySelectorAll('.tab-pane').forEach(el => el.classList.remove('active'));
      document.querySelectorAll('.tab-btn').forEach(el => el.classList.remove('active'));
      document.getElementById(tabId).classList.add('active');
      btn.classList.add('active');
    }
  </script>
</body>
</html>
"""


@app.route("/")
def index():
    summary = engine.get_summary()
    max_amt = max([max(m["deposited"], m["share"], 1) for m in summary["members"]] + [1])
    msg = session.pop("msg", None)
    transactions = engine.get_all_transactions() if session.get("is_admin") else []
    return render_template_string(
        HTML_TEMPLATE,
        summary=summary,
        max_amt=max_amt,
        is_admin=session.get("is_admin", False),
        message=msg,
        transactions=transactions,
    )


@app.route("/login", methods=["POST"])
def login():
    if request.form.get("pin") == ADMIN_PIN:
        session["is_admin"] = True
        session["msg"] = "Admin mode unlocked!"
    else:
        session["msg"] = "Wrong PIN!"
    return redirect(url_for("index"))


@app.route("/logout")
def logout():
    session.pop("is_admin", None)
    session["msg"] = "Admin mode locked."
    return redirect(url_for("index"))


@app.route("/add_item", methods=["POST"])
def add_item():
    if not session.get("is_admin"):
        return redirect(url_for("index"))
    item = request.form.get("item", "").strip()
    amount = float(request.form.get("amount", 0))
    paid_by = request.form.get("paid_by", "").strip() or None
    if item and amount > 0:
        res = engine.add_expense(item, amount, paid_by=paid_by)
        session["msg"] = f"Added Expense: {res['item']} Rs. {res['amount']:,.0f}"
    return redirect(url_for("index"))


@app.route("/add_member", methods=["POST"])
def add_member():
    if not session.get("is_admin"):
        return redirect(url_for("index"))
    member = request.form.get("member", "").strip()
    amount = float(request.form.get("amount", 0))
    if member:
        if amount > 0:
            res = engine.add_deposit(member, amount)
            session["msg"] = f"Added Member & Deposit: {res['member']} +Rs. {res['amount']:,.0f}"
        else:
            clean = engine.ensure_member(member)
            session["msg"] = f"Added Member: {clean}"
    return redirect(url_for("index"))


@app.route("/edit_tx/<int:tx_id>", methods=["POST"])
def edit_tx(tx_id: int):
    if not session.get("is_admin"):
        return redirect(url_for("index"))
    label = request.form.get("label", "").strip()
    amount = float(request.form.get("amount", 0))
    if label and amount >= 0:
        engine.update_transaction(tx_id, label, amount)
        session["msg"] = f"Updated entry #{tx_id}!"
    return redirect(url_for("index"))


@app.route("/delete_tx/<int:tx_id>")
def delete_tx(tx_id: int):
    if not session.get("is_admin"):
        return redirect(url_for("index"))
    engine.delete_transaction(tx_id)
    session["msg"] = f"Deleted entry #{tx_id}!"
    return redirect(url_for("index"))


@app.route("/rename_member", methods=["POST"])
def rename_member():
    if not session.get("is_admin"):
        return redirect(url_for("index"))
    old_name = request.form.get("old_name", "").strip()
    new_name = request.form.get("new_name", "").strip()
    if old_name and new_name:
        engine.rename_member(old_name, new_name)
        session["msg"] = f"Renamed {old_name} -> {new_name}"
    return redirect(url_for("index"))


@app.route("/delete_member/<name>")
def delete_member(name: str):
    if not session.get("is_admin"):
        return redirect(url_for("index"))
    engine.delete_member(name)
    session["msg"] = f"Deleted member: {name}"
    return redirect(url_for("index"))


@app.route("/card.png")
def download_card():
    summary = engine.get_summary()
    out = generate_hisab_card(
        title="KORAPUT TOUR - HISAB",
        subtitle=f"Live Group Summary  |  {len(summary['members'])} Members",
        total_deposit=summary["total_deposit"],
        total_expense=summary["total_expense"],
        members=summary["members"],
        recent_expenses=summary["recent_expenses"],
        output_path="live_hisab_card.png",
    )
    return send_file(out, mimetype="image/png", as_attachment=True, download_name="koraput_hisab.png")


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=False)
