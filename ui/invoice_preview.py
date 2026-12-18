import tkinter as tk
from tkinter import messagebox
import ttkbootstrap as tb
from ttkbootstrap.constants import *

from printing import amount_in_words, format_qty, print_invoice_in_browser
from ui.theme import (
    BG_CARD,
    BG_PAGE,
    BORDER,
    BRAND_COLOR,
    PRIMARY,
    TEXT_DARK,
    TEXT_MUTED,
    load_tk_logo,
    make_button,
    make_card,
    prompt_save_invoice_to_device,
)


class InvoicePreviewDialog(tb.Toplevel):
    def __init__(self, parent, invoice, settings):
        super().__init__(parent)
        self.invoice = invoice
        self.settings = settings
        self.currency = settings.get("currency", "₹") or "₹"
        self._logo_photo = None

        self.title(
            f"Invoice {invoice['invoice_no']} - {settings.get('company_name', 'ANKITA TRADERS')}"
        )
        self.geometry("860x700")
        self.minsize(720, 560)
        self.configure(bg=BG_PAGE)
        self.transient(parent.winfo_toplevel())
        self.grab_set()

        self._setup_ui()

    def _setup_ui(self):
        # Pack bottom action bar first so it stays visible on small screens
        btn_bar = tk.Frame(self, bg=BG_CARD, padx=20, pady=14)
        btn_bar.pack(side=BOTTOM, fill=X)
        tk.Frame(self, bg=BORDER, height=1).pack(side=BOTTOM, fill=X)

        make_button(
            btn_bar, "Print Invoice", self._print_invoice, variant="primary", padx=18, pady=8
        ).pack(side=LEFT, padx=(0, 10))
        make_button(
            btn_bar,
            "Save to PC",
            lambda: prompt_save_invoice_to_device(self, self.invoice, self.settings),
            variant="secondary",
            padx=18,
            pady=8,
        ).pack(side=LEFT, padx=(0, 10))
        make_button(
            btn_bar, "Close", self.destroy, variant="secondary", padx=16, pady=8
        ).pack(side=LEFT)

        outer = tk.Frame(self, bg=BG_PAGE, padx=22, pady=18)
        outer.pack(fill=BOTH, expand=YES)

        sheet = make_card(outer, padx=24, pady=20)
        sheet.pack(fill=BOTH, expand=YES)

        company_name = self.settings.get("company_name", "ANKITA TRADERS") or "ANKITA TRADERS"
        company_address = (
            self.settings.get(
                "company_address",
                "Shop no 3, Opp Vegetable Market, Ulhasnagar - 421001",
            )
            or "Shop no 3, Opp Vegetable Market, Ulhasnagar - 421001"
        )
        company_phone = (
            self.settings.get("company_phone", "Rajesh Lulla: 9320666664")
            or "Rajesh Lulla: 9320666664"
        )

        tk.Label(
            sheet,
            text="|| ॐ साईं राम ||",
            font=("Nirmala UI", 10, "bold"),
            bg=BG_CARD,
            fg="#002179",
        ).pack(anchor=CENTER, pady=(0, 2))

        if company_name.strip().upper() == "ANKITA TRADERS":
            self._logo_photo = load_tk_logo(max_height=68)
        if self._logo_photo is not None:
            tk.Label(sheet, image=self._logo_photo, bg=BG_CARD).pack(anchor=CENTER)
        else:
            tk.Label(
                sheet,
                text=company_name.upper(),
                font=("Georgia", 18, "bold"),
                bg=BG_CARD,
                fg=BRAND_COLOR,
            ).pack(anchor=CENTER)

        tk.Label(
            sheet, text=company_address, font=("Segoe UI", 9), bg=BG_CARD, fg=TEXT_MUTED
        ).pack(anchor=CENTER)
        tk.Label(
            sheet, text=company_phone, font=("Segoe UI", 9), bg=BG_CARD, fg=TEXT_MUTED
        ).pack(anchor=CENTER)

        tk.Frame(sheet, bg=BORDER, height=1).pack(fill=X, pady=12)

        details = tk.Frame(sheet, bg=BG_CARD)
        details.pack(fill=X, pady=(0, 12))
        details.columnconfigure(0, weight=2)
        details.columnconfigure(1, weight=1)

        client = self.invoice.get("client") or {}
        left = tk.Frame(details, bg=BG_CARD)
        left.grid(row=0, column=0, sticky="nw")
        tk.Label(
            left,
            text=f"Customer Name: {self.invoice.get('client_name', '')}",
            font=("Segoe UI", 10, "bold"),
            bg=BG_CARD,
            fg=TEXT_DARK,
        ).pack(anchor=W)
        tk.Label(
            left,
            text=f"Business Name: {client.get('business_name') or '—'}",
            font=("Segoe UI", 9),
            bg=BG_CARD,
            fg=TEXT_DARK,
        ).pack(anchor=W)
        tk.Label(
            left,
            text=f"Mobile No.: {client.get('phone') or '—'}",
            font=("Segoe UI", 9),
            bg=BG_CARD,
            fg=TEXT_DARK,
        ).pack(anchor=W)
        tk.Label(
            left,
            text=f"Address: {client.get('address') or '—'}",
            font=("Segoe UI", 9),
            bg=BG_CARD,
            fg=TEXT_MUTED,
            wraplength=440,
            justify=LEFT,
        ).pack(anchor=W)

        right = tk.Frame(details, bg=BG_CARD)
        right.grid(row=0, column=1, sticky="ne")
        tk.Label(
            right,
            text=f"Invoice No.: {self.invoice['invoice_no']}",
            font=("Segoe UI", 11, "bold"),
            bg=BG_CARD,
            fg=PRIMARY,
        ).pack(anchor=E)
        tk.Label(
            right,
            text=f"Date: {self.invoice['date']}",
            font=("Segoe UI", 10),
            bg=BG_CARD,
            fg=TEXT_DARK,
        ).pack(anchor=E, pady=(2, 4))
        status = self.invoice.get("status", "Unpaid")
        tk.Label(
            right,
            text=f"Status: {status}",
            font=("Segoe UI", 9, "bold"),
            bg=BG_CARD,
            fg=PRIMARY if status == "Paid" else TEXT_MUTED,
        ).pack(anchor=E)

        columns = ("no", "particulars", "qty", "unit", "rate", "amount")
        tree = tb.Treeview(sheet, columns=columns, show="headings", height=9, bootstyle="success")
        tree.heading("no", text="No.")
        tree.heading("particulars", text="Particulars")
        tree.heading("qty", text="Qty.")
        tree.heading("unit", text="Unit")
        tree.heading("rate", text="Rate")
        tree.heading("amount", text="Amount")

        tree.column("no", width=45, anchor=CENTER, stretch=False)
        tree.column("particulars", width=270, anchor=W)
        tree.column("qty", width=80, anchor=E)
        tree.column("unit", width=85, anchor=W)
        tree.column("rate", width=110, anchor=E)
        tree.column("amount", width=125, anchor=E)

        for idx, item in enumerate(self.invoice.get("items", []), start=1):
            tree.insert(
                "",
                END,
                values=(
                    idx,
                    item["product_name"],
                    format_qty(float(item["quantity"])),
                    item.get("unit", ""),
                    f"{self.currency}{float(item['rate']):,.2f}",
                    f"{self.currency}{float(item['line_total']):,.2f}",
                ),
            )
        tree.pack(fill=BOTH, expand=YES, pady=(0, 12))

        total_amt = float(self.invoice.get("total_amount", 0))
        words = amount_in_words(total_amt, self.currency)

        summary = tk.Frame(sheet, bg=BG_CARD)
        summary.pack(fill=X, pady=(0, 8))
        tk.Label(
            summary,
            text=f"Total: {self.currency}{total_amt:,.2f}",
            font=("Segoe UI", 13, "bold"),
            bg=BG_CARD,
            fg=PRIMARY,
        ).pack(side=RIGHT)
        tk.Label(
            summary,
            text=f"Amount in Words: {words}",
            font=("Segoe UI", 9, "bold"),
            bg=BG_CARD,
            fg=TEXT_DARK,
            wraplength=520,
            justify=LEFT,
        ).pack(side=LEFT)

        sigs = tk.Frame(sheet, bg=BG_CARD, pady=8)
        sigs.pack(fill=X)
        tk.Label(
            sigs, text="For Customer", font=("Segoe UI", 9, "italic"), bg=BG_CARD, fg=TEXT_MUTED
        ).pack(side=LEFT)
        tk.Label(
            sigs,
            text=f"For {company_name}",
            font=("Segoe UI", 9, "italic"),
            bg=BG_CARD,
            fg=TEXT_MUTED,
        ).pack(side=RIGHT)

    def _print_invoice(self):
        try:
            saved_path = print_invoice_in_browser(self.invoice, self.settings)
            messagebox.showinfo(
                "Print Ready",
                f"Printable invoice opened in browser.\nSaved copy: {saved_path}",
                parent=self,
            )
        except Exception as err:
            messagebox.showerror(
                "Print Error", f"Could not open printable invoice:\n{err}", parent=self
            )
