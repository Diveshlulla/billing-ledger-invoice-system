import io
import secrets
import sys
import tempfile
import zipfile
from datetime import date, datetime
from functools import wraps
from pathlib import Path

from flask import (
    Flask,
    Response,
    flash,
    redirect,
    render_template,
    request,
    send_file,
    session,
    url_for,
)

from database import Database
from printing import (
    amount_in_words,
    format_qty,
    get_logo_data_uri,
    render_invoice_html,
    render_ledger_html,
    save_invoice_to_path,
    save_ledger_to_path,
)

COMMON_UNITS = ["Pcs", "Kg", "Box", "Pack", "Ltr", "Mtr", "Grs", "Set", "Hrs"]
OVERDUE_DAYS = 30


def get_app_root():
    # PyInstaller bundles static/templates under sys._MEIPASS
    return Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))


def format_days_ago(date_str):
    try:
        inv_date = datetime.strptime(date_str.strip(), "%Y-%m-%d").date()
    except ValueError:
        return date_str
    diff = (date.today() - inv_date).days
    if diff == 0:
        return "Today"
    if diff == 1:
        return "1 day ago"
    if diff > 1:
        return f"{diff} days ago"
    if diff == -1:
        return "Tomorrow"
    return f"In {-diff} days"


def prepare_invoice_list(invoices):
    today = date.today()
    rows = []
    for inv in invoices:
        row = dict(inv)
        total = float(row.get("total_amount", 0.0))
        paid = float(row.get("paid_amount", 0.0))
        row["remaining_amount"] = round(max(0.0, total - paid), 2)
        row["days_ago"] = format_days_ago(str(row.get("date", "")))

        status = str(row.get("status", "Unpaid"))
        overdue = False
        if status != "Paid":
            try:
                inv_date = datetime.strptime(str(row.get("date", "")).strip(), "%Y-%m-%d").date()
                overdue = (today - inv_date).days >= OVERDUE_DAYS
            except ValueError:
                overdue = False

        row["is_overdue"] = overdue
        if status == "Paid":
            row["display_status"] = "Paid"
        elif overdue:
            row["display_status"] = "Partial (Overdue)" if status == "Partial" else "Overdue (30+ days)"
        else:
            row["display_status"] = status

        if paid > 0 and not row.get("last_paid_date") and row.get("updated_at"):
            row["last_paid_date"] = str(row["updated_at"])[:10]
        rows.append(row)
    return rows


def sanitize_filename_part(text, fallback="file"):
    cleaned = "".join(ch if ch.isalnum() or ch in ("-", "_") else "_" for ch in str(text))
    return cleaned or fallback


def create_app(db=None):
    root = get_app_root()
    app = Flask(
        __name__,
        template_folder=str(root / "templates"),
        static_folder=str(root / "static"),
    )
    app.secret_key = secrets.token_hex(24)
    app.config["DB"] = db or Database()

    def db_conn():
        return app.config["DB"]

    @app.context_processor
    def template_globals():
        store = db_conn()
        settings = store.get_all_settings()
        return {
            "company_name": settings.get("company_name", "ANKITA TRADERS") or "ANKITA TRADERS",
            "currency": settings.get("currency", "₹") or "₹",
            "overdue_count": store.get_overdue_count(),
            "settings": settings,
        }

    def login_required(view_fn):
        @wraps(view_fn)
        def wrapped(*args, **kwargs):
            store = db_conn()
            locked = session.get("manual_lock", False) or store.is_app_lock_enabled()
            if locked and not session.get("authenticated", False):
                return redirect(url_for("login"))
            return view_fn(*args, **kwargs)

        return wrapped

    # Auth routes

    @app.route("/login", methods=["GET", "POST"])
    def login():
        store = db_conn()
        error = ""
        username = ""
        if request.method == "POST":
            username = request.form.get("username", "").strip()
            password = request.form.get("password", "")
            if store.verify_login(username, password):
                session["authenticated"] = True
                session["manual_lock"] = False
                return redirect(url_for("home"))
            error = "Invalid username or password. Please try again."

        settings = store.get_all_settings()
        using_defaults = (
            store.get_admin_username().strip().lower() == "admin" and store.is_using_default_pin()
        )
        return render_template(
            "login.html",
            company_name=settings.get("company_name", "ANKITA TRADERS") or "ANKITA TRADERS",
            at_mark_uri=get_logo_data_uri("at_mark.png"),
            error=error,
            username=username,
            is_default_creds=using_defaults,
        )

    @app.route("/logout", methods=["POST"])
    def logout():
        session.clear()
        session["manual_lock"] = True
        return redirect(url_for("login"))

    # Dashboard

    @app.route("/")
    @login_required
    def home():
        stats = db_conn().get_dashboard_stats()
        return render_template("home.html", active_tab="home", stats=stats)

    # Clients & Ledger

    @app.route("/clients")
    @login_required
    def clients_page():
        clients = db_conn().list_clients()
        return render_template(
            "clients.html",
            active_tab="clients",
            clients=clients,
            edit_client=None,
        )

    @app.route("/clients/save", methods=["POST"])
    @login_required
    def save_client():
        store = db_conn()
        cid = request.form.get("client_id", "").strip()
        name = request.form.get("name", "").strip()
        business_name = request.form.get("business_name", "").strip()
        phone = request.form.get("phone", "").strip()
        address = request.form.get("address", "").strip()
        try:
            if cid:
                store.update_client(int(cid), name, business_name, address, phone)
                flash(f"Client '{name}' updated successfully.", "success")
            else:
                store.add_client(name, business_name, address, phone)
                flash(f"Client '{name}' added successfully.", "success")
        except ValueError as err:
            flash(str(err), "error")
        return redirect(url_for("clients_page"))

    @app.route("/clients/<int:client_id>/delete", methods=["POST"])
    @login_required
    def delete_client_route(client_id):
        store = db_conn()
        client = store.get_client(client_id)
        store.delete_client(client_id)
        name = client["name"] if client else "Client"
        flash(f"Deleted '{name}' and all their invoices & payment records.", "success")
        return redirect(url_for("clients_page"))

    @app.route("/clients/<int:client_id>/ledger")
    @login_required
    def client_ledger(client_id):
        store = db_conn()
        ledger = store.get_client_ledger(client_id)
        if not ledger:
            flash("Client not found.", "error")
            return redirect(url_for("clients_page"))

        today = date.today()
        invoices = prepare_invoice_list(ledger["invoices"])
        unpaid_invoices = [inv for inv in invoices if inv["status"] != "Paid"]
        return render_template(
            "client_ledger.html",
            active_tab="clients",
            client=ledger["client"],
            ledger=ledger,
            invoices=invoices,
            unpaid_invoices=unpaid_invoices,
            show_item_details=True,
            today_str=today.strftime("%Y-%m-%d"),
            month_start_str=today.replace(day=1).strftime("%Y-%m-%d"),
            overdue_mode=False,
        )

    @app.route("/clients/<int:client_id>/ledger/print")
    @login_required
    def print_client_ledger(client_id):
        store = db_conn()
        start_date = request.args.get("start_date", "").strip()
        end_date = request.args.get("end_date", "").strip()
        statement = store.get_client_ledger_statement(
            client_id, start_date=start_date, end_date=end_date
        )
        if not statement:
            flash("Client not found.", "error")
            return redirect(url_for("clients_page"))
        html_out = render_ledger_html(statement, store.get_all_settings(), auto_print=True)
        return Response(html_out, mimetype="text/html")

    @app.route("/clients/<int:client_id>/ledger/save")
    @login_required
    def save_client_ledger_download(client_id):
        store = db_conn()
        start_date = request.args.get("start_date", "").strip()
        end_date = request.args.get("end_date", "").strip()
        statement = store.get_client_ledger_statement(
            client_id, start_date=start_date, end_date=end_date
        )
        if not statement:
            flash("Client not found.", "error")
            return redirect(url_for("clients_page"))

        safe_name = sanitize_filename_part(statement["client"].get("name", "client"), "client")
        base_name = f"Ledger_{safe_name}"
        settings = store.get_all_settings()

        with tempfile.TemporaryDirectory() as tmp_dir:
            pdf_file = Path(tmp_dir) / f"{base_name}.pdf"
            try:
                save_ledger_to_path(statement, settings, pdf_file)
                return send_file(
                    io.BytesIO(pdf_file.read_bytes()),
                    mimetype="application/pdf",
                    as_attachment=True,
                    download_name=f"{base_name}.pdf",
                )
            except Exception:
                # Fallback to downloadable HTML if Edge/Chrome PDF conversion isn't available
                html_out = render_ledger_html(statement, settings, auto_print=False)
                return send_file(
                    io.BytesIO(html_out.encode("utf-8")),
                    mimetype="text/html",
                    as_attachment=True,
                    download_name=f"{base_name}.html",
                )

    @app.route("/clients/<int:client_id>/invoices/download-zip")
    @login_required
    def download_client_invoices_zip(client_id):
        store = db_conn()
        client = store.get_client(client_id)
        if not client:
            flash("Client not found.", "error")
            return redirect(url_for("clients_page"))

        start_date = request.args.get("start_date", "").strip()
        end_date = request.args.get("end_date", "").strip()
        fmt = request.args.get("format", "pdf").strip().lower()
        if fmt not in ("pdf", "html"):
            fmt = "pdf"

        invoices = store.list_client_invoices_in_range(
            client_id, start_date=start_date, end_date=end_date
        )
        if not invoices:
            flash("No invoices found for this client in the selected date range.", "error")
            return redirect(url_for("client_ledger", client_id=client_id))

        safe_client = sanitize_filename_part(client.get("name", "client"), "client").strip("_") or "client"
        range_label = ""
        if start_date and end_date:
            range_label = f"_{start_date}_to_{end_date}"
        elif start_date:
            range_label = f"_from_{start_date}"
        elif end_date:
            range_label = f"_upto_{end_date}"
        zip_name = f"Invoices_{safe_client}{range_label}.zip"

        settings = store.get_all_settings()
        zip_stream = io.BytesIO()
        seen_names = set()

        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_root = Path(tmp_dir)
            with zipfile.ZipFile(zip_stream, "w", compression=zipfile.ZIP_DEFLATED) as zf:
                for idx, inv in enumerate(invoices, start=1):
                    inv_no_part = sanitize_filename_part(inv.get("invoice_no", idx), str(idx))
                    inv_date_part = sanitize_filename_part(inv.get("date", ""), "")
                    file_stem = (
                        f"Invoice_{inv_no_part}_{inv_date_part}"
                        if inv_date_part
                        else f"Invoice_{inv_no_part}"
                    )
                    if file_stem in seen_names:
                        file_stem = f"{file_stem}_{idx}"
                    seen_names.add(file_stem)

                    if fmt == "pdf":
                        pdf_path = tmp_root / f"{file_stem}.pdf"
                        try:
                            save_invoice_to_path(inv, settings, pdf_path)
                            zf.write(pdf_path, arcname=f"{file_stem}.pdf")
                            continue
                        except Exception:
                            pass

                    html_out = render_invoice_html(inv, settings, auto_print=False)
                    zf.writestr(f"{file_stem}.html", html_out.encode("utf-8"))

        zip_stream.seek(0)
        return send_file(
            zip_stream,
            mimetype="application/zip",
            as_attachment=True,
            download_name=zip_name,
        )

    # Payments

    @app.route("/payments")
    @login_required
    def payments_page():
        store = db_conn()
        descending = request.args.get("order", "desc") != "asc"
        payments = store.list_all_payments(descending=descending)
        total_received = round(sum(float(p["amount"]) for p in payments), 2)
        unpaid_invoices = prepare_invoice_list(
            store.list_invoices(unpaid_only=True, descending=False)
        )
        return render_template(
            "payments.html",
            active_tab="payments",
            payments=payments,
            total_received=total_received,
            clients=store.list_clients(),
            unpaid_invoices=unpaid_invoices,
            today_str=date.today().strftime("%Y-%m-%d"),
            descending=descending,
        )

    @app.route("/payments/receive", methods=["POST"])
    @login_required
    def receive_payment_global_route():
        store = db_conn()
        try:
            cid_raw = request.form.get("client_id", "").strip()
            cname_raw = request.form.get("client_name", "").strip()

            selected_client = None
            if cid_raw:
                try:
                    found = store.get_client(int(cid_raw))
                except ValueError:
                    found = None
                if found and (
                    not cname_raw or found["name"].strip().lower() == cname_raw.lower()
                ):
                    selected_client = found

            if not selected_client and cname_raw:
                for c in store.list_clients():
                    if c["name"].strip().lower() == cname_raw.lower():
                        selected_client = c
                        break

            if not selected_client:
                raise ValueError("Please select an existing customer from the list.")

            client_id = int(selected_client["id"])
            amount = float(request.form.get("amount", "0"))
            date_str = request.form.get("date", "").strip()
            datetime.strptime(date_str, "%Y-%m-%d")
            txn_id = request.form.get("transaction_id", "").strip()
            note = request.form.get("note", "").strip()

            inv_raw = request.form.get("invoice_id", "").strip()
            inv_id = int(inv_raw) if inv_raw else None
            if inv_id is not None:
                inv = store.get_invoice(inv_id)
                if not inv or int(inv.get("client_id") or 0) != client_id:
                    inv_id = None

            store.receive_client_payment(
                client_id,
                amount=amount,
                date_str=date_str,
                note=note,
                invoice_id=inv_id,
                transaction_id=txn_id,
            )
            flash(
                f"Payment recorded for '{selected_client['name']}' and settled against oldest unpaid bills.",
                "success",
            )
        except ValueError as err:
            flash(f"Could not record payment: {err}", "error")
        return redirect(url_for("payments_page"))

    @app.route("/clients/<int:client_id>/payment", methods=["POST"])
    @login_required
    def receive_payment_route(client_id):
        store = db_conn()
        try:
            amount = float(request.form.get("amount", "0"))
            date_str = request.form.get("date", "").strip()
            datetime.strptime(date_str, "%Y-%m-%d")
            txn_id = request.form.get("transaction_id", "").strip()
            note = request.form.get("note", "").strip()
            inv_raw = request.form.get("invoice_id", "").strip()
            inv_id = int(inv_raw) if inv_raw else None

            store.receive_client_payment(
                client_id,
                amount=amount,
                date_str=date_str,
                note=note,
                invoice_id=inv_id,
                transaction_id=txn_id,
            )
            flash("Payment recorded and settled against oldest unpaid bills.", "success")
        except ValueError as err:
            flash(f"Could not record payment: {err}", "error")

        next_url = request.form.get("next", "").strip()
        if next_url.startswith("/"):
            return redirect(next_url)
        return redirect(url_for("client_ledger", client_id=client_id))

    @app.route("/clients/<int:client_id>/payment/<int:payment_id>/update", methods=["POST"])
    @login_required
    def update_payment_route(client_id, payment_id):
        store = db_conn()
        try:
            payment = store.get_payment(payment_id)
            if not payment or int(payment["client_id"]) != client_id:
                raise ValueError("Payment record not found for this client.")
            amount = float(request.form.get("amount", "0"))
            date_str = request.form.get("date", "").strip()
            datetime.strptime(date_str, "%Y-%m-%d")
            txn_id = request.form.get("transaction_id", "").strip()
            note = request.form.get("note", "").strip()
            inv_raw = request.form.get("invoice_id", "").strip()
            inv_id = int(inv_raw) if inv_raw else None

            store.update_payment(
                payment_id=payment_id,
                amount=amount,
                date_str=date_str,
                note=note,
                transaction_id=txn_id,
                invoice_id=inv_id,
            )
            flash("Payment updated and bills recalculated.", "success")
        except ValueError as err:
            flash(f"Could not update payment: {err}", "error")

        next_url = request.form.get("next", "").strip()
        if next_url.startswith("/"):
            return redirect(next_url)
        return redirect(url_for("client_ledger", client_id=client_id))

    @app.route("/clients/<int:client_id>/payment/<int:payment_id>/delete", methods=["POST"])
    @login_required
    def delete_payment_route(client_id, payment_id):
        store = db_conn()
        try:
            payment = store.get_payment(payment_id)
            if not payment or int(payment["client_id"]) != client_id:
                raise ValueError("Payment record not found for this client.")
            store.delete_payment(payment_id)
            flash("Payment deleted and bills recalculated.", "success")
        except ValueError as err:
            flash(f"Could not delete payment: {err}", "error")

        next_url = request.form.get("next", "").strip()
        if next_url.startswith("/"):
            return redirect(next_url)
        return redirect(url_for("client_ledger", client_id=client_id))

    # Products

    @app.route("/products")
    @login_required
    def products_page():
        products = db_conn().list_products()
        return render_template(
            "products.html",
            active_tab="products",
            products=products,
            common_units=COMMON_UNITS,
        )

    @app.route("/products/save", methods=["POST"])
    @login_required
    def save_product():
        store = db_conn()
        pid = request.form.get("product_id", "").strip()
        name = request.form.get("name", "").strip()
        unit = request.form.get("unit", "").strip()
        try:
            if pid:
                store.update_product(int(pid), name, unit)
                flash(f"Product '{name}' updated.", "success")
            else:
                store.add_product(name, unit)
                flash(f"Product '{name}' added.", "success")
        except ValueError as err:
            flash(str(err), "error")
        return redirect(url_for("products_page"))

    @app.route("/products/<int:product_id>/delete", methods=["POST"])
    @login_required
    def delete_product_route(product_id):
        db_conn().delete_product(product_id)
        flash("Product deleted.", "success")
        return redirect(url_for("products_page"))

    # Generate & Edit Invoices

    def parse_invoice_items():
        date_str = request.form.get("date", "").strip()
        datetime.strptime(date_str, "%Y-%m-%d")
        client_name = request.form.get("client_name", "").strip()
        if not client_name:
            raise ValueError("Customer name is required.")

        names = request.form.getlist("product_name[]")
        qtys = request.form.getlist("quantity[]")
        units = request.form.getlist("unit[]")
        rates = request.form.getlist("rate[]")

        items = []
        for i, raw_name in enumerate(names):
            pname = raw_name.strip()
            if not pname:
                raise ValueError(f"Row {i + 1}: Product name is required.")
            try:
                qty_val = float(qtys[i].strip() if i < len(qtys) else "")
            except ValueError as err:
                raise ValueError(f"Row {i + 1}: Please enter a valid quantity.") from err

            unit_val = units[i].strip() if i < len(units) else ""
            try:
                rate_val = float(rates[i].strip() if i < len(rates) else "")
            except ValueError as err:
                raise ValueError(f"Row {i + 1}: Please enter a valid rate.") from err

            items.append(
                {
                    "product_name": pname,
                    "quantity": qty_val,
                    "unit": unit_val,
                    "rate": rate_val,
                }
            )

        if not items:
            raise ValueError("At least one item row is required.")
        return date_str, client_name, items

    @app.route("/generate")
    @login_required
    def generate_invoice():
        store = db_conn()
        _, next_no = store.get_next_invoice_number()
        prefill_client = request.args.get("client_name", "")
        empty_rows = [{"product_name": "", "quantity": "", "unit": "", "rate": ""}]
        return render_template(
            "generate_invoice.html",
            active_tab="generate",
            editing_invoice=None,
            next_invoice_no=next_no,
            today_str=date.today().strftime("%Y-%m-%d"),
            prefill_client_name=prefill_client,
            clients=store.list_clients(),
            products=store.list_products(),
            initial_rows=empty_rows,
        )

    @app.route("/invoices/create", methods=["POST"])
    @login_required
    def create_invoice_route():
        store = db_conn()
        try:
            date_str, client_name, items = parse_invoice_items()
            inv_no = request.form.get("invoice_no", "").strip()
            lr_no = request.form.get("lr_no", "").strip()
            transport_name = request.form.get("transport_name", "").strip()
            note = request.form.get("note", "").strip()
            inv_id = store.create_invoice(
                date_str=date_str,
                client_name=client_name,
                items=items,
                invoice_no=inv_no or None,
                lr_no=lr_no,
                transport_name=transport_name,
                note=note,
            )
            flash("Invoice saved successfully.", "success")
            if request.form.get("action") == "save_print":
                return redirect(url_for("print_invoice", invoice_id=inv_id))
            return redirect(url_for("invoices_page"))
        except ValueError as err:
            flash(str(err), "error")
            return redirect(url_for("generate_invoice"))

    @app.route("/invoices/<int:invoice_id>/edit")
    @login_required
    def edit_invoice(invoice_id):
        store = db_conn()
        inv = store.get_invoice(invoice_id)
        if not inv:
            flash("Invoice not found.", "error")
            return redirect(url_for("invoices_page"))

        rows = []
        for it in inv.get("items", []):
            rows.append(
                {
                    "product_name": it["product_name"],
                    "quantity": format_qty(float(it["quantity"])),
                    "unit": it.get("unit", ""),
                    "rate": f"{float(it['rate']):g}",
                }
            )
        if not rows:
            rows = [{"product_name": "", "quantity": "1", "unit": "", "rate": "0"}]

        return render_template(
            "generate_invoice.html",
            active_tab="generate",
            editing_invoice=inv,
            next_invoice_no=inv["invoice_no"],
            today_str=date.today().strftime("%Y-%m-%d"),
            prefill_client_name="",
            clients=store.list_clients(),
            products=store.list_products(),
            initial_rows=rows,
        )

    @app.route("/invoices/<int:invoice_id>/update", methods=["POST"])
    @login_required
    def update_invoice_route(invoice_id):
        store = db_conn()
        try:
            date_str, client_name, items = parse_invoice_items()
            inv_no = request.form.get("invoice_no", "").strip() or None
            lr_no = request.form.get("lr_no", "").strip()
            transport_name = request.form.get("transport_name", "").strip()
            note = request.form.get("note", "").strip()
            store.update_invoice(
                invoice_id=invoice_id,
                date_str=date_str,
                client_name=client_name,
                items=items,
                invoice_no=inv_no,
                lr_no=lr_no,
                transport_name=transport_name,
                note=note,
            )
            flash("Invoice updated successfully.", "success")
            if request.form.get("action") == "save_print":
                return redirect(url_for("print_invoice", invoice_id=invoice_id))
            return redirect(url_for("invoices_page"))
        except ValueError as err:
            flash(str(err), "error")
            return redirect(url_for("edit_invoice", invoice_id=invoice_id))

    # Invoices & Overdue lists

    @app.route("/invoices")
    @login_required
    def invoices_page():
        store = db_conn()
        cid_raw = request.args.get("client_id", "").strip()
        client_id = int(cid_raw) if cid_raw else None
        filter_client = store.get_client(client_id) if client_id else None
        descending = request.args.get("order", "asc") == "desc"
        search_q = request.args.get("q", "").strip()

        invoices = prepare_invoice_list(
            store.list_invoices(search=search_q, client_id=client_id, descending=descending)
        )
        return render_template(
            "invoices.html",
            active_tab="invoices",
            overdue_mode=False,
            invoices=invoices,
            filter_client=filter_client,
            descending=descending,
        )

    @app.route("/overdue")
    @login_required
    def overdue_page():
        store = db_conn()
        descending = request.args.get("order", "asc") == "desc"
        search_q = request.args.get("q", "").strip()
        invoices = prepare_invoice_list(
            store.list_invoices(search=search_q, overdue_only=True, descending=descending)
        )
        return render_template(
            "invoices.html",
            active_tab="overdue",
            overdue_mode=True,
            invoices=invoices,
            filter_client=None,
            descending=descending,
        )

    @app.route("/invoices/<int:invoice_id>/status", methods=["POST"])
    @login_required
    def toggle_invoice_status(invoice_id):
        status = request.form.get("status", "Paid")
        if status in ("Paid", "Unpaid"):
            db_conn().set_invoice_status(invoice_id, status)
        next_url = request.form.get("next", "")
        if next_url.startswith("/"):
            return redirect(next_url)
        return redirect(url_for("invoices_page"))

    @app.route("/invoices/<int:invoice_id>/delete", methods=["POST"])
    @login_required
    def delete_invoice_route(invoice_id):
        db_conn().delete_invoice(invoice_id)
        flash("Invoice deleted.", "success")
        next_url = request.form.get("next", "")
        if next_url.startswith("/"):
            return redirect(next_url)
        return redirect(url_for("invoices_page"))

    @app.route("/invoices/<int:invoice_id>/view")
    @login_required
    def view_invoice(invoice_id):
        store = db_conn()
        inv = store.get_invoice(invoice_id)
        if not inv:
            flash("Invoice not found.", "error")
            return redirect(url_for("invoices_page"))

        settings = store.get_all_settings()
        currency = settings.get("currency", "₹") or "₹"
        for it in inv.get("items", []):
            it["qty_display"] = format_qty(float(it["quantity"]))

        return render_template(
            "invoice_view.html",
            active_tab="invoices",
            invoice=inv,
            logo_uri=get_logo_data_uri(),
            amount_words=amount_in_words(float(inv["total_amount"]), currency),
        )

    @app.route("/invoices/<int:invoice_id>/print")
    @login_required
    def print_invoice(invoice_id):
        store = db_conn()
        inv = store.get_invoice(invoice_id)
        if not inv:
            flash("Invoice not found.", "error")
            return redirect(url_for("invoices_page"))
        html_out = render_invoice_html(inv, store.get_all_settings(), auto_print=True)
        return Response(html_out, mimetype="text/html")

    @app.route("/invoices/<int:invoice_id>/save")
    @login_required
    def save_invoice_download(invoice_id):
        store = db_conn()
        inv = store.get_invoice(invoice_id)
        if not inv:
            flash("Invoice not found.", "error")
            return redirect(url_for("invoices_page"))

        safe_no = sanitize_filename_part(inv.get("invoice_no", "invoice"), "invoice")
        settings = store.get_all_settings()

        with tempfile.TemporaryDirectory() as tmp_dir:
            pdf_file = Path(tmp_dir) / f"{safe_no}.pdf"
            try:
                save_invoice_to_path(inv, settings, pdf_file)
                return send_file(
                    io.BytesIO(pdf_file.read_bytes()),
                    mimetype="application/pdf",
                    as_attachment=True,
                    download_name=f"{safe_no}.pdf",
                )
            except Exception:
                html_out = render_invoice_html(inv, settings, auto_print=False)
                return send_file(
                    io.BytesIO(html_out.encode("utf-8")),
                    mimetype="text/html",
                    as_attachment=True,
                    download_name=f"{safe_no}.html",
                )

    # Admin & Backups

    @app.route("/admin")
    @login_required
    def admin_page():
        store = db_conn()
        return render_template(
            "admin.html",
            active_tab="admin",
            lock_enabled=store.is_app_lock_enabled(),
            admin_username=store.get_admin_username(),
            db_path=str(store.db_path),
        )

    @app.route("/admin/lock", methods=["POST"])
    @login_required
    def admin_toggle_lock():
        enabled = request.form.get("enabled", "1") == "1"
        db_conn().set_app_lock_enabled(enabled)
        flash(f"App Lock {'enabled' if enabled else 'disabled'}.", "success")
        return redirect(url_for("admin_page"))

    @app.route("/admin/credentials", methods=["POST"])
    @login_required
    def admin_update_credentials():
        store = db_conn()
        username = request.form.get("username", "").strip()
        cur_pw = request.form.get("current_password", "")
        new_pw = request.form.get("new_password", "").strip()
        conf_pw = request.form.get("confirm_password", "").strip()

        if not store.verify_pin(cur_pw):
            flash("Current password is incorrect.", "error")
            return redirect(url_for("admin_page"))
        if not username:
            flash("Username cannot be empty.", "error")
            return redirect(url_for("admin_page"))

        store.set_admin_username(username)
        if new_pw:
            if new_pw != conf_pw:
                flash("New password and confirmation do not match.", "error")
                return redirect(url_for("admin_page"))
            store.change_pin(new_pw)

        flash("Login credentials updated successfully.", "success")
        return redirect(url_for("admin_page"))

    @app.route("/admin/business", methods=["POST"])
    @login_required
    def admin_save_business():
        store = db_conn()
        store.set_setting(
            "company_name", request.form.get("company_name", "").strip() or "ANKITA TRADERS"
        )
        store.set_setting("company_phone", request.form.get("company_phone", "").strip())
        store.set_setting("company_address", request.form.get("company_address", "").strip())
        store.set_setting("currency", request.form.get("currency", "").strip() or "₹")
        store.set_setting("invoice_prefix", request.form.get("invoice_prefix", "").strip())
        flash("Business settings saved.", "success")
        return redirect(url_for("admin_page"))

    @app.route("/admin/backup")
    @login_required
    def admin_download_backup():
        filename = f"ankita_traders_backup_{date.today().strftime('%Y%m%d')}.db"
        data = db_conn().db_path.read_bytes()
        return send_file(
            io.BytesIO(data),
            mimetype="application/octet-stream",
            as_attachment=True,
            download_name=filename,
        )

    @app.route("/admin/export-csv")
    @login_required
    def admin_export_csv():
        store = db_conn()
        with tempfile.TemporaryDirectory() as tmp_dir:
            csv_file = Path(tmp_dir) / "invoices.csv"
            store.export_invoices_csv(csv_file)
            csv_bytes = csv_file.read_bytes()
        filename = f"ankita_traders_invoices_{date.today().strftime('%Y%m%d')}.csv"
        return send_file(
            io.BytesIO(csv_bytes),
            mimetype="text/csv",
            as_attachment=True,
            download_name=filename,
        )

    @app.route("/admin/restore", methods=["POST"])
    @login_required
    def admin_restore_backup():
        store = db_conn()
        uploaded = request.files.get("backup_file")
        if not uploaded or not uploaded.filename:
            flash("Please choose a .db backup file first.", "error")
            return redirect(url_for("admin_page"))
        try:
            with tempfile.TemporaryDirectory() as tmp_dir:
                tmp_file = Path(tmp_dir) / "upload.db"
                uploaded.save(tmp_file)
                store.restore_database(tmp_file)
            flash("Backup restored successfully! All data is back.", "success")
        except ValueError as err:
            flash(str(err), "error")
        return redirect(url_for("admin_page"))

    return app
