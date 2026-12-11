from PIL import Image, ImageDraw, ImageFont
import os


def _load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    """Load bundled Nirmala Odia+English font first, then system fallbacks."""
    base_dir = os.path.dirname(os.path.abspath(__file__))
    candidates = (
        [
            os.path.join(base_dir, "fonts", "NirmalaB.ttf"),
            "C:/Windows/Fonts/NirmalaB.ttf",
            "C:/Windows/Fonts/segoeuib.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        ]
        if bold
        else [
            os.path.join(base_dir, "fonts", "Nirmala.ttf"),
            "C:/Windows/Fonts/Nirmala.ttf",
            "C:/Windows/Fonts/segoeui.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        ]
    )
    for path in candidates:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def generate_hisab_card(
    title: str,
    subtitle: str,
    total_deposit: float,
    total_expense: float,
    members: list[dict],
    recent_expenses: list[dict],
    output_path: str = "sample_whatsapp_card.png",
) -> str:
    """
    Generate a clean, mobile-friendly WhatsApp Dashboard PNG card.

    members: list of dicts with keys: name, deposited, share
    recent_expenses: list of dicts with keys: item, amount, by
    """
    width = 800
    row_height = 72
    expense_row_height = 38
    header_h = 110
    summary_h = 130
    members_header_h = 50
    members_h = len(members) * row_height + 20
    expenses_header_h = 50
    expenses_h = max(1, len(recent_expenses)) * expense_row_height + 30
    footer_h = 55

    height = (
        header_h
        + summary_h
        + members_header_h
        + members_h
        + expenses_header_h
        + expenses_h
        + footer_h
    )

    # Colors
    bg_color = (242, 245, 248)
    header_bg = (7, 94, 84)  # WhatsApp dark teal
    card_bg = (255, 255, 255)
    text_dark = (30, 41, 59)
    text_muted = (100, 116, 139)
    green = (22, 163, 74)
    green_light = (220, 252, 231)
    red = (220, 38, 38)
    red_light = (254, 226, 226)
    blue = (37, 99, 235)
    bar_bg = (226, 232, 240)
    border_color = (226, 232, 240)

    img = Image.new("RGB", (width, height), bg_color)
    draw = ImageDraw.Draw(img)

    # Fonts (large, crisp, mobile-readable)
    f_title = _load_font(34, bold=True)
    f_sub = _load_font(20, bold=False)
    f_card_lbl = _load_font(16, bold=True)
    f_card_val = _load_font(28, bold=True)
    f_sec_hdr = _load_font(22, bold=True)
    f_name = _load_font(24, bold=True)
    f_small = _load_font(17, bold=False)
    f_badge = _load_font(19, bold=True)

    # 1. Header
    draw.rectangle([0, 0, width, header_h], fill=header_bg)
    draw.text((30, 22), title, font=f_title, fill=(255, 255, 255))
    draw.text((30, 64), subtitle, font=f_sub, fill=(209, 250, 229))

    # 2. Summary Cards (3 boxes)
    y = header_h + 20
    box_w = (width - 80) // 3
    box_h = 90
    balance = total_deposit - total_expense
    per_head = total_expense / max(1, len(members))

    summaries = [
        ("TOTAL DEPOSIT", f"Rs. {total_deposit:,.0f}", green),
        ("TOTAL EXPENSE", f"Rs. {total_expense:,.0f}", red),
        ("PER HEAD / BAL", f"Rs. {per_head:,.0f} | {balance:+,.0f}", blue),
    ]

    for i, (lbl, val, col) in enumerate(summaries):
        bx = 25 + i * (box_w + 15)
        draw.rounded_rectangle(
            [bx, y, bx + box_w, y + box_h],
            radius=12,
            fill=card_bg,
            outline=border_color,
            width=1,
        )
        draw.text((bx + 16, y + 14), lbl, font=f_card_lbl, fill=text_muted)
        draw.text((bx + 16, y + 42), val, font=f_card_val, fill=col)

    # 3. Members Section
    y += box_h + 25
    draw.text((30, y), "MEMBER-WISE HISAB", font=f_sec_hdr, fill=text_dark)
    y += 38

    max_amt = max([max(m["deposited"], m["share"], 1) for m in members] + [1])

    for m in members:
        card_x1, card_x2 = 25, width - 25
        draw.rounded_rectangle(
            [card_x1, y, card_x2, y + row_height - 10],
            radius=10,
            fill=card_bg,
            outline=border_color,
            width=1,
        )

        name = m["name"]
        dep = m["deposited"]
        share = m["share"]
        net = dep - share

        draw.text((card_x1 + 16, y + 10), name, font=f_name, fill=text_dark)
        draw.text(
            (card_x1 + 16, y + 36),
            f"Paid: Rs. {dep:,.0f}  |  Share: Rs. {share:,.0f}",
            font=f_small,
            fill=text_muted,
        )

        # Progress bar
        bar_x1 = 360
        bar_x2 = 575
        bar_y1 = y + 24
        bar_y2 = y + 38
        draw.rounded_rectangle([bar_x1, bar_y1, bar_x2, bar_y2], radius=7, fill=bar_bg)

        fill_ratio = min(1.0, max(0.05, dep / max_amt))
        fill_x2 = int(bar_x1 + (bar_x2 - bar_x1) * fill_ratio)
        bar_col = green if net >= 0 else red
        draw.rounded_rectangle([bar_x1, bar_y1, fill_x2, bar_y2], radius=7, fill=bar_col)

        # Net badge
        badge_text = f"+Rs. {net:,.0f}" if net >= 0 else f"-Rs. {abs(net):,.0f}"
        badge_bg = green_light if net >= 0 else red_light
        badge_fg = green if net >= 0 else red
        draw.rounded_rectangle(
            [595, y + 14, width - 40, y + 48],
            radius=8,
            fill=badge_bg,
        )
        draw.text((612, y + 21), badge_text, font=f_badge, fill=badge_fg)

        y += row_height

    # 4. Recent Expenses Section
    y += 12
    draw.text((30, y), "RECENT EXPENSES", font=f_sec_hdr, fill=text_dark)
    y += 38

    exp_box_h = max(1, len(recent_expenses)) * expense_row_height + 16
    draw.rounded_rectangle(
        [25, y, width - 25, y + exp_box_h],
        radius=10,
        fill=card_bg,
        outline=border_color,
        width=1,
    )

    ey = y + 12
    for exp in recent_expenses:
        draw.text(
            (42, ey),
            f"• {exp['item']}  (by {exp['by']})",
            font=f_sub,
            fill=text_dark,
        )
        amt_str = f"Rs. {exp['amount']:,.0f}"
        draw.text((width - 150, ey), amt_str, font=f_badge, fill=red)
        ey += expense_row_height

    # 5. Footer
    y += exp_box_h + 18
    draw.text(
        (30, y),
        "Auto-generated by Koraput Tour WhatsApp Hisab Bot",
        font=f_small,
        fill=text_muted,
    )

    img.save(output_path)
    return os.path.abspath(output_path)


if __name__ == "__main__":
    sample_members = [
        {"name": "Bipini", "deposited": 3000, "share": 1875},
        {"name": "Muna Bhai", "deposited": 2500, "share": 1875},
        {"name": "Sudarsan", "deposited": 1500, "share": 1875},
        {"name": "Rakesh", "deposited": 500, "share": 1875},
    ]
    sample_expenses = [
        {"item": "Ration & Groceries", "amount": 2500, "by": "Bipini"},
        {"item": "Chicken & Masala", "amount": 3000, "by": "Muna Bhai"},
        {"item": "Vehicle Fuel", "amount": 2000, "by": "Sudarsan"},
    ]
    out = generate_hisab_card(
        title="KORAPUT TOUR - HISAB",
        subtitle="Live Group Summary  |  4 Members",
        total_deposit=7500,
        total_expense=7500,
        members=sample_members,
        recent_expenses=sample_expenses,
        output_path="sample_whatsapp_card.png",
    )
    print(f"Generated: {out}")
