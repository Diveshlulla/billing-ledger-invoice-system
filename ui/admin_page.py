import tkinter as tk
from datetime import date
from tkinter import filedialog, messagebox
import ttkbootstrap as tb
from ttkbootstrap.constants import *
from ttkbootstrap.scrolled import ScrolledFrame

from ui.theme import (
    BG_CARD,
    BG_PAGE,
    TEXT_DARK,
    TEXT_MUTED,
    make_button,
    make_card,
)


class AdminPage(tb.Frame):
    def __init__(self, parent, app):
        super().__init__(parent)
        self.app = app

        self.lock_enabled_var = tk.BooleanVar()
        self.current_pin_var = tk.StringVar()
        self.new_pin_var = tk.StringVar()
        self.confirm_pin_var = tk.StringVar()

        self.company_name_var = tk.StringVar()
        self.company_phone_var = tk.StringVar()
        self.company_address_var = tk.StringVar()
        self.currency_var = tk.StringVar()
        self.prefix_var = tk.StringVar()

        self._setup_ui()

    def _setup_ui(self):
        outer = tk.Frame(self, bg=BG_PAGE)
        outer.pack(fill=BOTH, expand=YES)

        scroll = ScrolledFrame(outer, autohide=True)
        scroll.pack(fill=BOTH, expand=YES)

        inner = tk.Frame(scroll, bg=BG_PAGE, padx=28, pady=22)
        inner.pack(fill=BOTH, expand=YES)

        header = tk.Frame(inner, bg=BG_PAGE)
        header.pack(fill=X, pady=(0, 16))
        left = tk.Frame(header, bg=BG_PAGE)
        left.pack(side=LEFT)
        tk.Label(
            left, text="Admin Panel", font=("Segoe UI", 18, "bold"), bg=BG_PAGE, fg=TEXT_DARK
        ).pack(anchor=W)
        tk.Label(
            left,
            text="Manage App Lock PIN, business details, and local database backup",
            font=("Segoe UI", 10),
            bg=BG_PAGE,
            fg=TEXT_MUTED,
        ).pack(anchor=W, pady=(2, 0))

        make_button(
            header,
            "Lock App Now",
            self.app.lock_app,
            variant="danger_outline",
            padx=16,
            pady=9,
        ).pack(side=RIGHT, anchor=CENTER)

        # App lock settings
        lock_card = make_card(inner, padx=22, pady=18)
        lock_card.pack(fill=X, pady=(0, 16))

        tk.Label(
            lock_card,
            text="App Lock & Security",
            font=("Segoe UI", 12, "bold"),
            bg=BG_CARD,
            fg=TEXT_DARK,
        ).pack(anchor=W, pady=(0, 10))

        toggle_row = tk.Frame(lock_card, bg=BG_CARD)
        toggle_row.pack(fill=X, pady=(0, 14))
        tb.Checkbutton(
            toggle_row,
            text="Enable App Lock on startup",
            variable=self.lock_enabled_var,
            bootstyle="success-round-toggle",
            command=self._toggle_lock,
        ).pack(side=LEFT)
        tk.Label(
            toggle_row,
            text="(Default PIN is 1234 until changed)",
            font=("Segoe UI", 9),
            bg=BG_CARD,
            fg=TEXT_MUTED,
        ).pack(side=LEFT, padx=(12, 0))

        tk.Label(
            lock_card,
            text="Change App Lock PIN / Password",
            font=("Segoe UI", 10, "bold"),
            bg=BG_CARD,
            fg=TEXT_DARK,
        ).pack(anchor=W, pady=(4, 10))

        pin_grid = tk.Frame(lock_card, bg=BG_CARD)
        pin_grid.pack(fill=X, pady=(0, 14))
        pin_grid.columnconfigure(1, weight=1)

        pin_fields = [
            ("Current PIN / Password:", self.current_pin_var),
            ("New PIN / Password:", self.new_pin_var),
            ("Confirm New PIN:", self.confirm_pin_var),
        ]
        for r, (lbl, var) in enumerate(pin_fields):
            tk.Label(pin_grid, text=lbl, font=("Segoe UI", 10), bg=BG_CARD, fg=TEXT_DARK).grid(
                row=r, column=0, sticky="w", pady=5, padx=(0, 14)
            )
            tb.Entry(pin_grid, textvariable=var, show="*", width=30, font=("Segoe UI", 10)).grid(
                row=r, column=1, sticky="w", pady=5, ipady=3
            )

        make_button(
            lock_card,
            "Update PIN / Password",
            self._save_new_pin,
            variant="primary",
            padx=18,
            pady=8,
        ).pack(anchor=W)

        # Business settings
        biz_card = make_card(inner, padx=22, pady=18)
        biz_card.pack(fill=X, pady=(0, 16))

        tk.Label(
            biz_card,
            text="Business & Invoice Settings",
            font=("Segoe UI", 12, "bold"),
            bg=BG_CARD,
            fg=TEXT_DARK,
        ).pack(anchor=W, pady=(0, 12))

        biz_grid = tk.Frame(biz_card, bg=BG_CARD)
        biz_grid.pack(fill=X, pady=(0, 14))
        biz_grid.columnconfigure(1, weight=1)

        fields = [
            ("Business / Company Name:", self.company_name_var),
            ("Business Phone / Contact:", self.company_phone_var),
            ("Business Address:", self.company_address_var),
            ("Currency Symbol (e.g. ₹, $):", self.currency_var),
            ("Invoice Prefix (e.g. INV-):", self.prefix_var),
        ]
        for idx, (label, var) in enumerate(fields):
            tk.Label(biz_grid, text=label, font=("Segoe UI", 10), bg=BG_CARD, fg=TEXT_DARK).grid(
                row=idx, column=0, sticky="w", pady=6, padx=(0, 14)
            )
            tb.Entry(biz_grid, textvariable=var, width=44, font=("Segoe UI", 10)).grid(
                row=idx, column=1, sticky="ew", pady=6, ipady=3
            )

        make_button(
            biz_card,
            "Save Business Settings",
            self._save_business,
            variant="primary",
            padx=18,
            pady=8,
        ).pack(anchor=W)

        # Backup & restore
        db_card = make_card(inner, padx=22, pady=18)
        db_card.pack(fill=X)

        tk.Label(
            db_card,
            text="Backup & Restore (Transfer to a New PC)",
            font=("Segoe UI", 12, "bold"),
            bg=BG_CARD,
            fg=TEXT_DARK,
        ).pack(anchor=W, pady=(0, 6))
        tk.Label(
            db_card,
            text=(
                "1. Click 'Save Backup File (.db)' and store it in Google Drive, Email, or a Pen Drive.\n"
                "2. If you switch to a new PC, open this app -> Admin -> 'Restore Backup (.db)' -> pick that file to bring all data back."
            ),
            font=("Segoe UI", 9),
            bg=BG_CARD,
            fg=TEXT_DARK,
            justify=LEFT,
        ).pack(anchor=W, pady=(0, 6))
        tk.Label(
            db_card,
            text=f"Current Data File: {self.app.db.db_path}",
            font=("Segoe UI", 8),
            bg=BG_CARD,
            fg=TEXT_MUTED,
        ).pack(anchor=W, pady=(0, 12))

        db_btns = tk.Frame(db_card, bg=BG_CARD)
        db_btns.pack(fill=X)

        make_button(
            db_btns,
            "Save Backup File (.db)...",
            self._backup_db,
            variant="primary",
            padx=16,
            pady=8,
        ).pack(side=LEFT, padx=(0, 10))

        make_button(
            db_btns,
            "Restore Backup (.db)...",
            self._restore_db,
            variant="secondary",
            padx=16,
            pady=8,
        ).pack(side=LEFT, padx=(0, 10))

        make_button(
            db_btns,
            "Export Invoices (Excel / CSV)...",
            self._export_csv,
            variant="secondary",
            padx=16,
            pady=8,
        ).pack(side=LEFT)

    def refresh(self):
        settings = self.app.db.get_all_settings()
        self.lock_enabled_var.set(settings.get("app_lock_enabled", "1") == "1")
        self.company_name_var.set(settings.get("company_name", "ANKITA TRADERS"))
        self.company_phone_var.set(settings.get("company_phone", ""))
        self.company_address_var.set(settings.get("company_address", ""))
        self.currency_var.set(settings.get("currency", "₹"))
        self.prefix_var.set(settings.get("invoice_prefix", "INV-"))
        self.app.update_lock_button_state()

    def _toggle_lock(self):
        enabled = self.lock_enabled_var.get()
        self.app.db.set_app_lock_enabled(enabled)
        self.app.update_lock_button_state()
        status = "enabled" if enabled else "disabled"
        messagebox.showinfo("App Lock", f"App Lock has been {status}.", parent=self)

    def _save_new_pin(self):
        current = self.current_pin_var.get()
        new_pin = self.new_pin_var.get().strip()
        confirm = self.confirm_pin_var.get().strip()

        if not self.app.db.verify_pin(current):
            messagebox.showerror("Invalid PIN", "Current PIN / Password is incorrect.", parent=self)
            return
        if not new_pin:
            messagebox.showwarning("Invalid PIN", "New PIN / Password cannot be empty.", parent=self)
            return
        if new_pin != confirm:
            messagebox.showwarning("Mismatch", "New PIN and confirmation do not match.", parent=self)
            return

        self.app.db.change_pin(new_pin)
        self.current_pin_var.set("")
        self.new_pin_var.set("")
        self.confirm_pin_var.set("")
        messagebox.showinfo("Updated", "App Lock PIN / Password updated successfully.", parent=self)

    def _save_business(self):
        self.app.db.set_setting(
            "company_name", self.company_name_var.get().strip() or "ANKITA TRADERS"
        )
        self.app.db.set_setting("company_phone", self.company_phone_var.get().strip())
        self.app.db.set_setting("company_address", self.company_address_var.get().strip())
        self.app.db.set_setting("currency", self.currency_var.get().strip() or "₹")
        self.app.db.set_setting("invoice_prefix", self.prefix_var.get().strip() or "INV-")
        self.app.refresh_header_title()
        messagebox.showinfo("Saved", "Business and invoice settings saved.", parent=self)

    def _backup_db(self):
        default_name = f"invoice_backup_{date.today().strftime('%Y%m%d')}.db"
        dest = filedialog.asksaveasfilename(
            parent=self,
            title="Save Database Backup",
            initialfile=default_name,
            defaultextension=".db",
            filetypes=[("SQLite Database", "*.db"), ("All Files", "*.*")],
        )
        if not dest:
            return
        try:
            saved_path = self.app.db.backup_database(dest)
            messagebox.showinfo(
                "Backup Complete",
                f"Database backed up to:\n{saved_path}",
                parent=self,
            )
        except Exception as err:
            messagebox.showerror("Backup Error", f"Backup failed:\n{err}", parent=self)

    def _restore_db(self):
        src = filedialog.askopenfilename(
            parent=self,
            title="Select Backup File (.db) to Restore",
            filetypes=[("SQLite Database Backup", "*.db"), ("All Files", "*.*")],
        )
        if not src:
            return
        ok = messagebox.askyesno(
            "Confirm Restore Backup",
            "Restoring from this backup file will replace the current data on this PC.\n\n"
            "Do you want to continue?",
            parent=self,
        )
        if not ok:
            return
        try:
            self.app.db.restore_database(src)
            self.app.refresh_header_title()
            self.app.refresh_nav_counts()
            self.refresh()
            messagebox.showinfo(
                "Restore Complete",
                "All clients, products, invoices, payments, and settings have been restored!",
                parent=self,
            )
        except Exception as err:
            messagebox.showerror("Restore Error", f"Could not restore backup:\n{err}", parent=self)

    def _export_csv(self):
        default_name = f"invoices_export_{date.today().strftime('%Y%m%d')}.csv"
        dest = filedialog.asksaveasfilename(
            parent=self,
            title="Export All Invoices to CSV",
            initialfile=default_name,
            defaultextension=".csv",
            filetypes=[("CSV Spreadsheet", "*.csv"), ("All Files", "*.*")],
        )
        if not dest:
            return
        try:
            saved_path = self.app.db.export_invoices_csv(dest)
            messagebox.showinfo(
                "Export Complete",
                f"All invoices exported to:\n{saved_path}",
                parent=self,
            )
        except Exception as err:
            messagebox.showerror("Export Error", f"Export failed:\n{err}", parent=self)
