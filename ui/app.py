import tkinter as tk
import ttkbootstrap as tb
from ttkbootstrap.constants import *

from database import Database
from ui.admin_page import AdminPage
from ui.client_ledger_page import ClientLedgerPage
from ui.clients_page import ClientsPage
from ui.generate_invoice_page import GenerateInvoicePage
from ui.home_page import HomePage
from ui.invoices_page import InvoicesPage
from ui.products_page import ProductsPage
from ui.theme import (
    BG_CARD,
    BG_HEADER,
    BG_PAGE,
    BORDER,
    BRAND_COLOR,
    DANGER_TEXT,
    TEXT_DARK,
    TEXT_MUTED,
    load_tk_logo,
    make_button,
    make_card,
    style_button_variant,
)


class LockScreen(tb.Frame):
    def __init__(self, parent, app):
        super().__init__(parent)
        self.app = app
        self.pin_var = tk.StringVar()
        self.error_var = tk.StringVar()
        self.show_pin = False
        self.title_label = None
        self.hint_label = None
        self.pin_entry = None
        self.toggle_btn = None
        self._logo_photo = None
        self._setup_ui()

    def _setup_ui(self):
        bg = tk.Frame(self, bg=BG_PAGE)
        bg.pack(fill=BOTH, expand=YES)

        center = tk.Frame(bg, bg=BG_PAGE)
        center.place(relx=0.5, rely=0.47, anchor=CENTER)

        card = make_card(center, padx=56, pady=42)
        card.pack()

        tk.Frame(card, bg="#527358", height=5).pack(fill=X, pady=(0, 18))

        tk.Label(
            card,
            text="|| ॐ साईं राम ||",
            font=("Nirmala UI", 12, "bold"),
            bg=BG_CARD,
            fg="#002179",
        ).pack(pady=(0, 6))

        self._logo_photo = load_tk_logo(max_height=92)
        self.title_label = tk.Label(
            card,
            text="ANKITA TRADERS",
            font=("Georgia", 26, "bold"),
            bg=BG_CARD,
            fg=BRAND_COLOR,
        )
        if self._logo_photo is not None:
            self.title_label.configure(image=self._logo_photo, text="")
        self.title_label.pack(pady=(0, 14))

        tk.Label(
            card,
            text="Welcome Back — Sign In",
            font=("Segoe UI", 16, "bold"),
            bg=BG_CARD,
            fg=TEXT_DARK,
        ).pack(pady=(0, 6))

        tk.Label(
            card,
            text="Enter your App Lock PIN / Password to open your billing dashboard",
            font=("Segoe UI", 11),
            bg=BG_CARD,
            fg=TEXT_MUTED,
        ).pack(pady=(0, 22))

        tk.Label(
            card,
            text="PIN / Password",
            font=("Segoe UI", 10, "bold"),
            bg=BG_CARD,
            fg=TEXT_DARK,
        ).pack(anchor=W, pady=(0, 6))

        pin_row = tk.Frame(card, bg=BG_CARD)
        pin_row.pack(fill=X, pady=(0, 10))

        self.pin_entry = tb.Entry(
            pin_row,
            textvariable=self.pin_var,
            show="*",
            width=26,
            font=("Segoe UI", 15),
            justify=CENTER,
        )
        self.pin_entry.pack(side=LEFT, fill=X, expand=YES, ipady=8, padx=(0, 8))
        self.pin_entry.bind("<Return>", lambda _e: self._try_unlock())

        self.toggle_btn = make_button(
            pin_row,
            "Show",
            self._toggle_pin,
            variant="secondary",
            padx=14,
            pady=10,
            font_size=10,
        )
        self.toggle_btn.pack(side=RIGHT)

        tk.Label(
            card,
            textvariable=self.error_var,
            bg=BG_CARD,
            fg=DANGER_TEXT,
            font=("Segoe UI", 10, "bold"),
        ).pack(pady=(4, 12))

        make_button(
            card,
            "Unlock & Open App",
            self._try_unlock,
            variant="primary",
            padx=48,
            pady=12,
            font_size=12,
        ).pack(fill=X, pady=(0, 16))

        self.hint_label = tk.Label(
            card,
            text="",
            bg=BG_CARD,
            fg=TEXT_MUTED,
            font=("Segoe UI", 10),
        )
        self.hint_label.pack()

    def _toggle_pin(self):
        self.show_pin = not self.show_pin
        if self.pin_entry:
            self.pin_entry.configure(show="" if self.show_pin else "*")
        if self.toggle_btn:
            self.toggle_btn.configure(text="Hide" if self.show_pin else "Show")

    def prepare(self):
        self.pin_var.set("")
        self.error_var.set("")
        self.show_pin = False
        if self.pin_entry:
            self.pin_entry.configure(show="*")
        if self.toggle_btn:
            self.toggle_btn.configure(text="Show")
        company = self.app.db.get_setting("company_name", "ANKITA TRADERS") or "ANKITA TRADERS"
        if self.title_label:
            if self._logo_photo is not None and company.strip().upper() == "ANKITA TRADERS":
                self.title_label.configure(image=self._logo_photo, text="")
            else:
                self.title_label.configure(image="", text=company.upper())
        if self.hint_label:
            if self.app.db.is_using_default_pin():
                self.hint_label.configure(
                    text="Default PIN: 1234 (you can change or disable it in Admin Panel)"
                )
            else:
                self.hint_label.configure(text="")
        if self.pin_entry:
            self.pin_entry.focus_set()

    def _try_unlock(self):
        pin = self.pin_var.get()
        if self.app.db.verify_pin(pin):
            self.pin_var.set("")
            self.error_var.set("")
            self.app.unlock_app()
        else:
            self.error_var.set("Incorrect PIN / Password. Please try again.")
            self.pin_var.set("")
            if self.pin_entry:
                self.pin_entry.focus_set()


class InvoiceApp(tb.Window):
    def __init__(self, db=None):
        super().__init__(themename="litera")
        self.db = db or Database()

        self.title("ANKITA TRADERS — Invoice Manager")
        self.geometry("1220x780")
        self.minsize(980, 640)
        self.configure(bg=BG_PAGE)

        self.style.configure("TCombobox", arrowsize=24, padding=6)
        self.style.configure("TFrame", background=BG_PAGE)
        self.option_add("*TCombobox*Listbox.font", ("Segoe UI", 11))

        self.main_shell = tk.Frame(self, bg=BG_PAGE)
        self.lock_screen = LockScreen(self, self)

        self.header_title_lbl = None
        self.back_btn = None
        self.logout_btn = None
        self.nav_buttons = {}
        self.content_area = None
        self.pages = {}

        self.current_page = None
        self.nav_history = []

        self._setup_shell()

        if self.db.is_app_lock_enabled():
            self.lock_app()
        else:
            self.unlock_app()

    def _setup_shell(self):
        topbar = tk.Frame(self.main_shell, bg=BG_HEADER, padx=28, pady=14)
        topbar.pack(fill=X)
        topbar.columnconfigure(0, weight=1)
        topbar.columnconfigure(1, weight=2)
        topbar.columnconfigure(2, weight=1)

        left_box = tk.Frame(topbar, bg=BG_HEADER)
        left_box.grid(row=0, column=0, sticky="w")
        self.back_btn = make_button(
            left_box,
            "← Back",
            self.go_back,
            variant="secondary",
            padx=14,
            pady=6,
            font_size=9,
        )
        self.back_btn.pack(side=LEFT)

        center_box = tk.Frame(topbar, bg=BG_HEADER)
        center_box.grid(row=0, column=1, sticky="nsew")
        tk.Label(
            center_box,
            text="|| ॐ साईं राम ||",
            font=("Nirmala UI", 9, "bold"),
            bg=BG_HEADER,
            fg="#002179",
        ).pack(anchor=CENTER)
        self.header_title_lbl = tk.Label(
            center_box,
            text="ANKITA TRADERS",
            font=("Georgia", 20, "bold"),
            bg=BG_HEADER,
            fg=BRAND_COLOR,
        )
        self.header_title_lbl.pack(anchor=CENTER)

        right_box = tk.Frame(topbar, bg=BG_HEADER)
        right_box.grid(row=0, column=2, sticky="e")
        admin_btn = make_button(
            right_box,
            "Admin",
            lambda: self.show_page("admin"),
            variant="secondary",
            padx=14,
            pady=6,
            font_size=9,
        )
        admin_btn.pack(side=LEFT, padx=(0, 8))
        self.nav_buttons["admin"] = admin_btn

        self.logout_btn = make_button(
            right_box,
            "Logout",
            self.lock_app,
            variant="danger_outline",
            padx=16,
            pady=6,
            font_size=9,
        )
        self.logout_btn.pack(side=LEFT)

        tk.Frame(self.main_shell, bg=BORDER, height=1).pack(fill=X)

        tab_bar = tk.Frame(self.main_shell, bg=BG_PAGE, padx=28, pady=14)
        tab_bar.pack(fill=X)

        tabs = [
            ("home", "Home", lambda: self.show_page("home"), "secondary"),
            ("clients", "Clients", lambda: self.show_page("clients"), "secondary"),
            ("generate", "Generate Invoice", lambda: self.open_generate_invoice(), "secondary"),
            ("products", "Products", lambda: self.show_page("products"), "secondary"),
            ("invoices", "Invoices", lambda: self.show_page("invoices"), "secondary"),
            ("overdue", "Overdue Invoices  0", lambda: self.show_page("overdue"), "danger_outline"),
        ]
        for key, label, cmd, variant in tabs:
            btn = make_button(
                tab_bar,
                label,
                cmd,
                variant=variant,
                padx=16,
                pady=8,
                font_size=10,
            )
            btn.pack(side=LEFT, padx=(0, 10))
            self.nav_buttons[key] = btn

        self.content_area = tk.Frame(self.main_shell, bg=BG_PAGE)
        self.content_area.pack(fill=BOTH, expand=YES)

        self.pages["home"] = HomePage(self.content_area, self)
        self.pages["clients"] = ClientsPage(self.content_area, self)
        self.pages["client_ledger"] = ClientLedgerPage(self.content_area, self)
        self.pages["generate"] = GenerateInvoicePage(self.content_area, self)
        self.pages["products"] = ProductsPage(self.content_area, self)
        self.pages["invoices"] = InvoicesPage(self.content_area, self, unpaid_only_mode=False)
        self.pages["overdue"] = InvoicesPage(self.content_area, self, unpaid_only_mode=True)
        self.pages["admin"] = AdminPage(self.content_area, self)

        self.refresh_header_title()
        self.refresh_nav_counts()
        self.update_lock_button_state()

    def refresh_header_title(self):
        company = self.db.get_setting("company_name", "ANKITA TRADERS") or "ANKITA TRADERS"
        self.title(f"{company} — Invoice Manager")
        if self.header_title_lbl:
            self.header_title_lbl.configure(text=company.upper())

    def refresh_nav_counts(self):
        overdue = self.db.get_overdue_count()
        overdue_btn = self.nav_buttons.get("overdue")
        if overdue_btn:
            overdue_btn.configure(text=f"Overdue Invoices  {overdue}")

    def update_lock_button_state(self):
        if not self.logout_btn:
            return
        if self.db.is_app_lock_enabled():
            self.logout_btn.configure(text="Logout")
        else:
            self.logout_btn.configure(text="Lock & Logout")

    def _update_back_button(self):
        if not self.back_btn:
            return
        has_prev = bool(self.nav_history) or (self.current_page not in (None, "home"))
        self.back_btn.configure(state=NORMAL if has_prev else DISABLED)

    def lock_app(self):
        if not self.db.is_app_lock_enabled():
            self.db.set_app_lock_enabled(True)
            self.update_lock_button_state()
        self.main_shell.pack_forget()
        self.lock_screen.pack(fill=BOTH, expand=YES)
        self.lock_screen.prepare()

    def unlock_app(self):
        self.lock_screen.pack_forget()
        self.main_shell.pack(fill=BOTH, expand=YES)
        self.refresh_header_title()
        self.refresh_nav_counts()
        self.update_lock_button_state()
        self.nav_history.clear()
        self.current_page = None
        self.show_page("home", record_history=False)

    def go_back(self):
        if self.nav_history:
            prev = self.nav_history.pop()
            self.show_page(prev, record_history=False)
        elif self.current_page != "home":
            self.show_page("home", record_history=False)

    def show_page(self, page_key, record_history=True):
        if record_history and self.current_page and self.current_page != page_key:
            self.nav_history.append(self.current_page)

        for page in self.pages.values():
            page.pack_forget()

        for key, btn in self.nav_buttons.items():
            if key == "overdue":
                style_button_variant(btn, "danger" if page_key == "overdue" else "danger_outline")
            elif key == "admin":
                style_button_variant(btn, "primary" if page_key == "admin" else "secondary")
            else:
                active = key == page_key or (key == "clients" and page_key == "client_ledger")
                style_button_variant(btn, "primary" if active else "secondary")

        self.current_page = page_key
        self._update_back_button()
        self.refresh_nav_counts()

        target = self.pages[page_key]
        if hasattr(target, "refresh"):
            target.refresh()
        target.pack(fill=BOTH, expand=YES)

    def open_generate_invoice(self, invoice_id=None, prefill_client_name=None):
        gen_page = self.pages["generate"]
        if invoice_id is None:
            gen_page.reset_for_new(prefill_client_name=prefill_client_name)
        else:
            gen_page.load_invoice_for_edit(invoice_id)
        self.show_page("generate")

    def open_client_invoices(self, client_id, client_name):
        inv_page = self.pages["invoices"]
        inv_page.set_client_filter(client_id, client_name)
        self.show_page("invoices")

    def open_client_ledger(self, client_id):
        ledger_page = self.pages["client_ledger"]
        ledger_page.set_client(client_id)
        self.show_page("client_ledger")
