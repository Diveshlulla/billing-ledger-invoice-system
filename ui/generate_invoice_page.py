import tkinter as tk
from datetime import date, datetime
from tkinter import messagebox
import ttkbootstrap as tb
from ttkbootstrap.constants import *
from ttkbootstrap.scrolled import ScrolledFrame
from ttkbootstrap.widgets import DateEntry

from printing import format_qty, print_invoice_in_browser
from ui.theme import (
    BG_CARD,
    BG_PAGE,
    BG_TABLE_HDR,
    BORDER,
    PRIMARY,
    TEXT_DARK,
    TEXT_MUTED,
    BigDropdown,
    make_button,
    make_card,
)


class InvoiceItemRow:
    def __init__(self, parent, product_names, product_units, on_change, on_remove):
        self.parent = parent
        self.product_units = product_units
        self.on_change = on_change
        self.on_remove = on_remove

        self.frame = tk.Frame(parent, bg=BG_CARD, padx=14, pady=8)
        self.frame.pack(fill=X)

        self.product_var = tk.StringVar()
        self.qty_var = tk.StringVar(value="1")
        self.unit_var = tk.StringVar()
        self.rate_var = tk.StringVar(value="0")
        self.total_var = tk.StringVar(value="0.00")

        self.frame.columnconfigure(0, weight=4)
        self.frame.columnconfigure(1, weight=1)
        self.frame.columnconfigure(2, weight=1)
        self.frame.columnconfigure(3, weight=2)
        self.frame.columnconfigure(4, weight=2)
        self.frame.columnconfigure(5, weight=0)

        self.product_combo = BigDropdown(
            self.frame,
            textvariable=self.product_var,
            values=product_names,
            on_select=self._on_product_picked,
            width=24,
            font_size=10,
        )
        self.product_combo.grid(row=0, column=0, sticky="ew", padx=(0, 8))

        self.qty_entry = tb.Entry(
            self.frame, textvariable=self.qty_var, width=10, justify=RIGHT, font=("Segoe UI", 10)
        )
        self.qty_entry.grid(row=0, column=1, sticky="ew", padx=(0, 8), ipady=3)

        self.unit_entry = tb.Entry(
            self.frame, textvariable=self.unit_var, width=10, font=("Segoe UI", 10)
        )
        self.unit_entry.grid(row=0, column=2, sticky="ew", padx=(0, 8), ipady=3)

        self.rate_entry = tb.Entry(
            self.frame, textvariable=self.rate_var, width=12, justify=RIGHT, font=("Segoe UI", 10)
        )
        self.rate_entry.grid(row=0, column=3, sticky="ew", padx=(0, 8), ipady=3)

        self.total_label = tb.Entry(
            self.frame,
            textvariable=self.total_var,
            width=14,
            justify=RIGHT,
            state="readonly",
            font=("Segoe UI", 10, "bold"),
        )
        self.total_label.grid(row=0, column=4, sticky="ew", padx=(0, 8), ipady=3)

        self.remove_btn = make_button(
            self.frame,
            "✕",
            lambda: self.on_remove(self),
            variant="danger_outline",
            padx=9,
            pady=4,
            font_size=9,
        )
        self.remove_btn.grid(row=0, column=5)

        self.qty_var.trace_add("write", lambda *_: self._recalc())
        self.rate_var.trace_add("write", lambda *_: self._recalc())
        self._recalc()

    def _on_product_picked(self, _event=None):
        name = self.product_var.get().strip()
        if name in self.product_units:
            self.unit_var.set(self.product_units[name])

    def update_product_catalog(self, product_names, product_units):
        self.product_units = product_units
        self.product_combo.configure(values=product_names)

    def _to_float(self, val):
        try:
            return float(val.strip()) if val.strip() else 0.0
        except ValueError:
            return 0.0

    def _recalc(self):
        qty = self._to_float(self.qty_var.get())
        rate = self._to_float(self.rate_var.get())
        total = max(0.0, qty * rate)
        self.total_var.set(f"{total:,.2f}")
        self.on_change()

    def get_line_total(self):
        qty = self._to_float(self.qty_var.get())
        rate = self._to_float(self.rate_var.get())
        return max(0.0, qty * rate)

    def get_data(self):
        return {
            "product_name": self.product_var.get().strip(),
            "quantity": self.qty_var.get().strip(),
            "unit": self.unit_var.get().strip(),
            "rate": self.rate_var.get().strip(),
        }

    def set_data(self, product_name, quantity, unit, rate):
        self.product_var.set(product_name)
        self.qty_var.set(format_qty(quantity))
        self.unit_var.set(unit)
        self.rate_var.set(f"{rate:g}")
        self._recalc()

    def destroy(self):
        self.frame.destroy()


class GenerateInvoicePage(tb.Frame):
    def __init__(self, parent, app):
        super().__init__(parent)
        self.app = app
        self.editing_invoice_id = None

        self.invoice_no_var = tk.StringVar()
        self.customer_var = tk.StringVar()
        self.grand_total_var = tk.StringVar(value="0.00")

        self.title_label = None
        self.save_btn = None
        self.date_entry = None
        self.customer_combo = None
        self.rows_container = None
        self.rows = []

        self.all_client_names = []
        self.product_names = []
        self.product_units = {}

        self._setup_ui()

    def _setup_ui(self):
        outer = tk.Frame(self, bg=BG_PAGE, padx=28, pady=22)
        outer.pack(fill=BOTH, expand=YES)

        top = tk.Frame(outer, bg=BG_PAGE)
        top.pack(fill=X, pady=(0, 14))

        left = tk.Frame(top, bg=BG_PAGE)
        left.pack(side=LEFT)
        self.title_label = tk.Label(
            left, text="Generate Invoice", font=("Segoe UI", 18, "bold"), bg=BG_PAGE, fg=TEXT_DARK
        )
        self.title_label.pack(anchor=W)
        tk.Label(
            left,
            text="Create a new invoice with auto-numbering and live totals",
            font=("Segoe UI", 10),
            bg=BG_PAGE,
            fg=TEXT_MUTED,
        ).pack(anchor=W, pady=(2, 0))

        make_button(
            top,
            "New / Reset",
            self.reset_for_new,
            variant="secondary",
            padx=14,
            pady=8,
        ).pack(side=RIGHT, anchor=CENTER)

        meta = make_card(outer, padx=20, pady=16)
        meta.pack(fill=X, pady=(0, 14))
        meta.columnconfigure(0, weight=1)
        meta.columnconfigure(1, weight=1)
        meta.columnconfigure(2, weight=2)

        tk.Label(meta, text="Invoice No.", font=("Segoe UI", 9, "bold"), bg=BG_CARD, fg=TEXT_DARK).grid(
            row=0, column=0, sticky="w", padx=(0, 14), pady=(0, 4)
        )
        tk.Label(meta, text="Date (Calendar)", font=("Segoe UI", 9, "bold"), bg=BG_CARD, fg=TEXT_DARK).grid(
            row=0, column=1, sticky="w", padx=(0, 14), pady=(0, 4)
        )
        tk.Label(meta, text="Customer Name *", font=("Segoe UI", 9, "bold"), bg=BG_CARD, fg=TEXT_DARK).grid(
            row=0, column=2, sticky="w", pady=(0, 4)
        )

        tb.Entry(
            meta,
            textvariable=self.invoice_no_var,
            state="readonly",
            font=("Segoe UI", 10, "bold"),
        ).grid(row=1, column=0, sticky="ew", padx=(0, 14), ipady=4)

        self.date_entry = DateEntry(
            meta, dateformat="%Y-%m-%d", startdate=date.today(), bootstyle="success"
        )
        self.date_entry.grid(row=1, column=1, sticky="ew", padx=(0, 14))

        self.customer_combo = BigDropdown(
            meta,
            textvariable=self.customer_var,
            values=self.all_client_names,
            width=26,
            font_size=10,
        )
        self.customer_combo.grid(row=1, column=2, sticky="ew")

        items_card = make_card(outer, padx=0, pady=0)
        items_card.pack(fill=BOTH, expand=YES, pady=(0, 14))

        hdr = tk.Frame(items_card, bg=BG_TABLE_HDR, padx=14, pady=10)
        hdr.pack(fill=X)
        hdr.columnconfigure(0, weight=4)
        hdr.columnconfigure(1, weight=1)
        hdr.columnconfigure(2, weight=1)
        hdr.columnconfigure(3, weight=2)
        hdr.columnconfigure(4, weight=2)
        hdr.columnconfigure(5, weight=0)

        headers = [
            ("Product / Particulars", W),
            ("Qty.", E),
            ("Unit", W),
            ("Rate", E),
            ("Amount", E),
            ("", ""),
        ]
        for col, (text, anchor) in enumerate(headers):
            tk.Label(
                hdr, text=text, font=("Segoe UI", 9, "bold"), bg=BG_TABLE_HDR, fg=PRIMARY
            ).grid(row=0, column=col, sticky=anchor, padx=(0, 8 if col < 5 else 0))
        hdr.grid_columnconfigure(5, minsize=40)

        tk.Frame(items_card, bg=BORDER, height=1).pack(fill=X)

        self.rows_container = ScrolledFrame(items_card, autohide=True, height=220)
        self.rows_container.pack(fill=BOTH, expand=YES)

        row_actions = tk.Frame(items_card, bg=BG_CARD, padx=14, pady=12)
        row_actions.pack(fill=X)
        make_button(
            row_actions,
            "+ Add Row",
            self.add_row,
            variant="secondary",
            padx=14,
            pady=6,
            font_size=9,
        ).pack(side=LEFT)

        footer = make_card(outer, padx=20, pady=14)
        footer.pack(fill=X)

        total_frame = tk.Frame(footer, bg=BG_CARD)
        total_frame.pack(side=RIGHT)
        tk.Label(
            total_frame,
            text="Total Amount:",
            font=("Segoe UI", 12, "bold"),
            bg=BG_CARD,
            fg=TEXT_DARK,
        ).pack(side=LEFT, padx=(0, 10))
        tk.Label(
            total_frame,
            textvariable=self.grand_total_var,
            font=("Segoe UI", 16, "bold"),
            bg=BG_CARD,
            fg=PRIMARY,
        ).pack(side=LEFT)

        btn_frame = tk.Frame(footer, bg=BG_CARD)
        btn_frame.pack(side=LEFT)
        self.save_btn = make_button(
            btn_frame,
            "Save Invoice",
            lambda: self._save_invoice(print_after=False),
            variant="primary",
            padx=20,
            pady=9,
        )
        self.save_btn.pack(side=LEFT, padx=(0, 10))

        make_button(
            btn_frame,
            "Save & Print",
            lambda: self._save_invoice(print_after=True),
            variant="secondary",
            padx=18,
            pady=9,
        ).pack(side=LEFT)

    def _reload_dropdowns(self):
        clients = self.app.db.list_clients()
        self.all_client_names = [c["name"] for c in clients]
        if self.customer_combo:
            self.customer_combo.configure(values=self.all_client_names)

        products = self.app.db.list_products()
        self.product_names = [p["name"] for p in products]
        self.product_units = {p["name"]: p["unit"] for p in products}
        for row in self.rows:
            row.update_product_catalog(self.product_names, self.product_units)

    def _clear_rows(self):
        for row in self.rows:
            row.destroy()
        self.rows.clear()

    def add_row(self):
        row = InvoiceItemRow(
            self.rows_container,
            self.product_names,
            self.product_units,
            on_change=self._update_grand_total,
            on_remove=self._remove_row,
        )
        self.rows.append(row)
        self._update_grand_total()
        return row

    def _remove_row(self, row):
        if len(self.rows) <= 1:
            messagebox.showinfo(
                "Minimum One Row",
                "An invoice must have at least one item row.",
                parent=self,
            )
            return
        self.rows.remove(row)
        row.destroy()
        self._update_grand_total()

    def _update_grand_total(self):
        currency = self.app.db.get_setting("currency", "₹") or "₹"
        total = sum(row.get_line_total() for row in self.rows)
        self.grand_total_var.set(f"{currency}{total:,.2f}")

    def _set_date_str(self, date_str):
        if not self.date_entry:
            return
        self.date_entry.entry.delete(0, END)
        self.date_entry.entry.insert(0, date_str)

    def reset_for_new(self, prefill_client_name=None):
        self.editing_invoice_id = None
        if self.title_label:
            self.title_label.configure(text="Generate Invoice")
        if self.save_btn:
            self.save_btn.configure(text="Save Invoice")

        self._reload_dropdowns()
        _, next_no = self.app.db.get_next_invoice_number()
        self.invoice_no_var.set(next_no)
        self._set_date_str(date.today().strftime("%Y-%m-%d"))
        self.customer_var.set(prefill_client_name or "")

        self._clear_rows()
        self.add_row()

    def load_invoice_for_edit(self, invoice_id):
        invoice = self.app.db.get_invoice(invoice_id)
        if not invoice:
            messagebox.showerror("Not Found", "Invoice could not be loaded.", parent=self)
            self.reset_for_new()
            return

        self.editing_invoice_id = invoice_id
        if self.title_label:
            self.title_label.configure(text=f"Edit Invoice: {invoice['invoice_no']}")
        if self.save_btn:
            self.save_btn.configure(text="Update Invoice")

        self._reload_dropdowns()
        self.invoice_no_var.set(invoice["invoice_no"])
        self._set_date_str(invoice["date"])
        self.customer_var.set(invoice["client_name"])

        self._clear_rows()
        items = invoice.get("items", [])
        if not items:
            self.add_row()
        else:
            for item in items:
                row = self.add_row()
                row.set_data(
                    item["product_name"],
                    float(item["quantity"]),
                    item.get("unit", ""),
                    float(item["rate"]),
                )
        self._update_grand_total()

    def refresh(self):
        if self.editing_invoice_id is None:
            self._reload_dropdowns()
            _, next_no = self.app.db.get_next_invoice_number()
            self.invoice_no_var.set(next_no)
            self._update_grand_total()
            if not self.rows:
                self.add_row()

    def _validate_and_collect(self):
        date_str = self.date_entry.entry.get().strip() if self.date_entry else ""
        if not date_str:
            raise ValueError("Invoice date is required.")
        try:
            datetime.strptime(date_str, "%Y-%m-%d")
        except ValueError as err:
            raise ValueError("Invoice date must be in YYYY-MM-DD format.") from err

        customer_name = self.customer_var.get().strip()
        if not customer_name:
            raise ValueError("Customer name is required.")

        items = []
        for idx, row in enumerate(self.rows, start=1):
            raw = row.get_data()
            if not raw["product_name"]:
                raise ValueError(f"Row {idx}: Please enter or select a product name.")
            try:
                qty = float(raw["quantity"])
            except ValueError as err:
                raise ValueError(f"Row {idx}: Quantity must be a valid number.") from err
            try:
                rate = float(raw["rate"])
            except ValueError as err:
                raise ValueError(f"Row {idx}: Rate must be a valid number.") from err
            if qty <= 0:
                raise ValueError(f"Row {idx}: Quantity must be greater than 0.")
            if rate < 0:
                raise ValueError(f"Row {idx}: Rate cannot be negative.")
            items.append(
                {
                    "product_name": raw["product_name"],
                    "quantity": qty,
                    "unit": raw["unit"],
                    "rate": rate,
                }
            )
        return date_str, customer_name, items

    def _save_invoice(self, print_after=False):
        try:
            date_str, customer_name, items = self._validate_and_collect()
        except ValueError as err:
            messagebox.showwarning("Validation Error", str(err), parent=self)
            return

        try:
            if self.editing_invoice_id is not None:
                self.app.db.update_invoice(
                    self.editing_invoice_id,
                    date_str=date_str,
                    client_name=customer_name,
                    items=items,
                )
                saved_id = self.editing_invoice_id
                msg = f"Invoice {self.invoice_no_var.get()} updated successfully."
            else:
                saved_id = self.app.db.create_invoice(
                    date_str=date_str,
                    client_name=customer_name,
                    items=items,
                    invoice_no=self.invoice_no_var.get(),
                )
                msg = f"Invoice {self.invoice_no_var.get()} saved successfully."
        except Exception as err:
            messagebox.showerror("Save Error", f"Could not save invoice:\n{err}", parent=self)
            return

        if print_after:
            invoice = self.app.db.get_invoice(saved_id)
            settings = self.app.db.get_all_settings()
            if invoice:
                try:
                    print_invoice_in_browser(invoice, settings)
                except Exception as err:
                    messagebox.showwarning(
                        "Saved, Print Warning",
                        f"{msg}\nHowever printing failed: {err}",
                        parent=self,
                    )

        self.app.refresh_nav_counts()
        messagebox.showinfo("Success", msg, parent=self)
        self.reset_for_new()
        self.app.show_page("invoices")
