import io
import tempfile
import unittest
import zipfile
from datetime import date, timedelta
from pathlib import Path

from database import Database
from printing import (
    amount_in_words,
    render_invoice_html,
    render_ledger_html,
    save_invoice_to_path,
)
from web_app import create_app


class TestDatabaseAndPrinting(unittest.TestCase):
    def setUp(self):
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp_dir.name) / "test_invoices.db"
        self.db = Database(self.db_path)

    def tearDown(self):
        self.tmp_dir.cleanup()

    def test_app_lock_and_login_credentials(self):
        settings = self.db.get_all_settings()
        self.assertEqual(settings["company_name"], "ANKITA TRADERS")
        self.assertEqual(self.db.get_admin_username(), "admin")
        self.assertTrue(self.db.verify_login("admin", "1234"))
        self.assertFalse(self.db.verify_login("admin", "wrong"))

        self.db.set_admin_username("rajesh")
        self.db.change_pin("mysecret99")
        self.assertTrue(self.db.verify_login("rajesh", "mysecret99"))
        self.assertFalse(self.db.verify_login("admin", "1234"))

    def test_clients_and_oldest_bill_ledger_settlement(self):
        cid = self.db.add_client(
            "Rahul Sharma",
            business_name="Sharma Enterprises",
            address="Ulhasnagar",
            phone="9999988888",
        )
        inv_old = self.db.create_invoice(
            date_str="2026-10-01",
            client_name="Rahul Sharma",
            items=[{"product_name": "Oil Can", "quantity": 20, "unit": "tin", "rate": 1000.0}],
        )
        inv_new = self.db.create_invoice(
            date_str="2026-11-15",
            client_name="Rahul Sharma",
            items=[{"product_name": "Rice Bag", "quantity": 30, "unit": "bag", "rate": 1000.0}],
        )

        self.db.receive_client_payment(cid, amount=5000.0, date_str="2026-11-30", note="Part 1")

        older = self.db.get_invoice(inv_old)
        newer = self.db.get_invoice(inv_new)
        self.assertEqual(older["paid_amount"], 5000.0)
        self.assertEqual(older["total_amount"] - older["paid_amount"], 15000.0)
        self.assertEqual(older["last_paid_date"], "2026-11-30")
        self.assertEqual(older["status"], "Partial")
        self.assertEqual(newer["paid_amount"], 0.0)

        ledger = self.db.get_client_ledger(cid)
        self.assertEqual(ledger["total_billed"], 50000.0)
        self.assertEqual(ledger["total_paid"], 5000.0)
        self.assertEqual(ledger["total_outstanding"], 45000.0)

    def test_overdue_30_days_rule(self):
        self.db.add_client("Test Client")
        today = date.today()
        d_today = today.strftime("%Y-%m-%d")
        d_15 = (today - timedelta(days=15)).strftime("%Y-%m-%d")
        d_30 = (today - timedelta(days=30)).strftime("%Y-%m-%d")

        self.db.create_invoice(
            date_str=d_today,
            client_name="Test Client",
            items=[{"product_name": "Item A", "quantity": 1, "unit": "Pcs", "rate": 100.0}],
        )
        self.db.create_invoice(
            date_str=d_15,
            client_name="Test Client",
            items=[{"product_name": "Item B", "quantity": 1, "unit": "Pcs", "rate": 200.0}],
        )
        id_30 = self.db.create_invoice(
            date_str=d_30,
            client_name="Test Client",
            items=[{"product_name": "Item C", "quantity": 1, "unit": "Pcs", "rate": 300.0}],
        )

        self.assertEqual(self.db.get_overdue_count(), 1)
        overdue_list = self.db.list_invoices(overdue_only=True)
        self.assertEqual([i["id"] for i in overdue_list], [id_30])

        self.db.set_invoice_status(id_30, "Paid")
        self.assertEqual(self.db.get_overdue_count(), 0)

    def test_custom_pdf_matching_print_layout(self):
        self.db.add_client(
            "Divesh",
            business_name="Divesh Enterprises",
            address="Ulhasnagar, Maharashtra",
            phone="9876543210",
        )
        inv_id = self.db.create_invoice(
            date_str="2026-08-10",
            client_name="Divesh",
            items=[{"product_name": "Brass Nutel Patti", "quantity": 10, "unit": "Pcs", "rate": 1250.0}],
            invoice_no="101",
        )
        inv = self.db.get_invoice(inv_id)
        settings = self.db.get_all_settings()

        self.assertEqual(amount_in_words(12500.0, "₹"), "Twelve Thousand Five Hundred Only")
        html_out = render_invoice_html(inv, settings, auto_print=False)
        self.assertNotIn("Shree Sai Ram", html_out)
        for expected in (
            "|| ॐ साईं राम ||",
            "ANKITA TRADERS Logo",
            "data:image/png;base64,",
            "101",
            "10/08/2026",
            "Twelve Thousand Five Hundred Only",
            "✂ CUT HERE",
        ):
            self.assertIn(expected, html_out)
        self.assertEqual(html_out.count("For Customer"), 2)

        local_copy = save_invoice_to_path(
            inv, settings, Path(self.tmp_dir.name) / "custom_save" / "101.html"
        )
        self.assertTrue(local_copy.exists())

    def test_auto_and_custom_numeric_invoice_numbers(self):
        self.db.add_client("Num Client")
        _, next1 = self.db.get_next_invoice_number()
        self.assertEqual(next1, "1")

        id1 = self.db.create_invoice(
            date_str="2026-11-30",
            client_name="Num Client",
            items=[{"product_name": "Item", "quantity": 1, "unit": "Pcs", "rate": 10.0}],
        )
        self.assertEqual(self.db.get_invoice(id1)["invoice_no"], "1")

        id0 = self.db.create_invoice(
            date_str="2026-11-30",
            client_name="Num Client",
            items=[{"product_name": "Item", "quantity": 1, "unit": "Pcs", "rate": 10.0}],
            invoice_no="0",
        )
        self.assertEqual(self.db.get_invoice(id0)["invoice_no"], "0")

        id_big = self.db.create_invoice(
            date_str="2026-11-30",
            client_name="Num Client",
            items=[{"product_name": "Item", "quantity": 1, "unit": "Pcs", "rate": 10.0}],
            invoice_no="123456",
        )
        self.assertEqual(self.db.get_invoice(id_big)["invoice_no"], "123456")

        with self.assertRaises(ValueError):
            self.db.create_invoice(
                date_str="2026-11-30",
                client_name="Num Client",
                items=[{"product_name": "Item", "quantity": 1, "unit": "Pcs", "rate": 10.0}],
                invoice_no="123456",
            )
        with self.assertRaises(ValueError):
            self.db.create_invoice(
                date_str="2026-11-30",
                client_name="Num Client",
                items=[{"product_name": "Item", "quantity": 1, "unit": "Pcs", "rate": 10.0}],
                invoice_no="ABC-1",
            )

    def test_delete_client_deletes_invoices_and_backup_restore(self):
        cid = self.db.add_client("Client To Delete", business_name="Del Biz")
        self.db.add_product("Prod A", "Pcs")
        self.db.create_invoice(
            date_str="2026-11-30",
            client_name="Client To Delete",
            items=[{"product_name": "Prod A", "quantity": 2, "unit": "Pcs", "rate": 100.0}],
        )

        backup_path = Path(self.tmp_dir.name) / "full_backup.db"
        self.db.backup_database(backup_path)
        self.db.delete_client(cid)
        self.assertEqual(self.db.list_invoices(), [])

        new_pc_db = Database(Path(self.tmp_dir.name) / "new_pc.db")
        new_pc_db.restore_database(backup_path)
        self.assertEqual(len(new_pc_db.list_clients()), 1)
        self.assertEqual(len(new_pc_db.list_invoices()), 1)

    def test_flask_web_ui_end_to_end(self):
        app = create_app(db=self.db)
        app.config["TESTING"] = True
        client = app.test_client()

        r = client.get("/", follow_redirects=False)
        self.assertEqual(r.status_code, 302)
        self.assertIn("/login", r.headers["Location"])

        login_page = client.get("/login")
        html_login = login_page.get_data(as_text=True)
        self.assertEqual(login_page.status_code, 200)
        self.assertIn("ANKITA TRADERS", html_login)
        self.assertIn("|| ॐ साईं राम ||", html_login)
        self.assertIn('alt="AT Logo"', html_login)
        self.assertIn("data:image/png;base64,", html_login)
        self.assertNotIn("Inventory Management System", html_login)

        r_auth = client.post("/login", data={"username": "admin", "password": "1234"}, follow_redirects=True)
        self.assertEqual(r_auth.status_code, 200)
        self.assertIn("ANKITA TRADERS — Dashboard", r_auth.get_data(as_text=True))

        client.post(
            "/clients/save",
            data={"name": "Yash", "business_name": "Yash Store", "phone": "9999900000", "address": "Ulhasnagar"},
            follow_redirects=True,
        )
        client.post("/products/save", data={"name": "Bolt", "unit": "Box"}, follow_redirects=True)

        gen_html = client.get("/generate").get_data(as_text=True)
        self.assertNotIn('type="number"', gen_html)
        self.assertIn('placeholder="Qty"', gen_html)
        self.assertIn('placeholder="Rate"', gen_html)
        items_section = gen_html.split('id="itemsBody"')[1]
        self.assertNotIn('value="1"', items_section)
        self.assertNotIn('value="0"', items_section)

        js_resp = client.get("/static/app.js")
        js_text = js_resp.get_data(as_text=True)
        js_resp.close()
        self.assertIn("ArrowDown", js_text)
        self.assertIn("ArrowUp", js_text)

        today_str = date.today().strftime("%Y-%m-%d")
        old_str = (date.today() - timedelta(days=35)).strftime("%Y-%m-%d")
        client.post(
            "/invoices/create",
            data={
                "date": today_str,
                "client_name": "Yash",
                "product_name[]": ["Bolt"],
                "quantity[]": ["2"],
                "unit[]": ["Box"],
                "rate[]": ["500"],
                "action": "save",
            },
            follow_redirects=True,
        )
        client.post(
            "/invoices/create",
            data={
                "date": old_str,
                "client_name": "Yash",
                "product_name[]": ["Bolt"],
                "quantity[]": ["1"],
                "unit[]": ["Box"],
                "rate[]": ["1000"],
                "action": "save",
            },
            follow_redirects=True,
        )

        inv_html = client.get("/invoices").get_data(as_text=True)
        self.assertIn("<strong>1</strong>", inv_html)
        self.assertIn("<strong>2</strong>", inv_html)
        self.assertNotIn("INV-0001", inv_html)
        self.assertIn("row-overdue", inv_html)

        overdue_html = client.get("/overdue").get_data(as_text=True)
        self.assertIn("<strong>2</strong>", overdue_html)
        self.assertNotIn("<strong>1</strong>", overdue_html)

        yash = self.db.list_clients()[0]
        ledger_resp = client.post(
            f"/clients/{yash['id']}/payment",
            data={"amount": "400", "date": today_str, "note": "Cash", "invoice_id": ""},
            follow_redirects=True,
        ).get_data(as_text=True)
        self.assertIn("Paid on:", ledger_resp)
        self.assertIn("Remaining:", ledger_resp)

        invs = self.db.list_invoices()
        self.assertEqual(client.get(f"/invoices/{invs[0]['id']}/view").status_code, 200)
        self.assertEqual(client.get(f"/invoices/{invs[0]['id']}/print").status_code, 200)
        save_resp = client.get(f"/invoices/{invs[0]['id']}/save")
        self.assertEqual(save_resp.status_code, 200)
        save_resp.close()

        bkp_resp = client.get("/admin/backup")
        self.assertEqual(bkp_resp.status_code, 200)
        bkp_bytes = bkp_resp.data
        bkp_resp.close()

        client.post(f"/clients/{yash['id']}/delete", follow_redirects=True)
        self.assertEqual(self.db.list_invoices(), [])

        rest_resp = client.post(
            "/admin/restore",
            data={"backup_file": (io.BytesIO(bkp_bytes), "backup.db")},
            content_type="multipart/form-data",
            follow_redirects=True,
        )
        self.assertEqual(rest_resp.status_code, 200)
        self.assertEqual(len(self.db.list_invoices()), 2)

        ledger_print = client.get(
            f"/clients/{yash['id']}/ledger/print?start_date=2026-10-01&end_date=2026-10-31"
        )
        self.assertEqual(ledger_print.status_code, 200)
        self.assertIn("CLIENT LEDGER STATEMENT", ledger_print.get_data(as_text=True))

        ledger_save = client.get(
            f"/clients/{yash['id']}/ledger/save?start_date=2026-10-01&end_date=2026-10-31"
        )
        self.assertEqual(ledger_save.status_code, 200)
        ledger_save.close()

    def test_custom_date_ledger_print_statement(self):
        cid = self.db.add_client(
            "Rahul",
            business_name="Rahul Traders",
            address="Ulhasnagar",
            phone="9876543210",
        )
        self.db.create_invoice(
            date_str="2026-08-10",
            client_name="Rahul",
            items=[{"product_name": "Item 1", "quantity": 15, "unit": "Pcs", "rate": 1000.0}],
            invoice_no="101",
        )
        self.db.create_invoice(
            date_str="2026-09-12",
            client_name="Rahul",
            items=[{"product_name": "Item 2", "quantity": 10, "unit": "Pcs", "rate": 1000.0}],
            invoice_no="102",
        )
        self.db.receive_client_payment(cid, amount=15000.0, date_str="2026-09-20", note="Sep Pay")

        self.db.create_invoice(
            date_str="2026-10-05",
            client_name="Rahul",
            items=[{"product_name": "Item 3", "quantity": 12, "unit": "Pcs", "rate": 1000.0}],
            invoice_no="103",
        )
        self.db.receive_client_payment(cid, amount=5000.0, date_str="2026-10-14", note="Oct Cash")
        self.db.create_invoice(
            date_str="2026-10-22",
            client_name="Rahul",
            items=[{"product_name": "Item 4", "quantity": 8, "unit": "Pcs", "rate": 1000.0}],
            invoice_no="104",
        )

        # Outside October range
        self.db.create_invoice(
            date_str="2026-11-05",
            client_name="Rahul",
            items=[{"product_name": "Item 5", "quantity": 9, "unit": "Pcs", "rate": 1000.0}],
            invoice_no="999",
        )

        stmt = self.db.get_client_ledger_statement(
            cid, start_date="2026-10-01", end_date="2026-10-31"
        )
        self.assertEqual(stmt["opening_balance"], 10000.0)
        self.assertEqual(stmt["period_billed"], 20000.0)
        self.assertEqual(stmt["period_paid"], 5000.0)
        self.assertEqual(stmt["closing_balance"], 25000.0)

        refs = [e["ref"] for e in stmt["entries"]]
        self.assertEqual(refs, ["103", "Payment", "104"])
        self.assertEqual([e["running_balance"] for e in stmt["entries"]], [22000.0, 17000.0, 25000.0])

        html_out = render_ledger_html(stmt, self.db.get_all_settings(), auto_print=False)
        for expected in (
            "|| ॐ साईं राम ||",
            "CLIENT LEDGER STATEMENT",
            "01/10/2026 to 31/10/2026",
            "Opening Balance",
            "10,000.00",
            "103",
            "104",
            "20,000.00",
            "5,000.00",
            "25,000.00",
            "Twenty Five Thousand Only",
        ):
            self.assertIn(expected, html_out)
        self.assertNotIn("Item 5", html_out)
        self.assertNotIn("05/11/2026", html_out)

    def test_lr_transport_note_ledger_item_amounts_and_zip_download(self):
        app = create_app(self.db)
        app.config["TESTING"] = True
        client = app.test_client()
        client.post("/login", data={"username": "admin", "password": "1234"})

        gen_html = client.get("/generate").get_data(as_text=True)
        self.assertIn('name="lr_no"', gen_html)
        self.assertIn('name="transport_name"', gen_html)
        self.assertIn('name="note"', gen_html)

        resp1 = client.post(
            "/invoices/create",
            data={
                "invoice_no": "201",
                "date": "2026-10-05",
                "client_name": "Karan",
                "lr_no": "LR-8821",
                "transport_name": "Maharashtra Transport",
                "note": "Deliver before 5 PM",
                "product_name[]": ["Widget A", "Widget B"],
                "quantity[]": ["2", "3"],
                "unit[]": ["Box", "Pcs"],
                "rate[]": ["150", "200"],
                "action": "save",
            },
            follow_redirects=True,
        )
        self.assertEqual(resp1.status_code, 200)

        resp2 = client.post(
            "/invoices/create",
            data={
                "invoice_no": "202",
                "date": "2026-10-18",
                "client_name": "Karan",
                "product_name[]": ["Gadget C"],
                "quantity[]": ["5"],
                "unit[]": ["Kg"],
                "rate[]": ["100"],
                "action": "save",
            },
            follow_redirects=True,
        )
        self.assertEqual(resp2.status_code, 200)

        self.db.create_invoice(
            date_str="2026-11-02",
            client_name="Karan",
            items=[{"product_name": "Outside Item", "quantity": 1, "unit": "Pcs", "rate": 999.0}],
            invoice_no="203",
        )

        karan = next(c for c in self.db.list_clients() if c["name"] == "Karan")
        invs = {inv["invoice_no"]: inv for inv in self.db.list_invoices()}

        view_html = client.get(f"/invoices/{invs['201']['id']}/view").get_data(as_text=True)
        for token in ("LR-8821", "Maharashtra Transport", "Deliver before 5 PM"):
            self.assertIn(token, view_html)

        print_html = client.get(f"/invoices/{invs['201']['id']}/print").get_data(as_text=True)
        for token in ("LR-8821", "Maharashtra Transport", "Deliver before 5 PM"):
            self.assertIn(token, print_html)

        upd = client.post(
            f"/invoices/{invs['201']['id']}/update",
            data={
                "invoice_no": "201",
                "date": "2026-10-05",
                "client_name": "Karan",
                "lr_no": "LR-9999",
                "transport_name": "Fast Cargo",
                "note": "Fragile goods",
                "product_name[]": ["Widget A", "Widget B"],
                "quantity[]": ["2", "3"],
                "unit[]": ["Box", "Pcs"],
                "rate[]": ["150", "200"],
                "action": "save",
            },
            follow_redirects=True,
        )
        self.assertEqual(upd.status_code, 200)

        ledger_page = client.get(f"/clients/{karan['id']}/ledger").get_data(as_text=True)
        for token in (
            "Widget A",
            "300.00",
            "Widget B",
            "600.00",
            "LR-9999",
            "Fast Cargo",
            "Fragile goods",
            "Download All Invoices (.zip)",
        ):
            self.assertIn(token, ledger_page)

        stmt_html = client.get(
            f"/clients/{karan['id']}/ledger/print?start_date=2026-10-01&end_date=2026-10-31"
        ).get_data(as_text=True)
        for token in (
            "Widget A",
            "300.00",
            "Widget B",
            "600.00",
            "Gadget C",
            "500.00",
            "LR-9999",
            "Fast Cargo",
            "Fragile goods",
        ):
            self.assertIn(token, stmt_html)
        self.assertNotIn("Outside Item", stmt_html)

        zip_resp = client.get(
            f"/clients/{karan['id']}/invoices/download-zip?start_date=2026-10-01&end_date=2026-10-31&format=html"
        )
        self.assertEqual(zip_resp.status_code, 200)
        self.assertIn("application/zip", zip_resp.content_type)
        with zipfile.ZipFile(io.BytesIO(zip_resp.data), "r") as zf:
            names = sorted(zf.namelist())
            self.assertEqual(len(names), 2)
            self.assertIn("Invoice_201_2026-10-05.html", names)
            self.assertIn("Invoice_202_2026-10-18.html", names)
            bill_201 = zf.read("Invoice_201_2026-10-05.html").decode("utf-8")
            self.assertIn("LR-9999", bill_201)
            self.assertIn("Fast Cargo", bill_201)
            self.assertIn("Fragile goods", bill_201)
        zip_resp.close()

        zip_pdf_resp = client.get(
            f"/clients/{karan['id']}/invoices/download-zip?start_date=2026-10-01&end_date=2026-10-31&format=pdf"
        )
        self.assertEqual(zip_pdf_resp.status_code, 200)
        with zipfile.ZipFile(io.BytesIO(zip_pdf_resp.data), "r") as zf:
            self.assertEqual(len(zf.namelist()), 2)
        zip_pdf_resp.close()

    def test_payment_transaction_id_edit_delete_and_ledger_print(self):
        app = create_app(self.db)
        app.config["TESTING"] = True
        client = app.test_client()
        client.post("/login", data={"username": "admin", "password": "1234"})

        id1 = self.db.create_invoice(
            date_str="2026-10-01",
            client_name="Suresh",
            items=[{"product_name": "Item A", "quantity": 10, "unit": "Pcs", "rate": 100.0}],
            invoice_no="501",
        )
        id2 = self.db.create_invoice(
            date_str="2026-10-05",
            client_name="Suresh",
            items=[{"product_name": "Item B", "quantity": 10, "unit": "Pcs", "rate": 100.0}],
            invoice_no="502",
        )
        suresh = next(c for c in self.db.list_clients() if c["name"] == "Suresh")

        r_pay1 = client.post(
            f"/clients/{suresh['id']}/payment",
            data={
                "amount": "1500",
                "date": "2026-10-06",
                "transaction_id": "UTR-987654321",
                "note": "NEFT Transfer",
                "invoice_id": "",
            },
            follow_redirects=True,
        )
        self.assertEqual(r_pay1.status_code, 200)
        html_pay1 = r_pay1.get_data(as_text=True)
        self.assertIn("UTR-987654321", html_pay1)
        self.assertIn("NEFT Transfer", html_pay1)

        r_pay2 = client.post(
            f"/clients/{suresh['id']}/payment",
            data={
                "amount": "500",
                "date": "2026-10-10",
                "note": "Cash",
                "invoice_id": "",
            },
            follow_redirects=True,
        )
        self.assertEqual(r_pay2.status_code, 200)
        self.assertEqual(self.db.get_invoice(id1)["status"], "Paid")
        self.assertEqual(self.db.get_invoice(id2)["status"], "Paid")

        stmt_html = client.get(
            f"/clients/{suresh['id']}/ledger/print?start_date=2026-10-01&end_date=2026-10-31"
        ).get_data(as_text=True)
        self.assertIn("Transaction ID:", stmt_html)
        self.assertIn("UTR-987654321", stmt_html)

        ledger = self.db.get_client_ledger(suresh["id"])
        pay1 = next(p for p in ledger["payments"] if abs(p["amount"] - 1500.0) < 0.01)
        pay2 = next(p for p in ledger["payments"] if abs(p["amount"] - 500.0) < 0.01)

        r_upd = client.post(
            f"/clients/{suresh['id']}/payment/{pay1['id']}/update",
            data={
                "amount": "800",
                "date": "2026-10-06",
                "transaction_id": "UTR-UPDATED-111",
                "note": "Revised NEFT",
                "invoice_id": "",
            },
            follow_redirects=True,
        )
        self.assertEqual(r_upd.status_code, 200)
        self.assertIn("UTR-UPDATED-111", r_upd.get_data(as_text=True))

        inv1_after_upd = self.db.get_invoice(id1)
        inv2_after_upd = self.db.get_invoice(id2)
        self.assertEqual(inv1_after_upd["paid_amount"], 1000.0)
        self.assertEqual(inv1_after_upd["status"], "Paid")
        self.assertEqual(inv2_after_upd["paid_amount"], 300.0)
        self.assertEqual(inv2_after_upd["status"], "Partial")

        r_del = client.post(
            f"/clients/{suresh['id']}/payment/{pay1['id']}/delete",
            follow_redirects=True,
        )
        self.assertEqual(r_del.status_code, 200)
        inv1_after_del = self.db.get_invoice(id1)
        inv2_after_del = self.db.get_invoice(id2)
        self.assertEqual(inv1_after_del["paid_amount"], 500.0)
        self.assertEqual(inv1_after_del["status"], "Partial")
        self.assertEqual(inv2_after_del["paid_amount"], 0.0)
        self.assertEqual(inv2_after_del["status"], "Unpaid")

        client.post(f"/clients/{suresh['id']}/payment/{pay2['id']}/delete", follow_redirects=True)
        self.assertEqual(self.db.get_invoice(id1)["status"], "Unpaid")
        self.assertEqual(self.db.get_invoice(id1)["paid_amount"], 0.0)
        self.assertEqual(self.db.get_invoice(id2)["status"], "Unpaid")

    def test_payments_page_global_receive_and_date_ordering(self):
        app = create_app(self.db)
        app.config["TESTING"] = True
        client = app.test_client()
        client.post("/login", data={"username": "admin", "password": "1234"})

        inv_a = self.db.create_invoice(
            date_str="2026-10-01",
            client_name="Amit",
            items=[{"product_name": "Part X", "quantity": 5, "unit": "Pcs", "rate": 200.0}],
            invoice_no="701",
        )
        inv_b = self.db.create_invoice(
            date_str="2026-10-03",
            client_name="Priya",
            items=[{"product_name": "Part Y", "quantity": 4, "unit": "Box", "rate": 500.0}],
            invoice_no="702",
        )
        amit = next(c for c in self.db.list_clients() if c["name"] == "Amit")
        priya = next(c for c in self.db.list_clients() if c["name"] == "Priya")

        page = client.get("/payments")
        self.assertEqual(page.status_code, 200)
        page_html = page.get_data(as_text=True)
        self.assertIn("+ Receive Payment", page_html)
        self.assertIn("Order: Latest Date First", page_html)

        bad_resp = client.post(
            "/payments/receive",
            data={
                "client_id": "",
                "client_name": "Ghost Customer",
                "amount": "100",
                "date": "2026-10-10",
            },
            follow_redirects=True,
        )
        self.assertIn("Please select an existing customer", bad_resp.get_data(as_text=True))
        self.assertEqual(len(self.db.list_clients()), 2)

        r1 = client.post(
            "/payments/receive",
            data={
                "client_id": str(amit["id"]),
                "client_name": "Amit",
                "amount": "600",
                "date": "2026-10-04",
                "transaction_id": "TXN-OLD",
                "note": "First UPI",
                "invoice_id": "",
            },
            follow_redirects=True,
        )
        self.assertEqual(r1.status_code, 200)

        r2 = client.post(
            "/payments/receive",
            data={
                "client_id": "",
                "client_name": "Priya",
                "amount": "1500",
                "date": "2026-10-12",
                "transaction_id": "TXN-NEW",
                "note": "Bank NEFT",
                "invoice_id": str(inv_b),
            },
            follow_redirects=True,
        )
        self.assertEqual(r2.status_code, 200)
        self.assertEqual(self.db.get_invoice(inv_a)["paid_amount"], 600.0)
        self.assertEqual(self.db.get_invoice(inv_b)["paid_amount"], 1500.0)

        desc_html = client.get("/payments").get_data(as_text=True)
        self.assertLess(desc_html.index("TXN-NEW"), desc_html.index("TXN-OLD"))

        asc_html = client.get("/payments?order=asc").get_data(as_text=True)
        self.assertIn("Order: Oldest Date First", asc_html)
        self.assertLess(asc_html.index("TXN-OLD"), asc_html.index("TXN-NEW"))

        all_pays = self.db.list_all_payments(descending=True)
        priya_pay = next(p for p in all_pays if p["client_id"] == priya["id"])

        edit_resp = client.post(
            f"/clients/{priya['id']}/payment/{priya_pay['id']}/update",
            data={
                "amount": "2000",
                "date": "2026-10-12",
                "transaction_id": "TXN-FULL",
                "note": "Full Paid",
                "invoice_id": str(inv_b),
                "next": "/payments",
            },
            follow_redirects=False,
        )
        self.assertEqual(edit_resp.status_code, 302)
        self.assertTrue(edit_resp.headers["Location"].endswith("/payments"))
        self.assertEqual(self.db.get_invoice(inv_b)["status"], "Paid")

        del_resp = client.post(
            f"/clients/{priya['id']}/payment/{priya_pay['id']}/delete",
            data={"next": "/payments"},
            follow_redirects=False,
        )
        self.assertEqual(del_resp.status_code, 302)
        self.assertTrue(del_resp.headers["Location"].endswith("/payments"))
        self.assertEqual(self.db.get_invoice(inv_b)["status"], "Unpaid")
        self.assertEqual(self.db.get_invoice(inv_b)["paid_amount"], 0.0)


if __name__ == "__main__":
    unittest.main()
