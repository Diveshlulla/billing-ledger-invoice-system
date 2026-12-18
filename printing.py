import base64
import html
import os
import subprocess
import sys
import tempfile
import webbrowser
from datetime import datetime
from pathlib import Path


def get_printed_invoices_dir():
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent / "ankita_traders_data" / "printed_invoices"
    return Path(__file__).resolve().parent / "ankita_traders_data" / "printed_invoices"


PRINTED_DIR = get_printed_invoices_dir()


def get_asset_path(filename):
    # Handle both normal python runs and PyInstaller bundle paths
    base_dir = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    return base_dir / "assets" / filename


def get_logo_data_uri(filename="ankita_logo.png"):
    logo_file = get_asset_path(filename)
    if logo_file.exists():
        b64 = base64.b64encode(logo_file.read_bytes()).decode("ascii")
        return f"data:image/png;base64,{b64}"
    return ""


# Keep alias in case any older code imports _get_logo_data_uri
_get_logo_data_uri = get_logo_data_uri


ONES = [
    "", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine",
    "Ten", "Eleven", "Twelve", "Thirteen", "Fourteen", "Fifteen", "Sixteen",
    "Seventeen", "Eighteen", "Nineteen",
]
TENS = [
    "", "", "Twenty", "Thirty", "Forty", "Fifty", "Sixty", "Seventy", "Eighty", "Ninety",
]


def two_digit_words(num):
    if num < 20:
        return ONES[num]
    tens_digit, ones_digit = divmod(num, 10)
    if ones_digit:
        return f"{TENS[tens_digit]} {ONES[ones_digit]}"
    return TENS[tens_digit]


def number_to_indian_words(num):
    if num == 0:
        return "Zero"
    words = []

    crore, num = divmod(num, 10_000_000)
    if crore:
        words.append(f"{number_to_indian_words(crore)} Crore")

    lakh, num = divmod(num, 100_000)
    if lakh:
        words.append(f"{two_digit_words(lakh)} Lakh")

    thousand, num = divmod(num, 1_000)
    if thousand:
        words.append(f"{two_digit_words(thousand)} Thousand")

    hundred, num = divmod(num, 100)
    if hundred:
        words.append(f"{ONES[hundred]} Hundred")

    if num:
        words.append(two_digit_words(num))

    return " ".join(words)


def amount_in_words(amount, currency="₹"):
    rounded = round(max(0.0, float(amount)), 2)
    rupees = int(rounded)
    paise = int(round((rounded - rupees) * 100))

    sub_label = "Paise" if currency in ("₹", "Rs", "Rs.", "INR", "") else "Cents"
    text = number_to_indian_words(rupees)
    if paise > 0:
        text += f" and {two_digit_words(paise)} {sub_label}"
    return f"{text} Only"


def format_qty(qty):
    if float(qty).is_integer():
        return str(int(qty))
    return f"{qty:.2f}"


def format_display_date(date_str):
    try:
        return datetime.strptime(date_str.strip(), "%Y-%m-%d").strftime("%d/%m/%Y")
    except ValueError:
        return date_str


def build_invoice_copy_html(
    company_name,
    company_address,
    company_phone,
    invoice_no,
    date_display,
    customer_name,
    business_name,
    mobile_no,
    address,
    rows_html,
    total_display,
    words_text,
    lr_no="",
    transport_name="",
    note="",
):
    logo_uri = get_logo_data_uri()
    if logo_uri and company_name.strip().upper() == "ANKITA TRADERS":
        header_html = f"""
        <div class="top-meta">
            <div></div>
            <div class="mantra">|| ॐ साईं राम ||</div>
            <div class="owner-phone">{company_phone}</div>
        </div>
        <div class="brand-block">
            <img src="{logo_uri}" alt="ANKITA TRADERS Logo" class="brand-logo-img" />
            <div class="company-address">{company_address}</div>
        </div>
        """
    else:
        fallback_svg = """
        <svg width="70" height="42" viewBox="0 0 120 72" xmlns="http://www.w3.org/2000/svg" aria-label="AT Logo">
            <polygon points="8,66 36,6 54,6 30,54 50,54 44,66" fill="#0d47a1"/>
            <polygon points="44,6 64,6 76,36 62,36" fill="#1565c0"/>
            <polygon points="56,6 112,6 106,19 85,19 68,66 52,66 69,19 52,19" fill="#0d47a1"/>
        </svg>
        """
        header_html = f"""
        <div class="top-meta">
            <div></div>
            <div class="mantra">|| ॐ साईं राम ||</div>
            <div class="owner-phone">{company_phone}</div>
        </div>
        <div class="brand-block">
            <div class="logo-wrap">{fallback_svg}</div>
            <div class="company-name">{company_name}</div>
            <div class="company-address">{company_address}</div>
        </div>
        """

    logistics_html = ""
    if lr_no or transport_name:
        lr_div = f'<div><strong>LR No. :</strong> &nbsp;{lr_no}</div>' if lr_no else "<div></div>"
        trans_div = (
            f'<div><strong>Transport :</strong> &nbsp;{transport_name}</div>'
            if transport_name
            else "<div></div>"
        )
        logistics_html = f"""
        <div class="logistics-bar">
            {lr_div}
            {trans_div}
        </div>
        """

    note_html = ""
    if note:
        note_br = note.replace("\n", "<br>")
        note_html = f"""
        <div class="note-line">
            <span class="words-label">Note :</span>
            <span>{note_br}</span>
        </div>
        """

    return f"""
    <div class="copy-box">
        {header_html}

        <div class="inv-bar">
            <div><strong>Invoice No.</strong> &nbsp;{invoice_no}</div>
            <div><strong>Date</strong> &nbsp;{date_display}</div>
        </div>

        <div class="cust-grid">
            <div class="cust-left">
                <div><strong>Customer Name :</strong> &nbsp;{customer_name}</div>
                <div><strong>Mobile No. :</strong> &nbsp;{mobile_no}</div>
            </div>
            <div class="cust-right">
                <div><strong>Business Name :</strong> &nbsp;{business_name}</div>
                <div><strong>Shop Address :</strong> &nbsp;{address}</div>
            </div>
        </div>
        {logistics_html}

        <table>
            <thead>
                <tr>
                    <th style="width: 44px; text-align: center;">No.</th>
                    <th style="text-align: center;">Particulars</th>
                    <th style="width: 68px; text-align: center;">Qty.</th>
                    <th style="width: 74px; text-align: center;">Unit</th>
                    <th style="width: 96px; text-align: center;">Rate</th>
                    <th style="width: 112px; text-align: center;">Amount</th>
                </tr>
            </thead>
            <tbody>
                {rows_html}
                <tr class="total-row">
                    <td colspan="5" style="text-align: right; font-weight: 700;">Total</td>
                    <td style="text-align: right; font-weight: 700; font-size: 13px;">{total_display}</td>
                </tr>
            </tbody>
        </table>

        <div class="words-line">
            <span class="words-label">Amount in Words :</span>
            <strong>{words_text}</strong>
        </div>
        {note_html}

        <div class="signatures">
            <div class="sig-block">
                <div class="sig-title">For Customer</div>
                <div class="sig-line">Signature</div>
            </div>
            <div class="sig-block">
                <div class="sig-title">For {company_name}</div>
                <div class="sig-line">Authorized Signature</div>
            </div>
        </div>
    </div>
    """


def render_invoice_html(invoice, settings, auto_print=True):
    raw_currency = settings.get("currency", "₹") or "₹"
    company_name = html.escape(settings.get("company_name", "ANKITA TRADERS") or "ANKITA TRADERS")
    company_address = html.escape(
        settings.get("company_address", "Shop no 3, Opp Vegetable Market, Ulhasnagar - 421001")
        or "Shop no 3, Opp Vegetable Market, Ulhasnagar - 421001"
    )
    company_phone = html.escape(
        settings.get("company_phone", "Rajesh Lulla : 9320666664")
        or "Rajesh Lulla : 9320666664"
    )

    invoice_no = html.escape(str(invoice.get("invoice_no", "")))
    date_display = html.escape(format_display_date(str(invoice.get("date", ""))))
    customer_name = html.escape(str(invoice.get("client_name", "")))

    client = invoice.get("client") or {}
    business_name = html.escape(str(client.get("business_name", "") or "—"))
    mobile_no = html.escape(str(client.get("phone", "") or "—"))
    address = html.escape(str(client.get("address", "") or "—")).replace("\n", ", ")

    item_rows = []
    for i, item in enumerate(invoice.get("items", []), start=1):
        pname = html.escape(str(item.get("product_name", "")))
        qty = format_qty(float(item.get("quantity", 0)))
        unit = html.escape(str(item.get("unit", "")))
        rate = float(item.get("rate", 0))
        line_total = float(item.get("line_total", 0))
        item_rows.append(
            f"""
            <tr>
                <td style="text-align: center;">{i}</td>
                <td>{pname}</td>
                <td style="text-align: center;">{qty}</td>
                <td style="text-align: center;">{unit}</td>
                <td style="text-align: right;">{rate:,.2f}</td>
                <td style="text-align: right;">{line_total:,.2f}</td>
            </tr>
            """
        )

    total_amount = float(invoice.get("total_amount", 0))
    total_display = f"{total_amount:,.2f}"
    words_text = html.escape(amount_in_words(total_amount, raw_currency))
    lr_no = html.escape(str(invoice.get("lr_no", "") or "").strip())
    transport_name = html.escape(str(invoice.get("transport_name", "") or "").strip())
    note = html.escape(str(invoice.get("note", "") or "").strip())

    single_copy = build_invoice_copy_html(
        company_name=company_name,
        company_address=company_address,
        company_phone=company_phone,
        invoice_no=invoice_no,
        date_display=date_display,
        customer_name=customer_name,
        business_name=business_name,
        mobile_no=mobile_no,
        address=address,
        rows_html="".join(item_rows),
        total_display=total_display,
        words_text=words_text,
        lr_no=lr_no,
        transport_name=transport_name,
        note=note,
    )

    print_js = ""
    if auto_print:
        print_js = (
            "<script>window.addEventListener('load', function() { "
            "setTimeout(function() { window.print(); }, 250); });</script>"
        )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>Invoice {invoice_no} - {company_name}</title>
<style>
    @page {{
        size: A4;
        margin: 8mm;
    }}
    * {{ box-sizing: border-box; }}
    body {{
        font-family: 'Segoe UI', Arial, sans-serif;
        margin: 0;
        padding: 16px;
        color: #111827;
        background: #f3f4f6;
    }}
    .toolbar {{
        max-width: 780px;
        margin: 0 auto 12px auto;
        display: flex;
        justify-content: flex-end;
    }}
    .btn {{
        background: #1e40af;
        color: #ffffff;
        border: none;
        padding: 9px 18px;
        border-radius: 6px;
        font-size: 13px;
        cursor: pointer;
        font-weight: 600;
    }}
    .btn:hover {{ background: #1d4ed8; }}
    .page-sheet {{
        max-width: 780px;
        margin: 0 auto;
        background: #ffffff;
        padding: 12px;
    }}
    .copy-box {{
        border: 1.5px solid #1f2937;
        padding: 10px 16px 12px 16px;
        background: #ffffff;
        page-break-inside: avoid;
    }}
    .top-meta {{
        display: grid;
        grid-template-columns: 1fr auto 1fr;
        align-items: center;
        font-size: 10px;
        margin-bottom: 2px;
    }}
    .mantra {{
        text-align: center;
        color: #002179;
        font-weight: 700;
        font-size: 11px;
        font-family: 'Nirmala UI', 'Segoe UI', Arial, sans-serif;
    }}
    .owner-phone {{
        text-align: right;
        font-weight: 700;
        font-size: 11px;
        color: #111827;
    }}
    .brand-block {{
        text-align: center;
        border-bottom: 1.5px solid #1f2937;
        padding-bottom: 6px;
        margin-bottom: 6px;
    }}
    .brand-logo-img {{
        height: 68px;
        width: auto;
        display: block;
        margin: 0 auto 3px auto;
    }}
    .logo-wrap {{
        line-height: 1;
        margin-bottom: 2px;
    }}
    .company-name {{
        font-family: Georgia, 'Times New Roman', serif;
        font-size: 20px;
        font-weight: 800;
        letter-spacing: 0.8px;
        color: #1e293b;
        text-transform: uppercase;
        line-height: 1.15;
    }}
    .company-address {{
        font-size: 9.5px;
        color: #374151;
        margin-top: 2px;
    }}
    .inv-bar {{
        display: flex;
        justify-content: space-between;
        font-size: 11px;
        border-bottom: 1px solid #cbd5e1;
        padding: 4px 0 5px 0;
        margin-bottom: 6px;
    }}
    .cust-grid {{
        display: flex;
        justify-content: space-between;
        gap: 16px;
        font-size: 10.5px;
        line-height: 1.55;
        margin-bottom: 8px;
    }}
    .cust-right {{
        text-align: right;
    }}
    .logistics-bar {{
        display: flex;
        justify-content: space-between;
        gap: 16px;
        font-size: 10.5px;
        background: #f8fafc;
        border: 1px solid #cbd5e1;
        padding: 4px 8px;
        margin-bottom: 7px;
    }}
    table {{
        width: 100%;
        border-collapse: collapse;
        margin-bottom: 7px;
    }}
    th, td {{
        border: 1px solid #374151;
        padding: 5px 8px;
        font-size: 10.5px;
    }}
    th {{
        background: #f3f4f6;
        font-weight: 700;
    }}
    .total-row td {{
        background: #fafafa;
        padding: 6px 8px;
        font-size: 11.5px;
    }}
    .words-line {{
        font-size: 10.5px;
        margin-bottom: 6px;
    }}
    .note-line {{
        font-size: 10.5px;
        background: #fffbeb;
        border-left: 2.5px solid #9ca3af;
        padding: 4px 8px;
        margin-bottom: 14px;
    }}
    .words-label {{
        color: #4b5563;
        margin-right: 8px;
    }}
    .signatures {{
        display: flex;
        justify-content: space-between;
        padding: 0 28px;
        margin-top: 10px;
    }}
    .sig-block {{
        width: 190px;
        text-align: center;
    }}
    .sig-title {{
        font-size: 10.5px;
        font-weight: 700;
        margin-bottom: 34px;
    }}
    .sig-line {{
        border-top: 1.2px solid #1f2937;
        padding-top: 4px;
        font-size: 9.5px;
        color: #374151;
    }}
    .cut-here {{
        border-top: 1.5px dashed #6b7280;
        text-align: center;
        margin: 14px 0 10px 0;
        height: 1px;
        position: relative;
    }}
    .cut-here span {{
        background: #ffffff;
        padding: 0 10px;
        font-size: 9px;
        font-weight: 700;
        letter-spacing: 1.5px;
        color: #374151;
        position: relative;
        top: -8px;
    }}
    @media print {{
        body {{
            background: #ffffff;
            padding: 0;
        }}
        .toolbar {{
            display: none;
        }}
        .page-sheet {{
            padding: 0;
            max-width: 100%;
        }}
    }}
</style>
{print_js}
</head>
<body>
<div class="toolbar">
    <button class="btn" onclick="window.print()">Print / Save as PDF</button>
</div>
<div class="page-sheet">
    {single_copy}
    <div class="cut-here"><span>✂ CUT HERE</span></div>
    {single_copy}
</div>
</body>
</html>
"""


def save_invoice_html(invoice, settings, output_dir=PRINTED_DIR, auto_print=True):
    out_folder = Path(output_dir)
    out_folder.mkdir(parents=True, exist_ok=True)
    safe_no = "".join(
        ch if ch.isalnum() or ch in ("-", "_") else "_"
        for ch in str(invoice.get("invoice_no", "invoice"))
    )
    out_file = out_folder / f"{safe_no}.html"
    out_file.write_text(
        render_invoice_html(invoice, settings, auto_print=auto_print),
        encoding="utf-8",
    )
    return out_file


def find_browser_for_pdf():
    paths = [
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    ]
    for p in paths:
        if os.path.exists(p):
            return p
    return None


def export_html_or_pdf(html_content, dest_path):
    dest = Path(dest_path)
    dest.parent.mkdir(parents=True, exist_ok=True)

    # Use headless Edge/Chrome when saving directly as PDF
    if dest.suffix.lower() == ".pdf":
        browser = find_browser_for_pdf()
        if not browser:
            raise RuntimeError(
                "PDF export requires Microsoft Edge or Chrome. Please save as .html instead."
            )
        with tempfile.TemporaryDirectory() as tmp_dir:
            temp_html = Path(tmp_dir) / "document.html"
            temp_html.write_text(html_content, encoding="utf-8")
            subprocess.run(
                [
                    browser,
                    "--headless",
                    "--disable-gpu",
                    f"--print-to-pdf={dest}",
                    "--no-pdf-header-footer",
                    temp_html.resolve().as_uri(),
                ],
                check=True,
                timeout=20,
            )
        return dest

    dest.write_text(html_content, encoding="utf-8")
    return dest


def save_invoice_to_path(invoice, settings, dest_path):
    html_text = render_invoice_html(invoice, settings, auto_print=False)
    return export_html_or_pdf(html_text, dest_path)


def render_ledger_html(statement, settings, auto_print=True):
    raw_currency = settings.get("currency", "₹") or "₹"
    currency = html.escape(raw_currency)
    company_name = html.escape(settings.get("company_name", "ANKITA TRADERS") or "ANKITA TRADERS")
    company_address = html.escape(
        settings.get("company_address", "Shop no 3, Opp Vegetable Market, Ulhasnagar - 421001")
        or "Shop no 3, Opp Vegetable Market, Ulhasnagar - 421001"
    )
    company_phone = html.escape(
        settings.get("company_phone", "Rajesh Lulla : 9320666664")
        or "Rajesh Lulla : 9320666664"
    )

    client = statement["client"]
    customer_name = html.escape(str(client.get("name", "")))
    business_name = html.escape(str(client.get("business_name", "") or "—"))
    mobile_no = html.escape(str(client.get("phone", "") or "—"))
    address = html.escape(str(client.get("address", "") or "—")).replace("\n", ", ")

    start_date = str(statement.get("start_date", "") or "")
    end_date = str(statement.get("end_date", "") or "")
    if start_date and end_date:
        period_text = f"{format_display_date(start_date)} to {format_display_date(end_date)}"
    elif start_date:
        period_text = f"From {format_display_date(start_date)} onwards"
    elif end_date:
        period_text = f"Up to {format_display_date(end_date)}"
    else:
        period_text = "All Dates"

    end_display = (
        format_display_date(end_date)
        if end_date
        else format_display_date(datetime.now().strftime("%Y-%m-%d"))
    )

    logo_uri = get_logo_data_uri()
    if logo_uri and company_name.strip().upper() == "ANKITA TRADERS":
        brand_header = f"""
        <div class="top-meta">
            <div></div>
            <div class="mantra">|| ॐ साईं राम ||</div>
            <div class="owner-phone">{company_phone}</div>
        </div>
        <div class="brand-block">
            <img src="{logo_uri}" alt="ANKITA TRADERS Logo" class="brand-logo-img" />
            <div class="company-address">{company_address}</div>
        </div>
        """
    else:
        brand_header = f"""
        <div class="top-meta">
            <div></div>
            <div class="mantra">|| ॐ साईं राम ||</div>
            <div class="owner-phone">{company_phone}</div>
        </div>
        <div class="brand-block">
            <div class="company-name">{company_name}</div>
            <div class="company-address">{company_address}</div>
        </div>
        """

    opening_bal = float(statement.get("opening_balance", 0.0))
    period_billed = float(statement.get("period_billed", 0.0))
    period_paid = float(statement.get("period_paid", 0.0))
    closing_bal = float(statement.get("closing_balance", 0.0))
    words_text = html.escape(amount_in_words(max(0.0, closing_bal), raw_currency))

    rows = []
    if start_date:
        rows.append(
            f"""
            <tr class="opening-row">
                <td style="text-align:center;">—</td>
                <td><strong>Opening Balance</strong></td>
                <td>Old balance before {html.escape(format_display_date(start_date))}</td>
                <td class="num">—</td>
                <td class="num">—</td>
                <td class="num"><strong>{currency}{opening_bal:,.2f}</strong></td>
            </tr>
            """
        )

    entries = statement.get("entries", [])
    if entries:
        for entry in entries:
            e_date = html.escape(format_display_date(str(entry["date"])))
            ref = html.escape(str(entry["ref"]))
            debit = float(entry["debit"])
            credit = float(entry["credit"])
            bal = float(entry["running_balance"])
            debit_txt = f"{currency}{debit:,.2f}" if debit > 0 else "—"
            credit_txt = f"{currency}{credit:,.2f}" if credit > 0 else "—"
            row_cls = "pay-row" if entry["type"] == "Payment" else ""

            if entry["type"] == "Invoice":
                parts = []
                lr_no = html.escape(str(entry.get("lr_no", "") or "").strip())
                transport_name = html.escape(str(entry.get("transport_name", "") or "").strip())
                note = html.escape(str(entry.get("note", "") or "").strip())
                if lr_no or transport_name:
                    meta_items = []
                    if lr_no:
                        meta_items.append(f"<strong>LR No.:</strong> {lr_no}")
                    if transport_name:
                        meta_items.append(f"<strong>Transport:</strong> {transport_name}")
                    parts.append(
                        f'<div class="meta-tags">{" &nbsp;|&nbsp; ".join(meta_items)}</div>'
                    )

                items = entry.get("items") or []
                if items:
                    sub_rows = []
                    for it in items:
                        pname = html.escape(str(it.get("product_name", "")))
                        qty = html.escape(format_qty(float(it.get("quantity", 0))))
                        unit = html.escape(str(it.get("unit", "")))
                        rate = float(it.get("rate", 0))
                        line_total = float(it.get("line_total", 0))
                        unit_txt = f" {unit}" if unit else ""
                        sub_rows.append(
                            f"""
                            <tr>
                                <td class="sub-name">{pname}</td>
                                <td class="sub-rate">{qty}{unit_txt} &times; {currency}{rate:,.2f}</td>
                                <td class="sub-amt">{currency}{line_total:,.2f}</td>
                            </tr>
                            """
                        )
                    parts.append(
                        f'<table class="item-subtable"><tbody>{"".join(sub_rows)}</tbody></table>'
                    )
                else:
                    parts.append(f'<div>{html.escape(str(entry["details"]))}</div>')

                if note:
                    note_html = note.replace("\n", "<br>")
                    parts.append(f'<div class="note-tag"><strong>Note:</strong> {note_html}</div>')

                details_html = "".join(parts)
            else:
                pay_parts = [f"<div>{html.escape(str(entry['details']))}</div>"]
                txn_id = html.escape(str(entry.get("transaction_id", "") or "").strip())
                if txn_id:
                    pay_parts.append(
                        f'<div class="txn-tag"><strong>Transaction ID:</strong> {txn_id}</div>'
                    )
                details_html = "".join(pay_parts)

            rows.append(
                f"""
                <tr class="{row_cls}">
                    <td style="text-align:center;">{e_date}</td>
                    <td><strong>{ref}</strong></td>
                    <td>{details_html}</td>
                    <td class="num">{debit_txt}</td>
                    <td class="num">{credit_txt}</td>
                    <td class="num"><strong>{currency}{bal:,.2f}</strong></td>
                </tr>
                """
            )
    elif not start_date:
        rows.append(
            '<tr><td colspan="6" style="text-align:center; padding:16px; color:#6b7280;">No transactions found in this period.</td></tr>'
        )

    print_js = ""
    if auto_print:
        print_js = (
            "<script>window.addEventListener('load', function() { "
            "setTimeout(function() { window.print(); }, 250); });</script>"
        )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>Ledger Statement - {customer_name} - {company_name}</title>
<style>
    @page {{
        size: A4;
        margin: 10mm;
    }}
    * {{ box-sizing: border-box; }}
    body {{
        font-family: 'Segoe UI', Arial, sans-serif;
        margin: 0;
        padding: 18px;
        color: #111827;
        background: #f3f4f6;
    }}
    .toolbar {{
        max-width: 820px;
        margin: 0 auto 12px auto;
        display: flex;
        justify-content: flex-end;
    }}
    .btn {{
        background: #527358;
        color: #ffffff;
        border: none;
        padding: 9px 18px;
        border-radius: 6px;
        font-size: 13px;
        cursor: pointer;
        font-weight: 600;
    }}
    .sheet {{
        max-width: 820px;
        margin: 0 auto;
        background: #ffffff;
        border: 1.5px solid #1f2937;
        padding: 18px 24px 22px 24px;
    }}
    .top-meta {{
        display: grid;
        grid-template-columns: 1fr auto 1fr;
        align-items: center;
        margin-bottom: 4px;
    }}
    .mantra {{
        text-align: center;
        color: #002179;
        font-weight: 700;
        font-size: 12px;
        font-family: 'Nirmala UI', 'Segoe UI', Arial, sans-serif;
    }}
    .owner-phone {{
        text-align: right;
        font-weight: 700;
        font-size: 11.5px;
    }}
    .brand-block {{
        text-align: center;
        border-bottom: 1.5px solid #1f2937;
        padding-bottom: 8px;
        margin-bottom: 10px;
    }}
    .brand-logo-img {{
        height: 70px;
        width: auto;
        display: block;
        margin: 0 auto 3px auto;
    }}
    .company-name {{
        font-family: Georgia, 'Times New Roman', serif;
        font-size: 22px;
        font-weight: 800;
        color: #1e293b;
    }}
    .company-address {{
        font-size: 10.5px;
        color: #374151;
    }}
    .stmt-bar {{
        display: flex;
        justify-content: space-between;
        align-items: center;
        background: #f3f4f6;
        border: 1px solid #374151;
        padding: 7px 12px;
        font-size: 12px;
        font-weight: 700;
        margin-bottom: 10px;
    }}
    .cust-grid {{
        display: flex;
        justify-content: space-between;
        gap: 16px;
        font-size: 11.5px;
        line-height: 1.6;
        margin-bottom: 12px;
    }}
    .cust-right {{ text-align: right; }}
    table {{
        width: 100%;
        border-collapse: collapse;
        margin-bottom: 14px;
    }}
    th, td {{
        border: 1px solid #374151;
        padding: 7px 9px;
        font-size: 11.5px;
    }}
    th {{
        background: #f0f4ee;
        font-weight: 700;
        text-align: left;
    }}
    .num {{
        text-align: right;
        font-variant-numeric: tabular-nums;
        white-space: nowrap;
    }}
    th.num {{ text-align: right; }}
    .opening-row td {{
        background: #f8fafc;
    }}
    .pay-row td {{
        color: #166534;
        background: #f0fdf4;
    }}
    .meta-tags {{
        font-size: 10.5px;
        color: #374151;
        background: #f8fafc;
        border: 1px solid #e2e8f0;
        padding: 2px 6px;
        border-radius: 3px;
        margin-bottom: 4px;
    }}
    .note-tag {{
        font-size: 10.5px;
        color: #4b5563;
        background: #fffbeb;
        border-left: 2px solid #9ca3af;
        padding: 2px 6px;
        margin-top: 4px;
    }}
    .item-subtable {{
        width: 100%;
        border-collapse: collapse;
        margin: 0;
    }}
    .item-subtable td {{
        border: none;
        border-bottom: 1px dashed #d1d5db;
        padding: 2px 3px;
        font-size: 10.5px;
        background: transparent;
    }}
    .item-subtable tr:last-child td {{
        border-bottom: none;
    }}
    .item-subtable .sub-name {{
        font-weight: 600;
        color: #111827;
    }}
    .item-subtable .sub-rate {{
        color: #4b5563;
        text-align: right;
        white-space: nowrap;
        padding-right: 8px;
    }}
    .item-subtable .sub-amt {{
        font-weight: 700;
        text-align: right;
        white-space: nowrap;
        width: 78px;
    }}
    .txn-tag {{
        font-size: 10.5px;
        color: #14532d;
        margin-top: 2px;
    }}
    .summary-box {{
        margin-left: auto;
        width: 340px;
        border: 1.5px solid #1f2937;
        background: #fafafa;
        padding: 10px 14px;
        margin-bottom: 12px;
        font-size: 12px;
    }}
    .sum-line {{
        display: flex;
        justify-content: space-between;
        padding: 3px 0;
    }}
    .sum-total {{
        border-top: 1.5px solid #1f2937;
        margin-top: 5px;
        padding-top: 6px;
        font-size: 14px;
        font-weight: 800;
    }}
    .words-line {{
        font-size: 11.5px;
        margin-bottom: 28px;
    }}
    .signatures {{
        display: flex;
        justify-content: space-between;
        padding: 0 28px;
    }}
    .sig-block {{
        width: 190px;
        text-align: center;
    }}
    .sig-title {{
        font-size: 11.5px;
        font-weight: 700;
        margin-bottom: 36px;
    }}
    .sig-line {{
        border-top: 1.2px solid #1f2937;
        padding-top: 4px;
        font-size: 10px;
        color: #374151;
    }}
    @media print {{
        body {{ background: #ffffff; padding: 0; }}
        .toolbar {{ display: none; }}
        .sheet {{ max-width: 100%; }}
    }}
</style>
{print_js}
</head>
<body>
<div class="toolbar">
    <button class="btn" onclick="window.print()">Print / Save as PDF</button>
</div>
<div class="sheet">
    {brand_header}

    <div class="stmt-bar">
        <span>CLIENT LEDGER STATEMENT</span>
        <span>Period: {html.escape(period_text)}</span>
    </div>

    <div class="cust-grid">
        <div>
            <div><strong>Customer Name :</strong> &nbsp;{customer_name}</div>
            <div><strong>Mobile No. :</strong> &nbsp;{mobile_no}</div>
        </div>
        <div class="cust-right">
            <div><strong>Business Name :</strong> &nbsp;{business_name}</div>
            <div><strong>Shop Address :</strong> &nbsp;{address}</div>
        </div>
    </div>

    <table>
        <thead>
            <tr>
                <th style="width:92px; text-align:center;">Date</th>
                <th style="width:110px;">Ref / Bill No.</th>
                <th>Particulars / Notes</th>
                <th class="num" style="width:105px;">Billed (+)</th>
                <th class="num" style="width:105px;">Paid (-)</th>
                <th class="num" style="width:115px;">Balance</th>
            </tr>
        </thead>
        <tbody>
            {''.join(rows)}
        </tbody>
    </table>

    <div class="summary-box">
        <div class="sum-line">
            <span>Opening Balance (Old Balance):</span>
            <strong>{currency}{opening_bal:,.2f}</strong>
        </div>
        <div class="sum-line">
            <span>+ Invoices in Period:</span>
            <strong>{currency}{period_billed:,.2f}</strong>
        </div>
        <div class="sum-line">
            <span>- Payments Received in Period:</span>
            <strong>{currency}{period_paid:,.2f}</strong>
        </div>
        <div class="sum-line sum-total">
            <span>Total Due (Till {html.escape(end_display)}):</span>
            <span>{currency}{closing_bal:,.2f}</span>
        </div>
    </div>

    <div class="words-line">
        <span style="color:#4b5563; margin-right:8px;">Closing Balance in Words :</span>
        <strong>{words_text}</strong>
    </div>

    <div class="signatures">
        <div class="sig-block">
            <div class="sig-title">For Customer</div>
            <div class="sig-line">Signature</div>
        </div>
        <div class="sig-block">
            <div class="sig-title">For {company_name}</div>
            <div class="sig-line">Authorized Signature</div>
        </div>
    </div>
</div>
</body>
</html>
"""


def save_ledger_to_path(statement, settings, dest_path):
    html_text = render_ledger_html(statement, settings, auto_print=False)
    return export_html_or_pdf(html_text, dest_path)


def print_invoice_in_browser(invoice, settings, output_dir=PRINTED_DIR):
    saved_file = save_invoice_html(invoice, settings, output_dir=output_dir, auto_print=True)
    webbrowser.open(saved_file.resolve().as_uri())
    return saved_file
