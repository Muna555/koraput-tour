import os
from flask import Flask, render_template_string, request, redirect, url_for, session, send_file

from hisab_engine import HisabEngine
from parser import parse_message
from dashboard_gen import generate_hisab_card

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "koraput-tour-secret-2026")
ADMIN_PIN = os.environ.get("ADMIN_PIN", "1234")

engine = HisabEngine("hisab.db")

HTML_TEMPLATE = """
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Koraput Tour - Live Hisab</title>
  <style>
    body { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; background: #f1f5f9; margin: 0; padding: 0; color: #1e293b; }
    .header { background: #075e54; color: #fff; padding: 18px 16px; text-align: center; }
    .header h1 { margin: 0; font-size: 22px; }
    .header p { margin: 4px 0 0; font-size: 13px; color: #d1fae5; }
    .container { max-width: 640px; margin: 16px auto; padding: 0 12px 40px; }
    .grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 10px; margin-bottom: 16px; }
    .card { background: #fff; border-radius: 12px; padding: 12px; box-shadow: 0 1px 3px rgba(0,0,0,0.08); }
    .lbl { font-size: 11px; font-weight: 700; color: #64748b; text-transform: uppercase; }
    .val { font-size: 18px; font-weight: 800; margin-top: 4px; }
    .green { color: #16a34a; }
    .red { color: #dc2626; }
    .blue { color: #2563eb; }
    .sec-title { font-size: 15px; font-weight: 700; margin: 18px 0 8px; color: #334155; }
    .member-row { background: #fff; border-radius: 10px; padding: 12px; margin-bottom: 8px; box-shadow: 0 1px 2px rgba(0,0,0,0.06); }
    .member-top { display: flex; justify-content: space-between; align-items: center; font-weight: 700; }
    .member-sub { font-size: 12px; color: #64748b; margin-top: 2px; }
    .bar-bg { background: #e2e8f0; height: 8px; border-radius: 6px; margin-top: 8px; overflow: hidden; }
    .bar-fill { height: 100%; border-radius: 6px; }
    .badge { padding: 3px 8px; border-radius: 6px; font-size: 13px; font-weight: 700; }
    .badge-g { background: #dcfce7; color: #16a34a; }
    .badge-r { background: #fee2e2; color: #dc2626; }
    .exp-row { display: flex; justify-content: space-between; padding: 8px 0; border-bottom: 1px solid #f1f5f9; font-size: 14px; }
    .exp-row:last-child { border-bottom: none; }
    .btn { display: inline-block; background: #075e54; color: #fff; border: none; padding: 10px 16px; border-radius: 8px; font-weight: 600; cursor: pointer; text-decoration: none; font-size: 14px; }
    .btn-red { background: #dc2626; }
    .btn-sec { background: #475569; }
    input[type="text"], input[type="password"] { width: 100%; box-sizing: border-box; padding: 10px 12px; border: 1px solid #cbd5e1; border-radius: 8px; font-size: 15px; margin-bottom: 8px; }
    .msg { padding: 10px; border-radius: 8px; margin-bottom: 12px; font-size: 14px; font-weight: 600; background: #dbeafe; color: #1e40af; }
    .actions { display: flex; gap: 8px; flex-wrap: wrap; margin-top: 8px; }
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
      <div class="card">
        <div class="lbl">Total Deposit</div>
        <div class="val green">Rs. {{ "{:,.0f}".format(summary.total_deposit) }}</div>
      </div>
      <div class="card">
        <div class="lbl">Total Expense</div>
        <div class="val red">Rs. {{ "{:,.0f}".format(summary.total_expense) }}</div>
      </div>
      <div class="card">
        <div class="lbl">Per Head</div>
        <div class="val blue">Rs. {{ "{:,.0f}".format(summary.per_head) }}</div>
      </div>
    </div>

    {% if is_admin %}
      <div class="card" style="margin-bottom: 16px; border: 2px solid #075e54;">
        <div class="lbl" style="margin-bottom: 8px; color: #075e54;">Admin Edit Mode (Sudarsan Bhai)</div>
        <form method="POST" action="{{ url_for('add_entry') }}">
          <input type="text" name="text" placeholder="e.g. Bipini 1000 deila  OR  gadi bhada advance 3000" required />
          <div class="actions">
            <button type="submit" class="btn">Add Entry</button>
            <a href="{{ url_for('undo_entry') }}" class="btn btn-red">Undo Last</a>
            <a href="{{ url_for('logout') }}" class="btn btn-sec">Lock Admin</a>
          </div>
        </form>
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
      <div class="card">No members yet. Admin can add entries above.</div>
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

    <div class="actions" style="margin-top: 16px;">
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
</body>
</html>
"""


@app.route("/")
def index():
    summary = engine.get_summary()
    max_amt = max([max(m["deposited"], m["share"], 1) for m in summary["members"]] + [1])
    msg = session.pop("msg", None)
    return render_template_string(
        HTML_TEMPLATE,
        summary=summary,
        max_amt=max_amt,
        is_admin=session.get("is_admin", False),
        message=msg,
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


@app.route("/add", methods=["POST"])
def add_entry():
    if not session.get("is_admin"):
        return redirect(url_for("index"))
    text = request.form.get("text", "").strip()
    parsed = parse_message(text)
    if not parsed:
        session["msg"] = f"Could not understand: '{text}'. Try 'Bipini 1000 deila' or 'gadi bhada advance 3000'."
    elif parsed["action"] == "deposit":
        res = engine.add_deposit(parsed["member"], parsed["amount"])
        session["msg"] = f"Added Deposit: {res['member']} +Rs. {res['amount']:,.0f}"
    elif parsed["action"] == "expense":
        res = engine.add_expense(parsed["item"], parsed["amount"], paid_by=parsed.get("by"))
        session["msg"] = f"Added Expense: {res['item']} Rs. {res['amount']:,.0f}"
    return redirect(url_for("index"))


@app.route("/undo")
def undo_entry():
    if not session.get("is_admin"):
        return redirect(url_for("index"))
    removed = engine.undo_last()
    session["msg"] = f"Undone: {removed['item']} (Rs. {removed['amount']:,.0f})" if removed else "Nothing to undo."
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
