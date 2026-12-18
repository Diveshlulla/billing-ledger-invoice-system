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
    PRIMARY,
    TEXT_DARK,
    TEXT_MUTED,
    BigDropdown,
    make_button,
    make_card,
)

COMMON_UNITS = ["Pcs", "Kg", "Box", "Pack", "Ltr", "Mtr", "Grs", "Set", "Hrs"]


class ProductsPage(tb.Frame):
    def __init__(self, parent, app):
        super().__init__(parent)
        self.app = app
        self.search_var = tk.StringVar()

        self.editing_product_id = None
        self.form_visible = False

        self.name_var = tk.StringVar()
        self.unit_var = tk.StringVar()

        self.scroll = None
        self.inner = None
        self.form_card = None
        self.form_title_lbl = None
        self.save_btn = None
        self.name_entry = None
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
            left, text="Products", font=("Segoe UI", 18, "bold"), bg=BG_PAGE, fg=TEXT_DARK
        ).pack(anchor=W)
        tk.Label(
            left,
            text="Manage all saved products",
            font=("Segoe UI", 10),
            bg=BG_PAGE,
            fg=TEXT_MUTED,
        ).pack(anchor=W, pady=(2, 0))

        make_button(
            header,
            "+ Add New Product",
            self._open_add_form,
            variant="primary",
            padx=18,
            pady=9,
        ).pack(side=RIGHT, anchor=CENTER)

        self.form_card = make_card(self.inner, padx=24, pady=20)

        self.form_title_lbl = tk.Label(
            self.form_card,
            text="Add New Product",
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
            grid, text="Product Name *", font=("Segoe UI", 10, "bold"), bg=BG_CARD, fg=TEXT_DARK
        ).grid(row=0, column=0, sticky="w", padx=(0, 14), pady=(0, 4))
        tk.Label(
            grid,
            text="Unit * (Example: Pcs, Kg, Box)",
            font=("Segoe UI", 10, "bold"),
            bg=BG_CARD,
            fg=TEXT_DARK,
        ).grid(row=0, column=1, sticky="w", pady=(0, 4))

        self.name_entry = tb.Entry(grid, textvariable=self.name_var, font=("Segoe UI", 10))
        self.name_entry.grid(row=1, column=0, sticky="ew", padx=(0, 14), ipady=4)

        BigDropdown(
            grid, textvariable=self.unit_var, values=COMMON_UNITS, font_size=10
        ).grid(row=1, column=1, sticky="ew")

        btn_row = tk.Frame(self.form_card, bg=BG_CARD)
        btn_row.pack(fill=X)
        self.save_btn = make_button(
            btn_row, "Save Product", self._save_form, variant="primary", padx=18, pady=8
        )
        self.save_btn.pack(side=LEFT, padx=(0, 10))
        make_button(
            btn_row, "Cancel", self._hide_form, variant="secondary", padx=16, pady=8
        ).pack(side=LEFT)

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

        table_card = make_card(self.inner, padx=0, pady=0)
        table_card.pack(fill=BOTH, expand=YES)

        hdr = tk.Frame(table_card, bg=BG_TABLE_HDR, padx=16, pady=12)
        hdr.pack(fill=X)
        hdr.columnconfigure(0, weight=1)
        hdr.columnconfigure(1, weight=4)
        hdr.columnconfigure(2, weight=2)
        hdr.columnconfigure(3, weight=0)

        for col, text in enumerate(("ID", "Product Name", "Unit", "Actions")):
            tk.Label(
                hdr,
                text=text,
                font=("Segoe UI", 10, "bold"),
                bg=BG_TABLE_HDR,
                fg=PRIMARY,
            ).grid(row=0, column=col, sticky="w" if col < 3 else "e", padx=(0, 10))

        tk.Frame(table_card, bg=BORDER, height=1).pack(fill=X)
        self.rows_holder = tk.Frame(table_card, bg=BG_CARD)
        self.rows_holder.pack(fill=BOTH, expand=YES)

    def _open_add_form(self):
        self.editing_product_id = None
        self.name_var.set("")
        self.unit_var.set("")
        if self.form_title_lbl:
            self.form_title_lbl.configure(text="Add New Product")
        if self.save_btn:
            self.save_btn.configure(text="Save Product")
        self._show_form()

    def _open_edit_form(self, prod):
        self.editing_product_id = int(prod["id"])
        self.name_var.set(prod["name"])
        self.unit_var.set(prod["unit"])
        if self.form_title_lbl:
            self.form_title_lbl.configure(text=f"Edit Product — {prod['name']}")
        if self.save_btn:
            self.save_btn.configure(text="Update Product")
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
        self.editing_product_id = None

    def _save_form(self):
        name = self.name_var.get().strip()
        unit = self.unit_var.get().strip()
        if not name:
            messagebox.showwarning("Required", "Product Name is required.", parent=self)
            return
        if not unit:
            messagebox.showwarning("Required", "Unit is required.", parent=self)
            return

        if self.editing_product_id is not None:
            self.app.db.update_product(self.editing_product_id, name, unit)
        else:
            self.app.db.add_product(name, unit)

        self._hide_form()
        self._render_rows()

    def refresh(self):
        self._render_rows()

    def _render_rows(self):
        if not self.rows_holder:
            return
        for child in self.rows_holder.winfo_children():
            child.destroy()

        products = self.app.db.list_products(search=self.search_var.get())
        if not products:
            tk.Label(
                self.rows_holder,
                text="No products found. Click '+ Add New Product' to create one.",
                font=("Segoe UI", 10),
                bg=BG_CARD,
                fg=TEXT_MUTED,
                pady=28,
            ).pack(anchor=CENTER)
            return

        for idx, prod in enumerate(products):
            if idx > 0:
                tk.Frame(self.rows_holder, bg=BORDER, height=1).pack(fill=X)

            row = tk.Frame(self.rows_holder, bg=BG_CARD, padx=16, pady=11)
            row.pack(fill=X)
            row.columnconfigure(0, weight=1)
            row.columnconfigure(1, weight=4)
            row.columnconfigure(2, weight=2)
            row.columnconfigure(3, weight=0)

            tk.Label(
                row, text=f"#{prod['id']}", font=("Segoe UI", 9), bg=BG_CARD, fg=TEXT_MUTED
            ).grid(row=0, column=0, sticky="w", padx=(0, 10))

            tk.Label(
                row, text=prod["name"], font=("Segoe UI", 10, "bold"), bg=BG_CARD, fg=TEXT_DARK
            ).grid(row=0, column=1, sticky="w", padx=(0, 10))

            tk.Label(
                row, text=prod["unit"], font=("Segoe UI", 10), bg=BG_CARD, fg=TEXT_DARK
            ).grid(row=0, column=2, sticky="w", padx=(0, 10))

            actions = tk.Frame(row, bg=BG_CARD)
            actions.grid(row=0, column=3, sticky="e")

            make_button(
                actions,
                "Edit",
                lambda p=prod: self._open_edit_form(p),
                variant="secondary",
                padx=12,
                pady=5,
                font_size=9,
            ).pack(side=LEFT, padx=(0, 6))

            make_button(
                actions,
                "Delete",
                lambda p=prod: self._delete_product(p),
                variant="danger_outline",
                padx=12,
                pady=5,
                font_size=9,
            ).pack(side=LEFT)

    def _delete_product(self, prod):
        ok = messagebox.askyesno(
            "Delete Product",
            f"Are you sure you want to delete '{prod['name']}'?",
            parent=self,
        )
        if ok:
            self.app.db.delete_product(prod["id"])
            self._render_rows()
