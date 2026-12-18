import tkinter as tk
from tkinter import messagebox
import ttkbootstrap as tb
from ttkbootstrap.constants import *
from ttkbootstrap.scrolled import ScrolledFrame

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
    make_button,
    make_card,
)


class ClientsPage(tb.Frame):
    def __init__(self, parent, app):
        super().__init__(parent)
        self.app = app
        self.search_var = tk.StringVar()

        self.editing_client_id = None
        self.form_visible = False

        self.name_var = tk.StringVar()
        self.business_var = tk.StringVar()
        self.phone_var = tk.StringVar()
        self.address_var = tk.StringVar()

        self.scroll = None
        self.inner = None
        self.form_card = None
        self.form_title_lbl = None
        self.save_btn = None
        self.name_entry = None
        self.table_card = None
        self.rows_holder = None

        self._setup_ui()

    def _setup_ui(self):
        outer = tk.Frame(self, bg=BG_PAGE)
        outer.pack(fill=BOTH, expand=YES)

        self.scroll = ScrolledFrame(outer, autohide=True)
        self.scroll.pack(fill=BOTH, expand=YES)

        self.inner = tk.Frame(self.scroll, bg=BG_PAGE, padx=28, pady=22)
        self.inner.pack(fill=BOTH, expand=YES)

        header = tk.Frame(self.inner, bg=BG_PAGE)
        header.pack(fill=X, pady=(0, 16))

        left = tk.Frame(header, bg=BG_PAGE)
        left.pack(side=LEFT)
        tk.Label(
            left, text="Clients", font=("Segoe UI", 18, "bold"), bg=BG_PAGE, fg=TEXT_DARK
        ).pack(anchor=W)
        tk.Label(
            left,
            text="Manage all saved clients",
            font=("Segoe UI", 10),
            bg=BG_PAGE,
            fg=TEXT_MUTED,
        ).pack(anchor=W, pady=(2, 0))

        make_button(
            header,
            "+ Add New Client",
            self._open_add_form,
            variant="primary",
            padx=18,
            pady=9,
        ).pack(side=RIGHT, anchor=CENTER)

        # Add / Edit form card (starts hidden)
        self.form_card = make_card(self.inner, padx=24, pady=20)

        self.form_title_lbl = tk.Label(
            self.form_card,
            text="Add New Client",
            font=("Segoe UI", 13, "bold"),
            bg=BG_CARD,
            fg=TEXT_DARK,
        )
        self.form_title_lbl.pack(anchor=CENTER, pady=(0, 16))

        grid = tk.Frame(self.form_card, bg=BG_CARD)
        grid.pack(fill=X, pady=(0, 16))
        grid.columnconfigure(0, weight=1, uniform="col")
        grid.columnconfigure(1, weight=1, uniform="col")

        tk.Label(
            grid, text="Customer Name *", font=("Segoe UI", 10, "bold"), bg=BG_CARD, fg=TEXT_DARK
        ).grid(row=0, column=0, sticky="w", padx=(0, 14), pady=(0, 4))
        tk.Label(
            grid, text="Business Name", font=("Segoe UI", 10, "bold"), bg=BG_CARD, fg=TEXT_DARK
        ).grid(row=0, column=1, sticky="w", pady=(0, 4))

        self.name_entry = tb.Entry(grid, textvariable=self.name_var, font=("Segoe UI", 10))
        self.name_entry.grid(row=1, column=0, sticky="ew", padx=(0, 14), pady=(0, 14), ipady=4)

        tb.Entry(grid, textvariable=self.business_var, font=("Segoe UI", 10)).grid(
            row=1, column=1, sticky="ew", pady=(0, 14), ipady=4
        )

        tk.Label(
            grid, text="Mobile Number", font=("Segoe UI", 10, "bold"), bg=BG_CARD, fg=TEXT_DARK
        ).grid(row=2, column=0, sticky="w", padx=(0, 14), pady=(0, 4))
        tk.Label(
            grid, text="Shop Address", font=("Segoe UI", 10, "bold"), bg=BG_CARD, fg=TEXT_DARK
        ).grid(row=2, column=1, sticky="w", pady=(0, 4))

        tb.Entry(grid, textvariable=self.phone_var, font=("Segoe UI", 10)).grid(
            row=3, column=0, sticky="ew", padx=(0, 14), ipady=4
        )
        tb.Entry(grid, textvariable=self.address_var, font=("Segoe UI", 10)).grid(
            row=3, column=1, sticky="ew", ipady=4
        )

        btn_row = tk.Frame(self.form_card, bg=BG_CARD)
        btn_row.pack(fill=X)
        self.save_btn = make_button(
            btn_row, "Save Client", self._save_form, variant="primary", padx=18, pady=8
        )
        self.save_btn.pack(side=LEFT, padx=(0, 10))
        make_button(
            btn_row, "Cancel", self._hide_form, variant="secondary", padx=16, pady=8
        ).pack(side=LEFT)

        # Search bar
        search_wrap = tk.Frame(self.inner, bg=BG_PAGE)
        search_wrap.pack(fill=X, pady=(0, 14))
        tb.Entry(search_wrap, textvariable=self.search_var, font=("Segoe UI", 10)).pack(
            side=LEFT, fill=X, expand=YES, padx=(0, 10), ipady=4
        )
        self.search_var.trace_add("write", lambda *_: self._render_rows())
        make_button(
            search_wrap,
            "Clear Search",
            lambda: self.search_var.set(""),
            variant="secondary",
            padx=14,
            pady=6,
            font_size=9,
        ).pack(side=RIGHT)

        self.table_card = make_card(self.inner, padx=0, pady=0)
        self.table_card.pack(fill=BOTH, expand=YES)

        hdr = tk.Frame(self.table_card, bg=BG_TABLE_HDR, padx=16, pady=12)
        hdr.pack(fill=X)
        hdr.columnconfigure(0, weight=3)
        hdr.columnconfigure(1, weight=2)
        hdr.columnconfigure(2, weight=2)
        hdr.columnconfigure(3, weight=2)
        hdr.columnconfigure(4, weight=0)

        for col, text in enumerate(
            ("Customer Name", "Business / Mobile", "Address", "Outstanding", "Actions")
        ):
            tk.Label(
                hdr,
                text=text,
                font=("Segoe UI", 10, "bold"),
                bg=BG_TABLE_HDR,
                fg=PRIMARY,
            ).grid(row=0, column=col, sticky="w" if col < 4 else "e", padx=(0, 10))

        tk.Frame(self.table_card, bg=BORDER, height=1).pack(fill=X)
        self.rows_holder = tk.Frame(self.table_card, bg=BG_CARD)
        self.rows_holder.pack(fill=BOTH, expand=YES)

    def _open_add_form(self):
        self.editing_client_id = None
        self.name_var.set("")
        self.business_var.set("")
        self.phone_var.set("")
        self.address_var.set("")
        if self.form_title_lbl:
            self.form_title_lbl.configure(text="Add New Client")
        if self.save_btn:
            self.save_btn.configure(text="Save Client")
        self._show_form()

    def _open_edit_form(self, client):
        self.editing_client_id = int(client["id"])
        self.name_var.set(client.get("name", ""))
        self.business_var.set(client.get("business_name", ""))
        self.phone_var.set(client.get("phone", ""))
        self.address_var.set(client.get("address", ""))
        if self.form_title_lbl:
            self.form_title_lbl.configure(text=f"Edit Client — {client['name']}")
        if self.save_btn:
            self.save_btn.configure(text="Update Client")
        self._show_form()

    def _show_form(self):
        if self.form_card and not self.form_visible and self.inner:
            children = self.inner.winfo_children()
            self.form_card.pack(fill=X, pady=(0, 16), after=children[0])
            self.form_visible = True
        if self.name_entry:
            self.name_entry.focus_set()

    def _hide_form(self):
        if self.form_card and self.form_visible:
            self.form_card.pack_forget()
            self.form_visible = False
        self.editing_client_id = None

    def _save_form(self):
        name = self.name_var.get().strip()
        if not name:
            messagebox.showwarning("Required", "Customer Name is required.", parent=self)
            return
        business = self.business_var.get().strip()
        phone = self.phone_var.get().strip()
        address = self.address_var.get().strip()

        if self.editing_client_id is not None:
            self.app.db.update_client(self.editing_client_id, name, business, address, phone)
        else:
            self.app.db.add_client(name, business, address, phone)

        self._hide_form()
        self._render_rows()

    def refresh(self):
        self._render_rows()

    def _render_rows(self):
        if not self.rows_holder:
            return
        for child in self.rows_holder.winfo_children():
            child.destroy()

        currency = self.app.db.get_setting("currency", "₹") or "₹"
        clients = self.app.db.list_clients(search=self.search_var.get())
        if not clients:
            tk.Label(
                self.rows_holder,
                text="No clients found. Click '+ Add New Client' to create one.",
                font=("Segoe UI", 10),
                bg=BG_CARD,
                fg=TEXT_MUTED,
                pady=28,
            ).pack(anchor=CENTER)
            return

        for idx, client in enumerate(clients):
            if idx > 0:
                tk.Frame(self.rows_holder, bg=BORDER, height=1).pack(fill=X)

            row = tk.Frame(self.rows_holder, bg=BG_CARD, padx=16, pady=12)
            row.pack(fill=X)
            row.columnconfigure(0, weight=3)
            row.columnconfigure(1, weight=2)
            row.columnconfigure(2, weight=2)
            row.columnconfigure(3, weight=2)
            row.columnconfigure(4, weight=0)

            c0 = tk.Frame(row, bg=BG_CARD)
            c0.grid(row=0, column=0, sticky="w", padx=(0, 10))
            tk.Label(
                c0, text=client["name"], font=("Segoe UI", 10, "bold"), bg=BG_CARD, fg=TEXT_DARK
            ).pack(anchor=W)
            count = int(client.get("invoice_count", 0))
            tk.Label(
                c0,
                text=f"{count} invoice{'s' if count != 1 else ''}",
                font=("Segoe UI", 8),
                bg=BG_CARD,
                fg=TEXT_MUTED,
            ).pack(anchor=W)

            c1 = tk.Frame(row, bg=BG_CARD)
            c1.grid(row=0, column=1, sticky="w", padx=(0, 10))
            tk.Label(
                c1,
                text=client.get("business_name") or "—",
                font=("Segoe UI", 9, "bold"),
                bg=BG_CARD,
                fg=TEXT_DARK,
            ).pack(anchor=W)
            tk.Label(
                c1,
                text=client.get("phone") or "—",
                font=("Segoe UI", 9),
                bg=BG_CARD,
                fg=TEXT_MUTED,
            ).pack(anchor=W)

            tk.Label(
                row,
                text=client.get("address") or "—",
                font=("Segoe UI", 9),
                bg=BG_CARD,
                fg=TEXT_MUTED,
                wraplength=210,
                justify=LEFT,
            ).grid(row=0, column=2, sticky="w", padx=(0, 10))

            outstanding = float(client.get("total_outstanding", 0.0))
            out_fg = DANGER_TEXT if outstanding > 0 else SUCCESS_TEXT
            tk.Label(
                row,
                text=f"{currency}{outstanding:,.2f}",
                font=("Segoe UI", 10, "bold"),
                bg=BG_CARD,
                fg=out_fg,
            ).grid(row=0, column=3, sticky="w", padx=(0, 10))

            actions = tk.Frame(row, bg=BG_CARD)
            actions.grid(row=0, column=4, sticky="e")

            make_button(
                actions,
                "View Ledger",
                lambda c=client: self.app.open_client_ledger(c["id"]),
                variant="primary",
                padx=10,
                pady=5,
                font_size=9,
            ).pack(side=LEFT, padx=(0, 5))

            make_button(
                actions,
                "Invoices",
                lambda c=client: self.app.open_client_invoices(c["id"], c["name"]),
                variant="secondary",
                padx=10,
                pady=5,
                font_size=9,
            ).pack(side=LEFT, padx=(0, 5))

            make_button(
                actions,
                "Edit",
                lambda c=client: self._open_edit_form(c),
                variant="secondary",
                padx=10,
                pady=5,
                font_size=9,
            ).pack(side=LEFT, padx=(0, 5))

            make_button(
                actions,
                "Delete",
                lambda c=client: self._delete_client(c),
                variant="danger_outline",
                padx=10,
                pady=5,
                font_size=9,
            ).pack(side=LEFT)

    def _delete_client(self, client):
        inv_count = int(client.get("invoice_count", 0))
        ok = messagebox.askyesno(
            "Confirm Delete Client",
            f"Are you sure you want to delete '{client['name']}'?\n\n"
            f"This will also permanently delete all {inv_count} invoice(s) and payment records of this client.",
            parent=self,
        )
        if ok:
            self.app.db.delete_client(client["id"])
            self.app.refresh_nav_counts()
            self._render_rows()
