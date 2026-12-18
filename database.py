import csv
import hashlib
import hmac
import secrets
import shutil
import sqlite3
import sys
from contextlib import contextmanager
from datetime import date, datetime, timedelta
from pathlib import Path


def get_data_folder():
    # Use the folder next to the .exe when packaged with PyInstaller
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent / "ankita_traders_data"
    return Path(__file__).resolve().parent / "ankita_traders_data"


DEFAULT_APP_DIR = get_data_folder()
DEFAULT_DB_PATH = DEFAULT_APP_DIR / "invoice_app.db"

DEFAULT_COMPANY_NAME = "ANKITA TRADERS"
DEFAULT_COMPANY_ADDRESS = "Shop no 3, Opp Vegetable Market, Ulhasnagar - 421001"
DEFAULT_COMPANY_PHONE = "Rajesh Lulla: 9320666664"


def hash_pin(pin, salt=None):
    if salt is None:
        salt = secrets.token_hex(16)
    hashed = hashlib.pbkdf2_hmac(
        "sha256",
        pin.encode("utf-8"),
        salt.encode("utf-8"),
        100_000,
    )
    return hashed.hex(), salt


class Database:
    """SQLite database helper for clients, products, invoices, payments, and app settings."""

    def __init__(self, db_path=DEFAULT_DB_PATH):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._setup_tables()

    def _get_connection(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        return conn

    @contextmanager
    def _db_session(self):
        conn = self._get_connection()
        try:
            with conn:
                yield conn
        finally:
            conn.close()

    def _table_columns(self, conn, table_name):
        rows = conn.execute(f"PRAGMA table_info({table_name})").fetchall()
        cols = set()
        for row in rows:
            cols.add(row["name"])
        return cols

    def _setup_tables(self):
        with self._db_session() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS settings (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS clients (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    business_name TEXT DEFAULT '',
                    address TEXT DEFAULT '',
                    phone TEXT DEFAULT '',
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS products (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    unit TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS invoices (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    invoice_seq INTEGER NOT NULL,
                    invoice_no TEXT UNIQUE NOT NULL,
                    date TEXT NOT NULL,
                    client_id INTEGER,
                    client_name TEXT NOT NULL,
                    total_amount REAL NOT NULL DEFAULT 0.0,
                    paid_amount REAL NOT NULL DEFAULT 0.0,
                    last_paid_date TEXT DEFAULT '',
                    lr_no TEXT DEFAULT '',
                    transport_name TEXT DEFAULT '',
                    note TEXT DEFAULT '',
                    status TEXT NOT NULL DEFAULT 'Unpaid',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    FOREIGN KEY (client_id) REFERENCES clients(id) ON DELETE SET NULL
                );

                CREATE TABLE IF NOT EXISTS invoice_items (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    invoice_id INTEGER NOT NULL,
                    product_name TEXT NOT NULL,
                    quantity REAL NOT NULL,
                    unit TEXT DEFAULT '',
                    rate REAL NOT NULL,
                    line_total REAL NOT NULL,
                    position INTEGER NOT NULL,
                    FOREIGN KEY (invoice_id) REFERENCES invoices(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS payments (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    client_id INTEGER NOT NULL,
                    invoice_id INTEGER,
                    amount REAL NOT NULL,
                    date TEXT NOT NULL,
                    transaction_id TEXT DEFAULT '',
                    note TEXT DEFAULT '',
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (client_id) REFERENCES clients(id) ON DELETE CASCADE,
                    FOREIGN KEY (invoice_id) REFERENCES invoices(id) ON DELETE SET NULL
                );
                """
            )

            # Add any newer columns if opening an older database file
            client_cols = self._table_columns(conn, "clients")
            if "business_name" not in client_cols:
                conn.execute("ALTER TABLE clients ADD COLUMN business_name TEXT DEFAULT ''")

            inv_cols = self._table_columns(conn, "invoices")
            if "paid_amount" not in inv_cols:
                conn.execute(
                    "ALTER TABLE invoices ADD COLUMN paid_amount REAL NOT NULL DEFAULT 0.0"
                )
                conn.execute(
                    "UPDATE invoices SET paid_amount = total_amount WHERE status = 'Paid'"
                )
            if "last_paid_date" not in inv_cols:
                conn.execute(
                    "ALTER TABLE invoices ADD COLUMN last_paid_date TEXT DEFAULT ''"
                )
                conn.execute(
                    "UPDATE invoices SET last_paid_date = substr(updated_at, 1, 10) WHERE paid_amount > 0"
                )
            for extra_col in ("lr_no", "transport_name", "note"):
                if extra_col not in inv_cols:
                    conn.execute(
                        f"ALTER TABLE invoices ADD COLUMN {extra_col} TEXT DEFAULT ''"
                    )

            pay_cols = self._table_columns(conn, "payments")
            if "transaction_id" not in pay_cols:
                conn.execute(
                    "ALTER TABLE payments ADD COLUMN transaction_id TEXT DEFAULT ''"
                )

            # Clean up old orphaned invoices if any exist
            conn.execute("DELETE FROM invoices WHERE client_id IS NULL")

            # Sync old paid invoice balances into payments table if missing
            old_paid_rows = conn.execute(
                """
                SELECT
                    i.client_id,
                    COALESCE(SUM(i.paid_amount), 0.0) AS inv_paid,
                    COALESCE((SELECT SUM(p.amount) FROM payments p WHERE p.client_id = i.client_id), 0.0) AS pay_sum,
                    MAX(CASE WHEN i.last_paid_date != '' THEN i.last_paid_date ELSE i.date END) AS pay_date
                FROM invoices i
                WHERE i.client_id IS NOT NULL
                GROUP BY i.client_id
                """
            ).fetchall()

            now_str = datetime.now().isoformat(timespec="seconds")
            for row in old_paid_rows:
                diff = round(float(row["inv_paid"]) - float(row["pay_sum"]), 2)
                if diff > 0.005:
                    fallback_date = row["pay_date"] or date.today().strftime("%Y-%m-%d")
                    conn.execute(
                        """
                        INSERT INTO payments (client_id, invoice_id, amount, date, note, created_at)
                        VALUES (?, NULL, ?, ?, 'Previous Paid Balance', ?)
                        """,
                        (row["client_id"], diff, fallback_date, now_str),
                    )

            default_settings = {
                "app_lock_enabled": "1",
                "admin_username": "admin",
                "company_name": DEFAULT_COMPANY_NAME,
                "company_address": DEFAULT_COMPANY_ADDRESS,
                "company_phone": DEFAULT_COMPANY_PHONE,
                "currency": "₹",
                "invoice_prefix": "",
            }
            for k, v in default_settings.items():
                conn.execute(
                    "INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)",
                    (k, v),
                )

            prefix_row = conn.execute(
                "SELECT value FROM settings WHERE key = 'invoice_prefix'"
            ).fetchone()
            if prefix_row and prefix_row["value"] == "INV-":
                conn.execute(
                    "UPDATE settings SET value = '' WHERE key = 'invoice_prefix'"
                )

            # Replace placeholder business info if user hasn't changed it yet
            name_row = conn.execute(
                "SELECT value FROM settings WHERE key = 'company_name'"
            ).fetchone()
            addr_row = conn.execute(
                "SELECT value FROM settings WHERE key = 'company_address'"
            ).fetchone()
            phone_row = conn.execute(
                "SELECT value FROM settings WHERE key = 'company_phone'"
            ).fetchone()
            if (
                name_row
                and name_row["value"] == "My Business"
                and (not addr_row or addr_row["value"] == "")
                and (not phone_row or phone_row["value"] == "")
            ):
                conn.execute(
                    "UPDATE settings SET value = ? WHERE key = 'company_name'",
                    (DEFAULT_COMPANY_NAME,),
                )
                conn.execute(
                    "UPDATE settings SET value = ? WHERE key = 'company_address'",
                    (DEFAULT_COMPANY_ADDRESS,),
                )
                conn.execute(
                    "UPDATE settings SET value = ? WHERE key = 'company_phone'",
                    (DEFAULT_COMPANY_PHONE,),
                )

            # Set default PIN 1234 on first launch
            pin_row = conn.execute(
                "SELECT value FROM settings WHERE key = 'pin_hash'"
            ).fetchone()
            if pin_row is None:
                pin_hash, pin_salt = hash_pin("1234")
                conn.execute(
                    "INSERT INTO settings (key, value) VALUES ('pin_hash', ?)",
                    (pin_hash,),
                )
                conn.execute(
                    "INSERT INTO settings (key, value) VALUES ('pin_salt', ?)",
                    (pin_salt,),
                )

    # --- Settings & Auth ---

    def get_setting(self, key, default=""):
        with self._db_session() as conn:
            row = conn.execute(
                "SELECT value FROM settings WHERE key = ?", (key,)
            ).fetchone()
            if row:
                return row["value"]
            return default

    def set_setting(self, key, value):
        with self._db_session() as conn:
            conn.execute(
                """
                INSERT INTO settings (key, value) VALUES (?, ?)
                ON CONFLICT(key) DO UPDATE SET value = excluded.value
                """,
                (key, value),
            )

    def get_all_settings(self):
        with self._db_session() as conn:
            rows = conn.execute("SELECT key, value FROM settings").fetchall()
            data = {}
            for row in rows:
                data[row["key"]] = row["value"]
            return data

    def is_app_lock_enabled(self):
        return self.get_setting("app_lock_enabled", "1") == "1"

    def set_app_lock_enabled(self, enabled):
        self.set_setting("app_lock_enabled", "1" if enabled else "0")

    def verify_pin(self, pin):
        saved_hash = self.get_setting("pin_hash")
        saved_salt = self.get_setting("pin_salt")
        if not saved_hash or not saved_salt:
            return False
        check_hash, _ = hash_pin(pin, saved_salt)
        return hmac.compare_digest(check_hash, saved_hash)

    def change_pin(self, new_pin):
        if not new_pin.strip():
            raise ValueError("PIN / Password cannot be empty.")
        pin_hash, pin_salt = hash_pin(new_pin)
        self.set_setting("pin_hash", pin_hash)
        self.set_setting("pin_salt", pin_salt)

    def is_using_default_pin(self):
        return self.verify_pin("1234")

    def get_admin_username(self):
        return self.get_setting("admin_username", "admin") or "admin"

    def set_admin_username(self, username):
        clean_user = username.strip()
        if not clean_user:
            raise ValueError("Username cannot be empty.")
        self.set_setting("admin_username", clean_user)

    def verify_login(self, username, password):
        saved_user = self.get_admin_username().strip().lower()
        return username.strip().lower() == saved_user and self.verify_pin(password)

    # --- Backup, Restore & CSV Export ---

    def backup_database(self, destination):
        dest_path = Path(destination)
        dest_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(self.db_path, dest_path)
        return dest_path

    def restore_database(self, source):
        src_path = Path(source)
        if not src_path.exists() or not src_path.is_file():
            raise ValueError("Selected backup file does not exist.")

        # Make sure uploaded file is actually a valid SQLite DB with our tables
        test_conn = sqlite3.connect(src_path)
        try:
            table_rows = test_conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
            tables = {r[0] for r in table_rows}
        except sqlite3.DatabaseError as err:
            raise ValueError("Selected file is not a valid backup database.") from err
        finally:
            test_conn.close()

        needed_tables = {"clients", "products", "invoices", "settings"}
        if not needed_tables.issubset(tables):
            raise ValueError("Selected file is not an Invoice Manager backup file.")

        # Keep a safety copy before overwriting current db
        if self.db_path.exists():
            backup_before = self.db_path.with_name("invoice_app_before_restore.db")
            shutil.copy2(self.db_path, backup_before)

        shutil.copy2(src_path, self.db_path)
        self._setup_tables()

    def export_invoices_csv(self, destination):
        dest_path = Path(destination)
        dest_path.parent.mkdir(parents=True, exist_ok=True)
        invoices = self.list_invoices()

        with dest_path.open("w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f)
            writer.writerow(
                [
                    "Invoice No.",
                    "Date",
                    "Customer Name",
                    "Business Name",
                    "Total Amount",
                    "Paid Amount",
                    "Remaining Amount",
                    "Status",
                    "Last Paid Date",
                ]
            )
            for inv in invoices:
                total = float(inv.get("total_amount", 0.0))
                paid = float(inv.get("paid_amount", 0.0))
                remaining = max(0.0, total - paid)
                writer.writerow(
                    [
                        inv.get("invoice_no", ""),
                        inv.get("date", ""),
                        inv.get("client_name", ""),
                        inv.get("client_business_name", ""),
                        f"{total:.2f}",
                        f"{paid:.2f}",
                        f"{remaining:.2f}",
                        inv.get("status", ""),
                        inv.get("last_paid_date", ""),
                    ]
                )
        return dest_path

    # --- Clients ---

    def add_client(self, name, business_name="", address="", phone=""):
        clean_name = name.strip()
        if not clean_name:
            raise ValueError("Customer name is required.")
        now = datetime.now().isoformat(timespec="seconds")
        with self._db_session() as conn:
            cur = conn.execute(
                """
                INSERT INTO clients (name, business_name, address, phone, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (clean_name, business_name.strip(), address.strip(), phone.strip(), now),
            )
            return int(cur.lastrowid)

    def update_client(self, client_id, name, business_name="", address="", phone=""):
        clean_name = name.strip()
        if not clean_name:
            raise ValueError("Customer name is required.")
        with self._db_session() as conn:
            conn.execute(
                """
                UPDATE clients
                SET name = ?, business_name = ?, address = ?, phone = ?
                WHERE id = ?
                """,
                (clean_name, business_name.strip(), address.strip(), phone.strip(), client_id),
            )
            # Keep client_name synced on existing invoices
            conn.execute(
                "UPDATE invoices SET client_name = ? WHERE client_id = ?",
                (clean_name, client_id),
            )

    def delete_client(self, client_id):
        with self._db_session() as conn:
            row = conn.execute(
                "SELECT name FROM clients WHERE id = ?", (client_id,)
            ).fetchone()
            conn.execute("DELETE FROM payments WHERE client_id = ?", (client_id,))
            if row:
                conn.execute(
                    "DELETE FROM invoices WHERE client_id = ? OR LOWER(client_name) = LOWER(?)",
                    (client_id, row["name"]),
                )
            else:
                conn.execute("DELETE FROM invoices WHERE client_id = ?", (client_id,))
            conn.execute("DELETE FROM clients WHERE id = ?", (client_id,))

    def list_clients(self, search=""):
        sql = """
            SELECT
                c.*,
                COUNT(i.id) AS invoice_count,
                COALESCE(SUM(i.total_amount), 0.0) AS total_billed,
                COALESCE(SUM(i.paid_amount), 0.0) AS total_paid
            FROM clients c
            LEFT JOIN invoices i ON i.client_id = c.id
        """
        params = []
        if search.strip():
            term = f"%{search.strip().lower()}%"
            sql += (
                " WHERE LOWER(c.name) LIKE ? OR LOWER(c.business_name) LIKE ?"
                " OR LOWER(c.phone) LIKE ? OR LOWER(c.address) LIKE ?"
            )
            params.extend([term, term, term, term])
        sql += " GROUP BY c.id ORDER BY LOWER(c.name) ASC, c.id ASC"

        with self._db_session() as conn:
            rows = conn.execute(sql, params).fetchall()
            clients = []
            for row in rows:
                client = dict(row)
                billed = float(client.get("total_billed", 0.0))
                paid = float(client.get("total_paid", 0.0))
                client["total_outstanding"] = round(max(0.0, billed - paid), 2)
                clients.append(client)
            return clients

    def get_client(self, client_id):
        with self._db_session() as conn:
            row = conn.execute(
                "SELECT * FROM clients WHERE id = ?", (client_id,)
            ).fetchone()
            if row:
                return dict(row)
            return None

    def get_or_create_client_by_name(self, name):
        clean_name = name.strip()
        if not clean_name:
            raise ValueError("Customer name is required.")
        with self._db_session() as conn:
            row = conn.execute(
                "SELECT id, name FROM clients WHERE LOWER(name) = LOWER(?) LIMIT 1",
                (clean_name,),
            ).fetchone()
            if row:
                return int(row["id"]), str(row["name"])
        new_id = self.add_client(clean_name)
        return new_id, clean_name

    # --- Client Ledger & Payments ---

    def _get_items_for_invoices(self, conn, invoice_ids):
        items_by_invoice = {}
        if not invoice_ids:
            return items_by_invoice
        placeholders = ",".join("?" for _ in invoice_ids)
        rows = conn.execute(
            f"""
            SELECT invoice_id, product_name, quantity, unit, rate, line_total
            FROM invoice_items
            WHERE invoice_id IN ({placeholders})
            ORDER BY position ASC, id ASC
            """,
            invoice_ids,
        ).fetchall()
        for row in rows:
            inv_id = int(row["invoice_id"])
            if inv_id not in items_by_invoice:
                items_by_invoice[inv_id] = []
            items_by_invoice[inv_id].append(dict(row))
        return items_by_invoice

    def get_client_ledger(self, client_id):
        client = self.get_client(client_id)
        if not client:
            return None

        invoices = self.list_invoices(client_id=client_id)
        total_billed = round(sum(float(inv["total_amount"]) for inv in invoices), 2)
        total_paid = round(sum(float(inv.get("paid_amount", 0.0)) for inv in invoices), 2)
        total_outstanding = round(max(0.0, total_billed - total_paid), 2)

        with self._db_session() as conn:
            inv_ids = [int(inv["id"]) for inv in invoices]
            items_map = self._get_items_for_invoices(conn, inv_ids)
            for inv in invoices:
                inv["items"] = items_map.get(int(inv["id"]), [])

            pay_rows = conn.execute(
                "SELECT * FROM payments WHERE client_id = ? ORDER BY date DESC, id DESC",
                (client_id,),
            ).fetchall()
            payments = [dict(r) for r in pay_rows]

        return {
            "client": client,
            "total_billed": total_billed,
            "total_paid": total_paid,
            "total_outstanding": total_outstanding,
            "invoices": invoices,
            "payments": payments,
        }

    def list_client_invoices_in_range(self, client_id, start_date="", end_date=""):
        client = self.get_client(client_id)
        if not client:
            return []

        from_date = start_date.strip()
        to_date = end_date.strip()
        conditions = ["client_id = ?"]
        params = [client_id]
        if from_date:
            conditions.append("date >= ?")
            params.append(from_date)
        if to_date:
            conditions.append("date <= ?")
            params.append(to_date)

        with self._db_session() as conn:
            rows = conn.execute(
                f"""
                SELECT * FROM invoices
                WHERE {' AND '.join(conditions)}
                ORDER BY date ASC, invoice_seq ASC, id ASC
                """,
                params,
            ).fetchall()
            inv_ids = [int(r["id"]) for r in rows]
            items_map = self._get_items_for_invoices(conn, inv_ids)

            result = []
            for row in rows:
                inv = dict(row)
                inv["items"] = items_map.get(int(row["id"]), [])
                inv["client"] = client
                result.append(inv)
            return result

    def get_client_ledger_statement(self, client_id, start_date="", end_date=""):
        client = self.get_client(client_id)
        if not client:
            return None

        from_date = start_date.strip()
        to_date = end_date.strip()

        with self._db_session() as conn:
            inv_rows = conn.execute(
                """
                SELECT * FROM invoices
                WHERE client_id = ?
                ORDER BY date ASC, invoice_seq ASC, id ASC
                """,
                (client_id,),
            ).fetchall()
            pay_rows = conn.execute(
                """
                SELECT * FROM payments
                WHERE client_id = ?
                ORDER BY date ASC, id ASC
                """,
                (client_id,),
            ).fetchall()

            inv_ids = [int(r["id"]) for r in inv_rows]
            items_map = self._get_items_for_invoices(conn, inv_ids)

        opening_billed = 0.0
        opening_paid = 0.0
        entries = []

        for inv in inv_rows:
            inv_date = str(inv["date"])
            amount = float(inv["total_amount"])

            # Invoices before start_date go into opening balance
            if from_date and inv_date < from_date:
                opening_billed += amount
                continue
            if to_date and inv_date > to_date:
                continue

            iid = int(inv["id"])
            inv_items = items_map.get(iid, [])
            summary = []
            for item in inv_items:
                qty = float(item["quantity"])
                qty_str = str(int(qty)) if qty.is_integer() else f"{qty:.2f}"
                unit_str = f" {item['unit']}" if item["unit"] else ""
                summary.append(
                    f"{item['product_name']} ({qty_str}{unit_str} = {float(item['line_total']):,.2f})"
                )

            entries.append(
                {
                    "date": inv_date,
                    "sort_order": 0,
                    "id": iid,
                    "type": "Invoice",
                    "ref": str(inv["invoice_no"]),
                    "details": ", ".join(summary) if summary else "Invoice Generated",
                    "items": inv_items,
                    "lr_no": str(inv["lr_no"] or "").strip(),
                    "transport_name": str(inv["transport_name"] or "").strip(),
                    "note": str(inv["note"] or "").strip(),
                    "debit": round(amount, 2),
                    "credit": 0.0,
                }
            )

        for pay in pay_rows:
            pay_date = str(pay["date"])
            amount = float(pay["amount"])
            if from_date and pay_date < from_date:
                opening_paid += amount
                continue
            if to_date and pay_date > to_date:
                continue

            note_text = str(pay["note"] or "").strip()
            txn_id = (
                str(pay["transaction_id"] or "").strip()
                if "transaction_id" in pay.keys()
                else ""
            )
            entries.append(
                {
                    "date": pay_date,
                    "sort_order": 1,
                    "id": int(pay["id"]),
                    "type": "Payment",
                    "ref": "Payment",
                    "details": note_text if note_text else "Payment Received",
                    "transaction_id": txn_id,
                    "note": note_text,
                    "debit": 0.0,
                    "credit": round(amount, 2),
                }
            )

        entries.sort(key=lambda item: (item["date"], item["sort_order"], item["id"]))

        opening_balance = round(opening_billed - opening_paid, 2)
        running_balance = opening_balance
        period_billed = 0.0
        period_paid = 0.0

        for entry in entries:
            period_billed += entry["debit"]
            period_paid += entry["credit"]
            running_balance = round(running_balance + entry["debit"] - entry["credit"], 2)
            entry["running_balance"] = running_balance

        period_billed = round(period_billed, 2)
        period_paid = round(period_paid, 2)
        closing_balance = round(opening_balance + period_billed - period_paid, 2)

        return {
            "client": client,
            "start_date": from_date,
            "end_date": to_date,
            "opening_billed": round(opening_billed, 2),
            "opening_paid": round(opening_paid, 2),
            "opening_balance": opening_balance,
            "period_billed": period_billed,
            "period_paid": period_paid,
            "closing_balance": closing_balance,
            "entries": entries,
        }

    def receive_client_payment(
        self, client_id, amount, date_str, note="", invoice_id=None, transaction_id=""
    ):
        if amount <= 0:
            raise ValueError("Payment amount must be greater than 0.")
        now = datetime.now().isoformat(timespec="seconds")

        with self._db_session() as conn:
            cur = conn.execute(
                """
                INSERT INTO payments (
                    client_id, invoice_id, amount, date, transaction_id, note, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    client_id,
                    invoice_id,
                    round(amount, 2),
                    date_str.strip(),
                    transaction_id.strip(),
                    note.strip(),
                    now,
                ),
            )
            payment_id = int(cur.lastrowid)

            if invoice_id is not None:
                inv_rows = conn.execute(
                    "SELECT id, total_amount, paid_amount FROM invoices WHERE id = ? AND client_id = ?",
                    (invoice_id, client_id),
                ).fetchall()
            else:
                # Settle oldest unpaid invoices first
                inv_rows = conn.execute(
                    """
                    SELECT id, total_amount, paid_amount FROM invoices
                    WHERE client_id = ? AND status != 'Paid'
                    ORDER BY date ASC, invoice_seq ASC, id ASC
                    """,
                    (client_id,),
                ).fetchall()

            left_to_apply = round(float(amount), 2)
            for inv in inv_rows:
                if left_to_apply <= 0:
                    break
                total = float(inv["total_amount"])
                paid_so_far = float(inv["paid_amount"])
                due = round(max(0.0, total - paid_so_far), 2)
                if due <= 0:
                    continue

                used = min(left_to_apply, due)
                updated_paid = round(paid_so_far + used, 2)
                updated_status = "Paid" if updated_paid >= total - 0.005 else "Partial"
                conn.execute(
                    """
                    UPDATE invoices
                    SET paid_amount = ?, last_paid_date = ?, status = ?, updated_at = ?
                    WHERE id = ?
                    """,
                    (updated_paid, date_str.strip(), updated_status, now, inv["id"]),
                )
                left_to_apply = round(left_to_apply - used, 2)

            return payment_id

    def _recalculate_client_invoices(self, conn, client_id):
        # Re-run all client payments in chronological order to update paid_amount/status
        now = datetime.now().isoformat(timespec="seconds")
        inv_rows = conn.execute(
            """
            SELECT id, total_amount, paid_amount, last_paid_date, status
            FROM invoices
            WHERE client_id = ?
            ORDER BY date ASC, invoice_seq ASC, id ASC
            """,
            (client_id,),
        ).fetchall()
        if not inv_rows:
            return

        states = {}
        ordered_ids = []
        for inv in inv_rows:
            iid = int(inv["id"])
            ordered_ids.append(iid)
            states[iid] = {
                "total": float(inv["total_amount"]),
                "old_paid": float(inv["paid_amount"]),
                "old_date": str(inv["last_paid_date"] or ""),
                "old_status": str(inv["status"]),
                "paid": 0.0,
                "last_date": "",
            }

        pay_rows = conn.execute(
            "SELECT id, invoice_id, amount, date FROM payments WHERE client_id = ? ORDER BY date ASC, id ASC",
            (client_id,),
        ).fetchall()

        for pay in pay_rows:
            left = round(float(pay["amount"]), 2)
            pay_date = str(pay["date"]).strip()
            linked_inv_id = pay["invoice_id"]

            if linked_inv_id is not None and int(linked_inv_id) in states:
                st = states[int(linked_inv_id)]
                due = round(max(0.0, st["total"] - st["paid"]), 2)
                applied = min(left, due)
                if applied > 0:
                    st["paid"] = round(st["paid"] + applied, 2)
                    st["last_date"] = pay_date
                continue

            for iid in ordered_ids:
                if left <= 0:
                    break
                st = states[iid]
                due = round(max(0.0, st["total"] - st["paid"]), 2)
                if due <= 0:
                    continue
                applied = min(left, due)
                st["paid"] = round(st["paid"] + applied, 2)
                st["last_date"] = pay_date
                left = round(left - applied, 2)

        for iid in ordered_ids:
            st = states[iid]
            total = st["total"]
            new_paid = st["paid"]
            new_date = st["last_date"]

            if total <= 0.005:
                new_status = "Paid" if new_paid > 0.005 else "Unpaid"
            elif new_paid >= total - 0.005:
                new_status = "Paid"
            elif new_paid > 0.005:
                new_status = "Partial"
            else:
                new_status = "Unpaid"

            changed = (
                abs(new_paid - st["old_paid"]) > 0.001
                or new_date != st["old_date"]
                or new_status != st["old_status"]
            )
            if changed:
                conn.execute(
                    """
                    UPDATE invoices
                    SET paid_amount = ?, last_paid_date = ?, status = ?, updated_at = ?
                    WHERE id = ?
                    """,
                    (new_paid, new_date, new_status, now, iid),
                )

    def get_payment(self, payment_id):
        with self._db_session() as conn:
            row = conn.execute(
                "SELECT * FROM payments WHERE id = ?", (payment_id,)
            ).fetchone()
            return dict(row) if row else None

    def update_payment(
        self, payment_id, amount, date_str, note="", transaction_id="", invoice_id=None
    ):
        if amount <= 0:
            raise ValueError("Payment amount must be greater than 0.")
        clean_date = date_str.strip()
        if not clean_date:
            raise ValueError("Payment date is required.")

        with self._db_session() as conn:
            row = conn.execute(
                "SELECT client_id FROM payments WHERE id = ?", (payment_id,)
            ).fetchone()
            if not row:
                raise ValueError("Payment record not found.")
            client_id = int(row["client_id"])

            target_inv_id = invoice_id
            if target_inv_id is not None:
                inv_check = conn.execute(
                    "SELECT id FROM invoices WHERE id = ? AND client_id = ?",
                    (target_inv_id, client_id),
                ).fetchone()
                if not inv_check:
                    target_inv_id = None

            conn.execute(
                """
                UPDATE payments
                SET invoice_id = ?, amount = ?, date = ?, transaction_id = ?, note = ?
                WHERE id = ?
                """,
                (
                    target_inv_id,
                    round(float(amount), 2),
                    clean_date,
                    transaction_id.strip(),
                    note.strip(),
                    payment_id,
                ),
            )
            self._recalculate_client_invoices(conn, client_id)
            return client_id

    def delete_payment(self, payment_id):
        with self._db_session() as conn:
            row = conn.execute(
                "SELECT client_id FROM payments WHERE id = ?", (payment_id,)
            ).fetchone()
            if not row:
                raise ValueError("Payment record not found.")
            client_id = int(row["client_id"])
            conn.execute("DELETE FROM payments WHERE id = ?", (payment_id,))
            self._recalculate_client_invoices(conn, client_id)
            return client_id

    def list_all_payments(self, descending=True):
        order_dir = "DESC" if descending else "ASC"
        sql = f"""
            SELECT
                p.*,
                COALESCE(c.name, '') AS client_name,
                COALESCE(c.business_name, '') AS client_business_name,
                COALESCE(i.invoice_no, '') AS invoice_no,
                COALESCE(i.date, '') AS invoice_date
            FROM payments p
            LEFT JOIN clients c ON c.id = p.client_id
            LEFT JOIN invoices i ON i.id = p.invoice_id
            ORDER BY p.date {order_dir}, p.id {order_dir}
        """
        with self._db_session() as conn:
            rows = conn.execute(sql).fetchall()
            return [dict(r) for r in rows]

    # --- Products ---

    def add_product(self, name, unit):
        clean_name = name.strip()
        clean_unit = unit.strip()
        if not clean_name:
            raise ValueError("Product name is required.")
        if not clean_unit:
            raise ValueError("Product unit is required.")
        now = datetime.now().isoformat(timespec="seconds")
        with self._db_session() as conn:
            cur = conn.execute(
                "INSERT INTO products (name, unit, created_at) VALUES (?, ?, ?)",
                (clean_name, clean_unit, now),
            )
            return int(cur.lastrowid)

    def update_product(self, product_id, name, unit):
        clean_name = name.strip()
        clean_unit = unit.strip()
        if not clean_name:
            raise ValueError("Product name is required.")
        if not clean_unit:
            raise ValueError("Product unit is required.")
        with self._db_session() as conn:
            conn.execute(
                "UPDATE products SET name = ?, unit = ? WHERE id = ?",
                (clean_name, clean_unit, product_id),
            )

    def delete_product(self, product_id):
        with self._db_session() as conn:
            conn.execute("DELETE FROM products WHERE id = ?", (product_id,))

    def list_products(self, search=""):
        sql = "SELECT * FROM products"
        params = []
        if search.strip():
            term = f"%{search.strip().lower()}%"
            sql += " WHERE LOWER(name) LIKE ? OR LOWER(unit) LIKE ?"
            params.extend([term, term])
        sql += " ORDER BY LOWER(name) ASC, id ASC"
        with self._db_session() as conn:
            rows = conn.execute(sql, params).fetchall()
            return [dict(r) for r in rows]

    # --- Invoices ---

    def get_next_invoice_number(self):
        prefix = self.get_setting("invoice_prefix", "")
        with self._db_session() as conn:
            row = conn.execute(
                "SELECT COALESCE(MAX(invoice_seq), 0) AS max_seq FROM invoices"
            ).fetchone()
            seq = int(row["max_seq"]) + 1
            while True:
                candidate = f"{prefix}{seq}"
                exists = conn.execute(
                    "SELECT 1 FROM invoices WHERE invoice_no = ?", (candidate,)
                ).fetchone()
                if not exists:
                    return seq, candidate
                seq += 1

    def _clean_invoice_number(self, raw_no):
        clean = raw_no.strip()
        if not clean:
            raise ValueError("Invoice number cannot be empty.")
        prefix = self.get_setting("invoice_prefix", "")
        if not prefix:
            if not clean.isdigit():
                raise ValueError("Invoice number must be numbers only (e.g. 0, 1, 2, 105).")
            return str(int(clean))
        return clean

    def _prepare_items(self, items):
        clean_items = []
        total = 0.0
        for idx, item in enumerate(items, start=1):
            pname = str(item.get("product_name", "")).strip()
            unit = str(item.get("unit", "")).strip()
            qty = float(item.get("quantity", 0))
            rate = float(item.get("rate", 0))
            if not pname:
                raise ValueError(f"Row {idx}: Product name is required.")
            if qty <= 0:
                raise ValueError(f"Row {idx}: Quantity must be greater than 0.")
            if rate < 0:
                raise ValueError(f"Row {idx}: Rate cannot be negative.")
            line_amt = round(qty * rate, 2)
            total += line_amt
            clean_items.append(
                {
                    "product_name": pname,
                    "quantity": qty,
                    "unit": unit,
                    "rate": rate,
                    "line_total": line_amt,
                    "position": idx,
                }
            )
        return clean_items, round(total, 2)

    def _save_invoice_items(self, conn, invoice_id, items):
        for item in items:
            conn.execute(
                """
                INSERT INTO invoice_items (
                    invoice_id, product_name, quantity, unit, rate, line_total, position
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    invoice_id,
                    item["product_name"],
                    item["quantity"],
                    item["unit"],
                    item["rate"],
                    item["line_total"],
                    item["position"],
                ),
            )

    def create_invoice(
        self,
        date_str,
        client_name,
        items,
        invoice_no=None,
        status="Unpaid",
        lr_no="",
        transport_name="",
        note="",
    ):
        if not items:
            raise ValueError("At least one item row is required.")
        client_id, saved_client_name = self.get_or_create_client_by_name(client_name)
        seq, auto_no = self.get_next_invoice_number()

        if invoice_no is not None and invoice_no.strip():
            final_no = self._clean_invoice_number(invoice_no)
            if final_no.isdigit():
                seq = int(final_no)
        else:
            final_no = auto_no

        clean_items, grand_total = self._prepare_items(items)
        paid_amount = grand_total if status == "Paid" else 0.0
        last_paid_date = date_str.strip() if status == "Paid" else ""
        now = datetime.now().isoformat(timespec="seconds")

        with self._db_session() as conn:
            duplicate = conn.execute(
                "SELECT 1 FROM invoices WHERE invoice_no = ?", (final_no,)
            ).fetchone()
            if duplicate:
                raise ValueError(
                    f"Invoice number '{final_no}' already exists. Please choose another number."
                )

            cur = conn.execute(
                """
                INSERT INTO invoices (
                    invoice_seq, invoice_no, date, client_id, client_name,
                    total_amount, paid_amount, last_paid_date,
                    lr_no, transport_name, note,
                    status, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    seq,
                    final_no,
                    date_str.strip(),
                    client_id,
                    saved_client_name,
                    grand_total,
                    paid_amount,
                    last_paid_date,
                    lr_no.strip(),
                    transport_name.strip(),
                    note.strip(),
                    status,
                    now,
                    now,
                ),
            )
            invoice_id = int(cur.lastrowid)
            self._save_invoice_items(conn, invoice_id, clean_items)
            return invoice_id

    def update_invoice(
        self,
        invoice_id,
        date_str,
        client_name,
        items,
        invoice_no=None,
        lr_no="",
        transport_name="",
        note="",
    ):
        if not items:
            raise ValueError("At least one item row is required.")
        client_id, saved_client_name = self.get_or_create_client_by_name(client_name)
        clean_items, grand_total = self._prepare_items(items)
        now = datetime.now().isoformat(timespec="seconds")

        with self._db_session() as conn:
            existing = conn.execute(
                "SELECT invoice_no, invoice_seq, paid_amount, status FROM invoices WHERE id = ?",
                (invoice_id,),
            ).fetchone()
            if not existing:
                raise ValueError("Invoice not found.")

            final_no = existing["invoice_no"]
            final_seq = int(existing["invoice_seq"])
            if invoice_no is not None and invoice_no.strip():
                final_no = self._clean_invoice_number(invoice_no)
                if final_no.isdigit():
                    final_seq = int(final_no)
                duplicate = conn.execute(
                    "SELECT 1 FROM invoices WHERE invoice_no = ? AND id != ?",
                    (final_no, invoice_id),
                ).fetchone()
                if duplicate:
                    raise ValueError(
                        f"Invoice number '{final_no}' already exists. Please choose another number."
                    )

            paid_amount = float(existing["paid_amount"])
            if paid_amount >= grand_total - 0.005 and grand_total > 0:
                paid_amount = grand_total
                new_status = "Paid"
            elif paid_amount > 0:
                new_status = "Partial"
            else:
                new_status = "Unpaid"

            conn.execute(
                """
                UPDATE invoices
                SET invoice_seq = ?, invoice_no = ?, date = ?, client_id = ?, client_name = ?,
                    total_amount = ?, paid_amount = ?,
                    lr_no = ?, transport_name = ?, note = ?,
                    status = ?, updated_at = ?
                WHERE id = ?
                """,
                (
                    final_seq,
                    final_no,
                    date_str.strip(),
                    client_id,
                    saved_client_name,
                    grand_total,
                    paid_amount,
                    lr_no.strip(),
                    transport_name.strip(),
                    note.strip(),
                    new_status,
                    now,
                    invoice_id,
                ),
            )
            conn.execute("DELETE FROM invoice_items WHERE invoice_id = ?", (invoice_id,))
            self._save_invoice_items(conn, invoice_id, clean_items)

    def set_invoice_status(self, invoice_id, status):
        if status not in ("Paid", "Unpaid"):
            raise ValueError("Status must be 'Paid' or 'Unpaid'.")
        now = datetime.now().isoformat(timespec="seconds")
        today_str = date.today().strftime("%Y-%m-%d")

        with self._db_session() as conn:
            inv = conn.execute(
                "SELECT client_id, invoice_no, total_amount, paid_amount FROM invoices WHERE id = ?",
                (invoice_id,),
            ).fetchone()
            if status == "Paid":
                if inv and inv["client_id"] is not None:
                    due = round(float(inv["total_amount"]) - float(inv["paid_amount"]), 2)
                    if due > 0.005:
                        conn.execute(
                            """
                            INSERT INTO payments (client_id, invoice_id, amount, date, note, created_at)
                            VALUES (?, ?, ?, ?, ?, ?)
                            """,
                            (
                                inv["client_id"],
                                invoice_id,
                                due,
                                today_str,
                                f"Marked Paid ({inv['invoice_no']})",
                                now,
                            ),
                        )
                conn.execute(
                    """
                    UPDATE invoices
                    SET status = 'Paid', paid_amount = total_amount, last_paid_date = ?, updated_at = ?
                    WHERE id = ?
                    """,
                    (today_str, now, invoice_id),
                )
            else:
                conn.execute("DELETE FROM payments WHERE invoice_id = ?", (invoice_id,))
                conn.execute(
                    """
                    UPDATE invoices
                    SET status = 'Unpaid', paid_amount = 0.0, last_paid_date = '', updated_at = ?
                    WHERE id = ?
                    """,
                    (now, invoice_id),
                )

    def delete_invoice(self, invoice_id):
        with self._db_session() as conn:
            conn.execute("DELETE FROM invoices WHERE id = ?", (invoice_id,))

    @staticmethod
    def get_overdue_cutoff_str():
        return (date.today() - timedelta(days=30)).strftime("%Y-%m-%d")

    def list_invoices(
        self,
        search="",
        client_id=None,
        unpaid_only=False,
        overdue_only=False,
        descending=False,
    ):
        sql = """
            SELECT i.*, COALESCE(c.business_name, '') AS client_business_name
            FROM invoices i
            LEFT JOIN clients c ON c.id = i.client_id
        """
        conditions = []
        params = []

        if client_id is not None:
            conditions.append("i.client_id = ?")
            params.append(client_id)

        if overdue_only:
            conditions.append("i.status != 'Paid' AND i.date <= ?")
            params.append(self.get_overdue_cutoff_str())
        elif unpaid_only:
            conditions.append("i.status != 'Paid'")

        if search.strip():
            term = f"%{search.strip().lower()}%"
            conditions.append(
                "(LOWER(i.invoice_no) LIKE ? OR LOWER(i.client_name) LIKE ?"
                " OR LOWER(COALESCE(c.business_name, '')) LIKE ?)"
            )
            params.extend([term, term, term])

        if conditions:
            sql += " WHERE " + " AND ".join(conditions)

        order_dir = "DESC" if descending else "ASC"
        sql += f" ORDER BY i.invoice_seq {order_dir}, i.id {order_dir}"

        with self._db_session() as conn:
            rows = conn.execute(sql, params).fetchall()
            return [dict(r) for r in rows]

    def get_unpaid_count(self):
        with self._db_session() as conn:
            row = conn.execute(
                "SELECT COUNT(*) FROM invoices WHERE status != 'Paid'"
            ).fetchone()
            return int(row[0])

    def get_overdue_count(self):
        cutoff = self.get_overdue_cutoff_str()
        with self._db_session() as conn:
            row = conn.execute(
                "SELECT COUNT(*) FROM invoices WHERE status != 'Paid' AND date <= ?",
                (cutoff,),
            ).fetchone()
            return int(row[0])

    def get_invoice(self, invoice_id):
        with self._db_session() as conn:
            row = conn.execute(
                "SELECT * FROM invoices WHERE id = ?", (invoice_id,)
            ).fetchone()
            if not row:
                return None

            invoice = dict(row)
            item_rows = conn.execute(
                "SELECT * FROM invoice_items WHERE invoice_id = ? ORDER BY position ASC, id ASC",
                (invoice_id,),
            ).fetchall()
            invoice["items"] = [dict(it) for it in item_rows]

            client_data = None
            if invoice.get("client_id"):
                c_row = conn.execute(
                    "SELECT * FROM clients WHERE id = ?", (invoice["client_id"],)
                ).fetchone()
                if c_row:
                    client_data = dict(c_row)
            invoice["client"] = client_data
            return invoice

    def get_dashboard_stats(self):
        cutoff = self.get_overdue_cutoff_str()
        with self._db_session() as conn:
            total_invoices = conn.execute("SELECT COUNT(*) FROM invoices").fetchone()[0]
            overdue_invoices = conn.execute(
                "SELECT COUNT(*) FROM invoices WHERE status != 'Paid' AND date <= ?",
                (cutoff,),
            ).fetchone()[0]
            total_billed = conn.execute(
                "SELECT COALESCE(SUM(total_amount), 0.0) FROM invoices"
            ).fetchone()[0]
            total_paid = conn.execute(
                "SELECT COALESCE(SUM(paid_amount), 0.0) FROM invoices"
            ).fetchone()[0]
            total_clients = conn.execute("SELECT COUNT(*) FROM clients").fetchone()[0]
            total_products = conn.execute("SELECT COUNT(*) FROM products").fetchone()[0]

            return {
                "total_invoices": int(total_invoices),
                "unpaid_invoices": int(overdue_invoices),
                "total_billed": float(total_billed),
                "total_outstanding": round(max(0.0, float(total_billed) - float(total_paid)), 2),
                "total_clients": int(total_clients),
                "total_products": int(total_products),
            }
