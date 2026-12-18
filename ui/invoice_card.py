import tkinter as tk
from datetime import date, datetime
from ttkbootstrap.constants import LEFT

from ui.theme import (
    BG_CARD,
    DANGER_BG,
    DANGER_TEXT,
    SUCCESS_TEXT,
    TEXT_DARK,
    TEXT_MUTED,
    WARN_TEXT,
    days_ago_label,
    make_button,
)

OVERDUE_DAYS = 30


def get_invoice_display_state(invoice):
    status = str(invoice.get("status", "Unpaid"))
    if status == "Paid":
        return "Paid", "success", "default"

    inv_date_str = str(invoice.get("date", "")).strip()
    is_overdue = False
    if inv_date_str:
        try:
            inv_date = datetime.strptime(inv_date_str, "%Y-%m-%d").date()
            is_overdue = (date.today() - inv_date).days >= OVERDUE_DAYS
        except ValueError:
            is_overdue = False

    if is_overdue:
        label = "Partial (Overdue)" if status == "Partial" else "Overdue (30+ days)"
        return label, "danger", "danger"

    if status == "Partial":
        return "Partial", "info", "default"

    return "Unpaid", "secondary", "default"


class InvoiceRow(tk.Frame):
    def __init__(
        self,
        parent,
        invoice,
        currency,
        on_view,
        on_edit,
        on_toggle_paid,
        on_print,
        on_delete,
        on_save=None,
    ):
        status_label, badge_style, _ = get_invoice_display_state(invoice)
        is_overdue = badge_style == "danger"
        row_bg = DANGER_BG if is_overdue else BG_CARD
        primary_fg = DANGER_TEXT if is_overdue else TEXT_DARK
        muted_fg = DANGER_TEXT if is_overdue else TEXT_MUTED

        super().__init__(parent, bg=row_bg, padx=16, pady=12)

        self.columnconfigure(0, weight=2, uniform="invcol")
        self.columnconfigure(1, weight=3, uniform="invcol")
        self.columnconfigure(2, weight=2, uniform="invcol")
        self.columnconfigure(3, weight=2, uniform="invcol")
        self.columnconfigure(4, weight=2, uniform="invcol")
        self.columnconfigure(5, weight=4)

        tk.Label(
            self,
            text=invoice["invoice_no"],
            font=("Segoe UI", 10, "bold"),
            bg=row_bg,
            fg=primary_fg,
        ).grid(row=0, column=0, sticky="w", padx=(0, 8))

        c1 = tk.Frame(self, bg=row_bg)
        c1.grid(row=0, column=1, sticky="w", padx=(0, 8))
        tk.Label(
            c1,
            text=invoice.get("client_name", ""),
            font=("Segoe UI", 10, "bold"),
            bg=row_bg,
            fg=primary_fg,
        ).pack(anchor="w")
        biz = invoice.get("client_business_name", "")
        if biz:
            tk.Label(c1, text=biz, font=("Segoe UI", 8), bg=row_bg, fg=muted_fg).pack(anchor="w")

        total_amt = float(invoice.get("total_amount", 0.0))
        paid_amt = float(invoice.get("paid_amount", 0.0))
        rem_amt = max(0.0, total_amt - paid_amt)

        c2 = tk.Frame(self, bg=row_bg)
        c2.grid(row=0, column=2, sticky="w", padx=(0, 8))
        tk.Label(
            c2,
            text=f"{currency}{total_amt:,.2f}",
            font=("Segoe UI", 10, "bold"),
            bg=row_bg,
            fg=primary_fg,
        ).pack(anchor="w")
        tk.Label(
            c2,
            text=f"Paid: {currency}{paid_amt:,.2f}",
            font=("Segoe UI", 8, "bold" if paid_amt > 0 else "normal"),
            bg=row_bg,
            fg=SUCCESS_TEXT if paid_amt > 0 else muted_fg,
        ).pack(anchor="w")
        rem_fg = DANGER_TEXT if is_overdue else (WARN_TEXT if rem_amt > 0 else SUCCESS_TEXT)
        tk.Label(
            c2,
            text=f"Remaining: {currency}{rem_amt:,.2f}",
            font=("Segoe UI", 8, "bold"),
            bg=row_bg,
            fg=rem_fg,
        ).pack(anchor="w")

        c3 = tk.Frame(self, bg=row_bg)
        c3.grid(row=0, column=3, sticky="w", padx=(0, 8))
        tk.Label(
            c3,
            text=invoice["date"],
            font=("Segoe UI", 10),
            bg=row_bg,
            fg=primary_fg,
        ).pack(anchor="w")
        status_fg = (
            SUCCESS_TEXT
            if status_label == "Paid"
            else (DANGER_TEXT if is_overdue else TEXT_MUTED)
        )
        tk.Label(
            c3,
            text=status_label,
            font=("Segoe UI", 8, "bold"),
            bg=row_bg,
            fg=status_fg,
        ).pack(anchor="w")

        c4 = tk.Frame(self, bg=row_bg)
        c4.grid(row=0, column=4, sticky="w", padx=(0, 8))
        tk.Label(
            c4,
            text=days_ago_label(str(invoice["date"])),
            font=("Segoe UI", 9, "bold" if is_overdue else "normal"),
            bg=row_bg,
            fg=muted_fg,
        ).pack(anchor="w")
        last_paid = str(invoice.get("last_paid_date", "") or "").strip()
        if not last_paid and paid_amt > 0 and invoice.get("updated_at"):
            last_paid = str(invoice["updated_at"])[:10]
        if paid_amt > 0 and last_paid:
            tk.Label(
                c4,
                text=f"Paid on: {last_paid}",
                font=("Segoe UI", 8, "bold"),
                bg=row_bg,
                fg=SUCCESS_TEXT,
            ).pack(anchor="w")

        actions = tk.Frame(self, bg=row_bg)
        actions.grid(row=0, column=5, sticky="e")

        if invoice.get("status") == "Paid":
            make_button(
                actions,
                "Paid ✓",
                lambda: on_toggle_paid(invoice["id"], "Unpaid"),
                variant="success_outline",
                padx=10,
                pady=5,
                font_size=9,
            ).pack(side=LEFT, padx=(0, 5))
        else:
            make_button(
                actions,
                "Mark Paid",
                lambda: on_toggle_paid(invoice["id"], "Paid"),
                variant="danger" if is_overdue else "primary",
                padx=10,
                pady=5,
                font_size=9,
            ).pack(side=LEFT, padx=(0, 5))

        make_button(
            actions,
            "View",
            lambda: on_view(invoice["id"]),
            variant="secondary",
            padx=9,
            pady=5,
            font_size=9,
        ).pack(side=LEFT, padx=(0, 5))

        make_button(
            actions,
            "Edit",
            lambda: on_edit(invoice["id"]),
            variant="secondary",
            padx=9,
            pady=5,
            font_size=9,
        ).pack(side=LEFT, padx=(0, 5))

        make_button(
            actions,
            "Print",
            lambda: on_print(invoice["id"]),
            variant="secondary",
            padx=11,
            pady=5,
            font_size=9,
        ).pack(side=LEFT, padx=(0, 5))

        if on_save is not None:
            make_button(
                actions,
                "Save",
                lambda: on_save(invoice["id"]),
                variant="secondary",
                padx=10,
                pady=5,
                font_size=9,
            ).pack(side=LEFT, padx=(0, 5))

        make_button(
            actions,
            "Delete",
            lambda: on_delete(invoice["id"], invoice["invoice_no"]),
            variant="danger_outline",
            padx=9,
            pady=5,
            font_size=9,
        ).pack(side=LEFT)


InvoiceCard = InvoiceRow
