import tkinter as tk
from datetime import date, datetime
from tkinter import messagebox
import ttkbootstrap as tb
from ttkbootstrap.constants import *
from ttkbootstrap.scrolled import ScrolledFrame
from ttkbootstrap.widgets import DateEntry

from printing import print_invoice_in_browser
from ui.invoice_card import InvoiceRow
from ui.invoice_preview import InvoicePreviewDialog
from ui.theme import (
    BG_CARD,
    BG_PAGE,
    BG_TABLE_HDR,
    BORDER,
    DANGER_TEXT,
    PRIMARY,
    SUCCESS_TEXT,
    TEXT_DARK,
    TEXT_MUTED,
    BigDropdown,
    make_button,
    make_card,
    prompt_save_invoice_to_device,
)


class ClientLedgerPage(tb.Frame):
    def __init__(self, parent, app):
        super().__init__(parent)
        self.app = app
        self.client_id = None
        self.payment_form_visible = False

        self.unpaid_map = {}
        self.amount_var = tk.StringVar()
        self.apply_var = tk.StringVar()
        self.note_var = tk.StringVar()

        self.inner = None
        self.client_title_lbl = None
        self.client_meta_lbl = None
        self.billed_lbl = None
        self.paid_lbl = None
        self.outstanding_lbl = None
        self.stats_row = None
        self.payment_card = None
        self.pay_date_entry = None
        self.apply_combo = None
        self.amt_entry = None
        self.rows_holder = None
        self.payments_card = None
        self.payments_holder = None

        self._setup_ui()

    def _setup_ui(self):
        outer = tk.Frame(self, bg=BG_PAGE)
        outer.pack(fill=BOTH, expand=YES)

        scroll = ScrolledFrame(outer, autohide=True)
        scroll.pack(fill=BOTH, expand=YES)

        self.inner = tk.Frame(scroll, bg=BG_PAGE, padx=28, pady=22)
        self.inner.pack(fill=BOTH, expand=YES)

        header = tk.Frame(self.inner, bg=BG_PAGE)
        header.pack(fill=X, pady=(0, 16))

        left = tk.Frame(header, bg=BG_PAGE)
        left.pack(side=LEFT, fill=X, expand=YES)
        self.client_title_lbl = tk.Label(
            left, text="Client Ledger", font=("Segoe UI", 18, "bold"), bg=BG_PAGE, fg=TEXT_DARK
        )
        self.client_title_lbl.pack(anchor=W)
        self.client_meta_lbl = tk.Label(
            left, text="", font=("Segoe UI", 10), bg=BG_PAGE, fg=TEXT_MUTED
        )
        self.client_meta_lbl.pack(anchor=W, pady=(2, 0))

        right = tk.Frame(header, bg=BG_PAGE)
        right.pack(side=RIGHT, anchor=CENTER)
        make_button(
            right, "Receive Payment", self._open_payment_form, variant="primary", padx=16, pady=9
        ).pack(side=LEFT, padx=(0, 8))
        make_button(
            right,
            "+ Generate Invoice",
            self._new_invoice_for_client,
            variant="secondary",
            padx=14,
            pady=9,
        ).pack(side=LEFT)

        self.stats_row = tk.Frame(self.inner, bg=BG_PAGE)
        self.stats_row.pack(fill=X, pady=(0, 16))
        for col in range(3):
            self.stats_row.columnconfigure(col, weight=1, uniform="stat")

        c1 = make_card(self.stats_row, padx=18, pady=14)
        c1.grid(row=0, column=0, sticky="nsew", padx=(0, 12))
        tk.Label(c1, text="Total Billed", font=("Segoe UI", 9, "bold"), bg=BG_CARD, fg=TEXT_MUTED).pack(anchor=W)
        self.billed_lbl = tk.Label(c1, text="₹0.00", font=("Segoe UI", 18, "bold"), bg=BG_CARD, fg=TEXT_DARK)
        self.billed_lbl.pack(anchor=W, pady=(4, 0))

        c2 = make_card(self.stats_row, padx=18, pady=14)
        c2.grid(row=0, column=1, sticky="nsew", padx=(0, 12))
        tk.Label(c2, text="Total Paid", font=("Segoe UI", 9, "bold"), bg=BG_CARD, fg=TEXT_MUTED).pack(anchor=W)
        self.paid_lbl = tk.Label(c2, text="₹0.00", font=("Segoe UI", 18, "bold"), bg=BG_CARD, fg=SUCCESS_TEXT)
        self.paid_lbl.pack(anchor=W, pady=(4, 0))

        c3 = make_card(self.stats_row, padx=18, pady=14)
        c3.grid(row=0, column=2, sticky="nsew")
        tk.Label(c3, text="Total Outstanding", font=("Segoe UI", 9, "bold"), bg=BG_CARD, fg=TEXT_MUTED).pack(anchor=W)
        self.outstanding_lbl = tk.Label(c3, text="₹0.00", font=("Segoe UI", 18, "bold"), bg=BG_CARD, fg=DANGER_TEXT)
        self.outstanding_lbl.pack(anchor=W, pady=(4, 0))

        # Receive Payment card
        self.payment_card = make_card(self.inner, padx=24, pady=20)
        tk.Label(
            self.payment_card,
            text="Receive Payment",
            font=("Segoe UI", 13, "bold"),
            bg=BG_CARD,
            fg=TEXT_DARK,
        ).pack(anchor=CENTER, pady=(0, 14))

        pgrid = tk.Frame(self.payment_card, bg=BG_CARD)
        pgrid.pack(fill=X, pady=(0, 16))
        pgrid.columnconfigure(0, weight=1, uniform="pcol")
        pgrid.columnconfigure(1, weight=1, uniform="pcol")

        tk.Label(pgrid, text="Amount *", font=("Segoe UI", 10, "bold"), bg=BG_CARD, fg=TEXT_DARK).grid(
            row=0, column=0, sticky="w", padx=(0, 14), pady=(0, 4)
        )
        tk.Label(pgrid, text="Payment Date *", font=("Segoe UI", 10, "bold"), bg=BG_CARD, fg=TEXT_DARK).grid(
            row=0, column=1, sticky="w", pady=(0, 4)
        )

        self.amt_entry = tb.Entry(pgrid, textvariable=self.amount_var, font=("Segoe UI", 10))
        self.amt_entry.grid(row=1, column=0, sticky="ew", padx=(0, 14), pady=(0, 12), ipady=4)

        self.pay_date_entry = DateEntry(
            pgrid, dateformat="%Y-%m-%d", startdate=date.today(), bootstyle="success"
        )
        self.pay_date_entry.grid(row=1, column=1, sticky="ew", pady=(0, 12))

        tk.Label(pgrid, text="Apply To Invoice", font=("Segoe UI", 10, "bold"), bg=BG_CARD, fg=TEXT_DARK).grid(
            row=2, column=0, sticky="w", padx=(0, 14), pady=(0, 4)
        )
        tk.Label(pgrid, text="Note (Optional)", font=("Segoe UI", 10, "bold"), bg=BG_CARD, fg=TEXT_DARK).grid(
            row=2, column=1, sticky="w", pady=(0, 4)
        )

        self.apply_combo = BigDropdown(
            pgrid, textvariable=self.apply_var, readonly=True, font_size=10
        )
        self.apply_combo.grid(row=3, column=0, sticky="ew", padx=(0, 14))

        tb.Entry(pgrid, textvariable=self.note_var, font=("Segoe UI", 10)).grid(
            row=3, column=1, sticky="ew", ipady=4
        )

        pbtns = tk.Frame(self.payment_card, bg=BG_CARD)
        pbtns.pack(fill=X)
        make_button(
            pbtns, "Record Payment", self._save_payment, variant="primary", padx=18, pady=8
        ).pack(side=LEFT, padx=(0, 10))
        make_button(
            pbtns, "Cancel", self._hide_payment_form, variant="secondary", padx=16, pady=8
        ).pack(side=LEFT)

        table_card = make_card(self.inner, padx=0, pady=0)
        table_card.pack(fill=X, pady=(0, 16))

        hdr = tk.Frame(table_card, bg=BG_TABLE_HDR, padx=16, pady=12)
        hdr.pack(fill=X)
        hdr.columnconfigure(0, weight=2, uniform="invcol")
        hdr.columnconfigure(1, weight=3, uniform="invcol")
        hdr.columnconfigure(2, weight=2, uniform="invcol")
        hdr.columnconfigure(3, weight=2, uniform="invcol")
        hdr.columnconfigure(4, weight=2, uniform="invcol")
        hdr.columnconfigure(5, weight=4)

        col_headers = [
            ("Invoice No.", "w"),
            ("Customer Name", "w"),
            ("Amount", "w"),
            ("Date", "w"),
            ("Generated", "w"),
            ("Action & Print", "e"),
        ]
        for col, (label, sticky_dir) in enumerate(col_headers):
            tk.Label(
                hdr, text=label, font=("Segoe UI", 10, "bold"), bg=BG_TABLE_HDR, fg=PRIMARY
            ).grid(row=0, column=col, sticky=sticky_dir, padx=(0, 8 if col < 5 else 0))

        tk.Frame(table_card, bg=BORDER, height=1).pack(fill=X)
        self.rows_holder = tk.Frame(table_card, bg=BG_CARD)
        self.rows_holder.pack(fill=BOTH, expand=YES)

        self.payments_card = make_card(self.inner, padx=18, pady=14)
        tk.Label(
            self.payments_card,
            text="Payment History",
            font=("Segoe UI", 11, "bold"),
            bg=BG_CARD,
            fg=TEXT_DARK,
        ).pack(anchor=W, pady=(0, 8))
        self.payments_holder = tk.Frame(self.payments_card, bg=BG_CARD)
        self.payments_holder.pack(fill=X)

    def set_client(self, client_id):
        self.client_id = client_id
        self._hide_payment_form()

    def _open_payment_form(self):
        if self.client_id is None:
            return
        ledger = self.app.db.get_client_ledger(self.client_id)
        if not ledger:
            return
        currency = self.app.db.get_setting("currency", "₹") or "₹"
        unpaid = [inv for inv in ledger["invoices"] if inv["status"] != "Paid"]
        self.unpaid_map = {"Auto-apply (Oldest Unpaid First)": None}
        for inv in unpaid:
            due = max(0.0, float(inv["total_amount"]) - float(inv.get("paid_amount", 0.0)))
            label = f"{inv['invoice_no']} ({inv['date']}) — Due {currency}{due:,.2f}"
            self.unpaid_map[label] = int(inv["id"])

        if self.apply_combo:
            self.apply_combo.configure(values=list(self.unpaid_map.keys()))
        self.apply_var.set("Auto-apply (Oldest Unpaid First)")
        outstanding = float(ledger["total_outstanding"])
        self.amount_var.set(f"{outstanding:.2f}" if outstanding > 0 else "")
        self.note_var.set("")
        if self.pay_date_entry:
            self.pay_date_entry.entry.delete(0, END)
            self.pay_date_entry.entry.insert(0, date.today().strftime("%Y-%m-%d"))

        if self.payment_card and not self.payment_form_visible:
            self.payment_card.pack(fill=X, pady=(0, 16), after=self.stats_row)
            self.payment_form_visible = True
        if self.amt_entry:
            self.amt_entry.focus_set()

    def _hide_payment_form(self):
        if self.payment_card and self.payment_form_visible:
            self.payment_card.pack_forget()
            self.payment_form_visible = False

    def _save_payment(self):
        if self.client_id is None:
            return
        try:
            amount = float(self.amount_var.get().strip())
        except ValueError:
            messagebox.showwarning("Invalid Amount", "Please enter a valid numeric amount.", parent=self)
            return
        if amount <= 0:
            messagebox.showwarning("Invalid Amount", "Amount must be greater than 0.", parent=self)
            return

        date_str = self.pay_date_entry.entry.get().strip() if self.pay_date_entry else ""
        try:
            datetime.strptime(date_str, "%Y-%m-%d")
        except ValueError:
            messagebox.showwarning("Invalid Date", "Payment date must be in YYYY-MM-DD format.", parent=self)
            return

        inv_id = self.unpaid_map.get(self.apply_var.get())
        self.app.db.receive_client_payment(
            self.client_id,
            amount=amount,
            date_str=date_str,
            note=self.note_var.get().strip(),
            invoice_id=inv_id,
        )
        self._hide_payment_form()
        self.app.refresh_nav_counts()
        self.refresh()

    def refresh(self):
        if self.client_id is None:
            return
        ledger = self.app.db.get_client_ledger(self.client_id)
        if not ledger:
            messagebox.showerror("Not Found", "Client no longer exists.", parent=self)
            self.app.show_page("clients")
            return

        currency = self.app.db.get_setting("currency", "₹") or "₹"
        client = ledger["client"]

        if self.client_title_lbl:
            self.client_title_lbl.configure(text=f"Client Ledger — {client['name']}")
        if self.client_meta_lbl:
            parts = []
            if client.get("business_name"):
                parts.append(f"Business: {client['business_name']}")
            if client.get("phone"):
                parts.append(f"Mobile: {client['phone']}")
            if client.get("address"):
                parts.append(f"Address: {client['address']}")
            self.client_meta_lbl.configure(text="   |   ".join(parts) if parts else "No extra contact details")

        if self.billed_lbl:
            self.billed_lbl.configure(text=f"{currency}{ledger['total_billed']:,.2f}")
        if self.paid_lbl:
            self.paid_lbl.configure(text=f"{currency}{ledger['total_paid']:,.2f}")
        if self.outstanding_lbl:
            self.outstanding_lbl.configure(text=f"{currency}{ledger['total_outstanding']:,.2f}")

        if self.rows_holder:
            for child in self.rows_holder.winfo_children():
                child.destroy()

            if not ledger["invoices"]:
                tk.Label(
                    self.rows_holder,
                    text="No invoices recorded for this client yet.",
                    font=("Segoe UI", 10),
                    bg=BG_CARD,
                    fg=TEXT_MUTED,
                    pady=24,
                ).pack(anchor=CENTER)
            else:
                for idx, inv in enumerate(ledger["invoices"]):
                    if idx > 0:
                        tk.Frame(self.rows_holder, bg=BORDER, height=1).pack(fill=X)
                    row = InvoiceRow(
                        self.rows_holder,
                        invoice=inv,
                        currency=currency,
                        on_view=self._view_invoice,
                        on_edit=self._edit_invoice,
                        on_toggle_paid=self._set_status,
                        on_print=self._print_invoice,
                        on_delete=self._delete_invoice,
                        on_save=self._save_invoice_local,
                    )
                    row.pack(fill=X)

        if self.payments_card and self.payments_holder:
            for child in self.payments_holder.winfo_children():
                child.destroy()
            if ledger["payments"]:
                self.payments_card.pack(fill=X)
                for pay in ledger["payments"]:
                    note_txt = f" — {pay['note']}" if pay.get("note") else ""
                    tk.Label(
                        self.payments_holder,
                        text=f"• {pay['date']}   |   Received {currency}{float(pay['amount']):,.2f}{note_txt}",
                        font=("Segoe UI", 9, "bold"),
                        bg=BG_CARD,
                        fg=TEXT_DARK,
                    ).pack(anchor=W, pady=2)
            else:
                self.payments_card.pack_forget()

    def _new_invoice_for_client(self):
        if self.client_id is None:
            return
        client = self.app.db.get_client(self.client_id)
        self.app.open_generate_invoice(prefill_client_name=client["name"] if client else None)

    def _view_invoice(self, inv_id):
        invoice = self.app.db.get_invoice(inv_id)
        if invoice:
            InvoicePreviewDialog(self, invoice, self.app.db.get_all_settings())

    def _edit_invoice(self, inv_id):
        self.app.open_generate_invoice(invoice_id=inv_id)

    def _set_status(self, inv_id, new_status):
        self.app.db.set_invoice_status(inv_id, new_status)
        self.app.refresh_nav_counts()
        self.refresh()

    def _print_invoice(self, inv_id):
        invoice = self.app.db.get_invoice(inv_id)
        if not invoice:
            return
        try:
            saved_path = print_invoice_in_browser(invoice, self.app.db.get_all_settings())
            messagebox.showinfo(
                "Print Invoice",
                f"Printable invoice {invoice['invoice_no']} opened in your browser.\nSaved at: {saved_path}",
                parent=self,
            )
        except Exception as err:
            messagebox.showerror("Print Error", f"Failed to print invoice:\n{err}", parent=self)

    def _save_invoice_local(self, inv_id):
        invoice = self.app.db.get_invoice(inv_id)
        if invoice:
            prompt_save_invoice_to_device(self, invoice, self.app.db.get_all_settings())

    def _delete_invoice(self, inv_id, invoice_no):
        ok = messagebox.askyesno(
            "Delete Invoice",
            f"Are you sure you want to delete invoice {invoice_no}?",
            parent=self,
        )
        if ok:
            self.app.db.delete_invoice(inv_id)
            self.app.refresh_nav_counts()
            self.refresh()
