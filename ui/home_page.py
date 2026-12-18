import tkinter as tk
import ttkbootstrap as tb
from ttkbootstrap.constants import *
from ttkbootstrap.scrolled import ScrolledFrame

from ui.theme import (
    BG_CARD,
    BG_PAGE,
    DANGER_TEXT,
    PRIMARY,
    SUCCESS_TEXT,
    TEXT_DARK,
    TEXT_MUTED,
    WARN_TEXT,
    make_button,
    make_card,
)


class HomePage(tb.Frame):
    def __init__(self, parent, app):
        super().__init__(parent)
        self.app = app
        self.stat_labels = {}
        self.billed_lbl = None
        self.outstanding_lbl = None
        self.company_label = None
        self._setup_ui()

    def _setup_ui(self):
        outer = tk.Frame(self, bg=BG_PAGE)
        outer.pack(fill=BOTH, expand=YES)

        scroll = ScrolledFrame(outer, autohide=True)
        scroll.pack(fill=BOTH, expand=YES)

        inner = tk.Frame(scroll, bg=BG_PAGE, padx=28, pady=22)
        inner.pack(fill=BOTH, expand=YES)

        hero = tk.Frame(inner, bg=BG_PAGE)
        hero.pack(fill=X, pady=(0, 18))

        left = tk.Frame(hero, bg=BG_PAGE)
        left.pack(side=LEFT)
        self.company_label = tk.Label(
            left,
            text="ANKITA TRADERS — Dashboard",
            font=("Segoe UI", 18, "bold"),
            bg=BG_PAGE,
            fg=TEXT_DARK,
        )
        self.company_label.pack(anchor=W)
        tk.Label(
            left,
            text="Quick overview of your bills, overdue payments, clients, and products.",
            font=("Segoe UI", 10),
            bg=BG_PAGE,
            fg=TEXT_MUTED,
        ).pack(anchor=W, pady=(2, 0))

        make_button(
            hero,
            "+ Generate New Invoice",
            lambda: self.app.open_generate_invoice(),
            variant="primary",
            padx=18,
            pady=9,
        ).pack(side=RIGHT, anchor=CENTER)

        # Summary cards
        stats_row = tk.Frame(inner, bg=BG_PAGE)
        stats_row.pack(fill=X, pady=(0, 14))
        for col in range(4):
            stats_row.columnconfigure(col, weight=1, uniform="stat")

        cards = [
            ("total_invoices", "Total Invoices", PRIMARY, TEXT_DARK, lambda: self.app.show_page("invoices")),
            ("unpaid_invoices", "Overdue (30+ Days)", DANGER_TEXT, DANGER_TEXT, lambda: self.app.show_page("overdue")),
            ("total_clients", "Total Clients", "#2563eb", "#1d4ed8", lambda: self.app.show_page("clients")),
            ("total_products", "Total Products", SUCCESS_TEXT, SUCCESS_TEXT, lambda: self.app.show_page("products")),
        ]
        for idx, (key, title, strip_col, val_col, on_click) in enumerate(cards):
            card = make_card(stats_row, padx=0, pady=0)
            card.grid(row=0, column=idx, sticky="nsew", padx=(0 if idx == 0 else 12, 0))
            card.configure(cursor="hand2")

            strip = tk.Frame(card, bg=strip_col, height=4)
            strip.pack(fill=X)

            body = tk.Frame(card, bg=BG_CARD, padx=18, pady=14)
            body.pack(fill=BOTH, expand=YES)

            title_lbl = tk.Label(
                body, text=title, font=("Segoe UI", 9, "bold"), bg=BG_CARD, fg=TEXT_MUTED
            )
            title_lbl.pack(anchor=W)
            val_lbl = tk.Label(
                body, text="0", font=("Segoe UI", 22, "bold"), bg=BG_CARD, fg=val_col
            )
            val_lbl.pack(anchor=W, pady=(4, 2))
            hint_lbl = tk.Label(
                body, text="Click to open →", font=("Segoe UI", 8), bg=BG_CARD, fg=TEXT_MUTED
            )
            hint_lbl.pack(anchor=W)
            self.stat_labels[key] = val_lbl

            for widget in (card, strip, body, title_lbl, val_lbl, hint_lbl):
                widget.bind("<Button-1>", lambda _e, fn=on_click: fn())

        # Billed & Outstanding bar
        fin_row = tk.Frame(inner, bg=BG_PAGE)
        fin_row.pack(fill=X, pady=(0, 18))
        fin_row.columnconfigure(0, weight=1, uniform="fin")
        fin_row.columnconfigure(1, weight=1, uniform="fin")

        f1 = make_card(fin_row, padx=18, pady=14)
        f1.grid(row=0, column=0, sticky="nsew", padx=(0, 12))
        tk.Label(
            f1, text="Total Billed Amount", font=("Segoe UI", 9, "bold"), bg=BG_CARD, fg=TEXT_MUTED
        ).pack(anchor=W)
        self.billed_lbl = tk.Label(
            f1, text="₹0.00", font=("Segoe UI", 17, "bold"), bg=BG_CARD, fg=TEXT_DARK
        )
        self.billed_lbl.pack(anchor=W, pady=(3, 0))

        f2 = make_card(fin_row, padx=18, pady=14)
        f2.grid(row=0, column=1, sticky="nsew")
        tk.Label(
            f2,
            text="Total Outstanding (Pending Collection)",
            font=("Segoe UI", 9, "bold"),
            bg=BG_CARD,
            fg=TEXT_MUTED,
        ).pack(anchor=W)
        self.outstanding_lbl = tk.Label(
            f2, text="₹0.00", font=("Segoe UI", 17, "bold"), bg=BG_CARD, fg=WARN_TEXT
        )
        self.outstanding_lbl.pack(anchor=W, pady=(3, 0))

        actions_card = make_card(inner, padx=22, pady=20)
        actions_card.pack(fill=BOTH, expand=YES)

        tk.Label(
            actions_card,
            text="Quick Actions",
            font=("Segoe UI", 13, "bold"),
            bg=BG_CARD,
            fg=TEXT_DARK,
        ).pack(anchor=W, pady=(0, 14))

        grid = tk.Frame(actions_card, bg=BG_CARD)
        grid.pack(fill=BOTH, expand=YES)
        for col in range(3):
            grid.columnconfigure(col, weight=1, uniform="qcol")

        quick_links = [
            (
                "Generate Invoice",
                "Create a new bill with auto invoice number & calendar",
                "primary",
                lambda: self.app.open_generate_invoice(),
            ),
            (
                "All Invoices",
                "Search, view, edit, print, save PDF & mark paid",
                "secondary",
                lambda: self.app.show_page("invoices"),
            ),
            (
                "Overdue Invoices",
                "Check unpaid bills older than 30 days",
                "danger_outline",
                lambda: self.app.show_page("overdue"),
            ),
            (
                "Clients & Ledger",
                "Manage customers, ledgers & receive payments",
                "secondary",
                lambda: self.app.show_page("clients"),
            ),
            (
                "Products",
                "Add, update & delete products and units",
                "secondary",
                lambda: self.app.show_page("products"),
            ),
            (
                "Admin & Backup",
                "App Lock PIN, business info, backup & restore",
                "secondary",
                lambda: self.app.show_page("admin"),
            ),
        ]

        for idx, (title, subtitle, variant, cmd) in enumerate(quick_links):
            r, c = divmod(idx, 3)
            box = make_card(grid, padx=16, pady=14)
            box.grid(row=r, column=c, sticky="nsew", padx=(0 if c == 0 else 12, 0), pady=(0, 12))
            tk.Label(
                box, text=title, font=("Segoe UI", 11, "bold"), bg=BG_CARD, fg=TEXT_DARK
            ).pack(anchor=W)
            tk.Label(
                box,
                text=subtitle,
                font=("Segoe UI", 9),
                bg=BG_CARD,
                fg=TEXT_MUTED,
                wraplength=260,
                justify=LEFT,
            ).pack(anchor=W, pady=(4, 12))
            make_button(
                box,
                f"Open {title}",
                cmd,
                variant=variant,
                padx=14,
                pady=7,
                font_size=9,
            ).pack(anchor=W)

        tk.Label(
            inner,
            text=f"Saved Locally on This PC: {self.app.db.db_path}",
            font=("Segoe UI", 9),
            bg=BG_PAGE,
            fg=TEXT_MUTED,
        ).pack(anchor=W, pady=(14, 0))

    def refresh(self):
        settings = self.app.db.get_all_settings()
        company = settings.get("company_name", "ANKITA TRADERS") or "ANKITA TRADERS"
        currency = settings.get("currency", "₹") or "₹"
        if self.company_label:
            self.company_label.configure(text=f"{company} — Dashboard")

        stats = self.app.db.get_dashboard_stats()
        for key, lbl in self.stat_labels.items():
            lbl.configure(text=str(stats.get(key, 0)))

        if self.billed_lbl:
            self.billed_lbl.configure(text=f"{currency}{stats.get('total_billed', 0.0):,.2f}")
        if self.outstanding_lbl:
            self.outstanding_lbl.configure(
                text=f"{currency}{stats.get('total_outstanding', 0.0):,.2f}"
            )
