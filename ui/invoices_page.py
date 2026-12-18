import tkinter as tk
from tkinter import messagebox
import ttkbootstrap as tb
from ttkbootstrap.constants import *
from ttkbootstrap.scrolled import ScrolledFrame

from printing import print_invoice_in_browser
from ui.invoice_card import InvoiceRow
from ui.invoice_preview import InvoicePreviewDialog
from ui.theme import (
    BG_CARD,
    BG_PAGE,
    BG_TABLE_HDR,
    BORDER,
    PRIMARY,
    PRIMARY_LIGHT,
    TEXT_DARK,
    TEXT_MUTED,
    make_button,
    make_card,
    prompt_save_invoice_to_device,
)


class InvoicesPage(tb.Frame):
    def __init__(self, parent, app, unpaid_only_mode=False):
        super().__init__(parent)
        self.app = app
        self.unpaid_only_mode = unpaid_only_mode
        self.search_var = tk.StringVar()
        self.client_filter_id = None
        self.client_filter_name = None
        self.descending = False

        self.inner = None
        self.filter_banner = None
        self.filter_label = None
        self.search_wrap = None
        self.order_btn = None
        self.count_label = None
        self.rows_holder = None

        self._setup_ui()

    def _setup_ui(self):
        outer = tk.Frame(self, bg=BG_PAGE)
        outer.pack(fill=BOTH, expand=YES)

        scroll = ScrolledFrame(outer, autohide=True)
        scroll.pack(fill=BOTH, expand=YES)

        self.inner = tk.Frame(scroll, bg=BG_PAGE, padx=28, pady=22)
        self.inner.pack(fill=BOTH, expand=YES)

        header = tk.Frame(self.inner, bg=BG_PAGE)
        header.pack(fill=X, pady=(0, 14))

        left = tk.Frame(header, bg=BG_PAGE)
        left.pack(side=LEFT)
        title_text = "Overdue Invoices (30+ Days)" if self.unpaid_only_mode else "All Invoices"
        sub_text = (
            "Unpaid invoices generated 30 or more days ago"
            if self.unpaid_only_mode
            else "All generated invoices"
        )
        tk.Label(
            left, text=title_text, font=("Segoe UI", 18, "bold"), bg=BG_PAGE, fg=TEXT_DARK
        ).pack(anchor=W)
        self.count_label = tk.Label(
            left, text=sub_text, font=("Segoe UI", 10), bg=BG_PAGE, fg=TEXT_MUTED
        )
        self.count_label.pack(anchor=W, pady=(2, 0))

        make_button(
            header,
            "+ Generate Invoice",
            lambda: self.app.open_generate_invoice(),
            variant="primary",
            padx=18,
            pady=9,
        ).pack(side=RIGHT, anchor=CENTER)

        self.filter_banner = tk.Frame(
            self.inner,
            bg=PRIMARY_LIGHT,
            highlightthickness=1,
            highlightbackground=PRIMARY,
            padx=14,
            pady=10,
        )
        self.filter_label = tk.Label(
            self.filter_banner,
            text="",
            font=("Segoe UI", 10, "bold"),
            bg=PRIMARY_LIGHT,
            fg=PRIMARY,
        )
        self.filter_label.pack(side=LEFT)
        make_button(
            self.filter_banner,
            "Show All Invoices",
            self.clear_client_filter,
            variant="secondary",
            padx=12,
            pady=5,
            font_size=9,
        ).pack(side=RIGHT)

        self.search_wrap = tk.Frame(self.inner, bg=BG_PAGE)
        self.search_wrap.pack(fill=X, pady=(0, 14))

        tb.Entry(self.search_wrap, textvariable=self.search_var, font=("Segoe UI", 10)).pack(
            side=LEFT, fill=X, expand=YES, padx=(0, 10), ipady=4
        )
        self.search_var.trace_add("write", lambda *_: self.load_invoices())

        make_button(
            self.search_wrap,
            "Clear",
            lambda: self.search_var.set(""),
            variant="secondary",
            padx=12,
            pady=6,
            font_size=9,
        ).pack(side=LEFT, padx=(0, 8))

        self.order_btn = make_button(
            self.search_wrap,
            "Order: Sequential (1 → N)",
            self._toggle_order,
            variant="secondary",
            padx=12,
            pady=6,
            font_size=9,
        )
        self.order_btn.pack(side=RIGHT)

        table_card = make_card(self.inner, padx=0, pady=0)
        table_card.pack(fill=BOTH, expand=YES)

        hdr = tk.Frame(table_card, bg=BG_TABLE_HDR, padx=16, pady=12)
        hdr.pack(fill=X)
        hdr.columnconfigure(0, weight=2, uniform="invcol")
        hdr.columnconfigure(1, weight=3, uniform="invcol")
        hdr.columnconfigure(2, weight=2, uniform="invcol")
        hdr.columnconfigure(3, weight=2, uniform="invcol")
        hdr.columnconfigure(4, weight=2, uniform="invcol")
        hdr.columnconfigure(5, weight=4)

        cols = [
            ("Invoice No.", "w"),
            ("Customer Name", "w"),
            ("Amount", "w"),
            ("Date", "w"),
            ("Generated", "w"),
            ("Action & Print", "e"),
        ]
        for col, (label, sticky_dir) in enumerate(cols):
            tk.Label(
                hdr, text=label, font=("Segoe UI", 10, "bold"), bg=BG_TABLE_HDR, fg=PRIMARY
            ).grid(row=0, column=col, sticky=sticky_dir, padx=(0, 8 if col < 5 else 0))

        tk.Frame(table_card, bg=BORDER, height=1).pack(fill=X)
        self.rows_holder = tk.Frame(table_card, bg=BG_CARD)
        self.rows_holder.pack(fill=BOTH, expand=YES)

    def set_client_filter(self, client_id, client_name=None):
        self.client_filter_id = client_id
        self.client_filter_name = client_name

    def clear_client_filter(self):
        self.client_filter_id = None
        self.client_filter_name = None
        self.refresh()

    def _toggle_order(self):
        self.descending = not self.descending
        if self.order_btn:
            self.order_btn.configure(
                text="Order: Latest First (N → 1)" if self.descending else "Order: Sequential (1 → N)"
            )
        self.load_invoices()

    def refresh(self):
        if self.filter_banner and self.filter_label:
            if self.client_filter_id is not None:
                self.filter_label.configure(
                    text=f"Showing invoices for client: {self.client_filter_name or ''}"
                )
                self.filter_banner.pack(fill=X, pady=(0, 12), before=self.search_wrap)
            else:
                self.filter_banner.pack_forget()
        self.load_invoices()

    def load_invoices(self):
        if not self.rows_holder:
            return
        for child in self.rows_holder.winfo_children():
            child.destroy()

        currency = self.app.db.get_setting("currency", "₹") or "₹"
        invoices = self.app.db.list_invoices(
            search=self.search_var.get(),
            client_id=self.client_filter_id,
            overdue_only=self.unpaid_only_mode,
            descending=self.descending,
        )

        if self.count_label:
            base = (
                "Unpaid invoices generated 30+ days ago"
                if self.unpaid_only_mode
                else "All generated invoices"
            )
            self.count_label.configure(
                text=f"{base}  •  {len(invoices)} invoice{'s' if len(invoices) != 1 else ''}"
            )

        if not invoices:
            msg = (
                "No overdue invoices (30+ days unpaid)!"
                if self.unpaid_only_mode
                else "No invoices found."
            )
            tk.Label(
                self.rows_holder,
                text=msg,
                font=("Segoe UI", 10),
                bg=BG_CARD,
                fg=TEXT_MUTED,
                pady=28,
            ).pack(anchor=CENTER)
            return

        for idx, inv in enumerate(invoices):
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

    def _view_invoice(self, inv_id):
        invoice = self.app.db.get_invoice(inv_id)
        if not invoice:
            messagebox.showerror("Not Found", "Invoice no longer exists.", parent=self)
            self.load_invoices()
            return
        InvoicePreviewDialog(self, invoice, self.app.db.get_all_settings())

    def _edit_invoice(self, inv_id):
        self.app.open_generate_invoice(invoice_id=inv_id)

    def _set_status(self, inv_id, new_status):
        self.app.db.set_invoice_status(inv_id, new_status)
        self.app.refresh_nav_counts()
        self.load_invoices()

    def _print_invoice(self, inv_id):
        invoice = self.app.db.get_invoice(inv_id)
        if not invoice:
            messagebox.showerror("Not Found", "Invoice no longer exists.", parent=self)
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
        if not invoice:
            messagebox.showerror("Not Found", "Invoice no longer exists.", parent=self)
            return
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
            self.load_invoices()
