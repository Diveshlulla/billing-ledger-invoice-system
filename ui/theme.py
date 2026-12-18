import tkinter as tk
from datetime import date, datetime
from tkinter import filedialog, messagebox

from PIL import Image, ImageTk

from printing import get_asset_path, save_invoice_to_path

# App colors
BG_PAGE = "#f6f7f3"
BG_HEADER = "#ffffff"
BG_CARD = "#ffffff"
BG_INPUT = "#ffffff"
BG_TABLE_HDR = "#f0f4ee"
BG_ROW_ALT = "#fafbf9"

PRIMARY = "#527358"
PRIMARY_HOVER = "#436149"
PRIMARY_LIGHT = "#eef3ec"

BRAND_COLOR = "#465f4a"
TEXT_DARK = "#1f2937"
TEXT_MUTED = "#6b7280"
BORDER = "#dce1d8"

DANGER_BG = "#fdf2f2"
DANGER_BORDER = "#f2c2c2"
DANGER_TEXT = "#c53030"
DANGER_SOLID = "#dc2626"

SUCCESS_BG = "#ecfdf3"
SUCCESS_BORDER = "#bbf7d0"
SUCCESS_TEXT = "#166534"

WARN_BG = "#fffbeb"
WARN_BORDER = "#fde68a"
WARN_TEXT = "#92400e"

BUTTON_THEMES = {
    "primary": (PRIMARY, "#ffffff", PRIMARY, PRIMARY_HOVER, "#ffffff"),
    "secondary": ("#ffffff", TEXT_DARK, BORDER, "#f3f5f1", TEXT_DARK),
    "danger_outline": (DANGER_BG, DANGER_TEXT, DANGER_BORDER, "#fbe6e6", DANGER_TEXT),
    "danger": (DANGER_SOLID, "#ffffff", DANGER_SOLID, "#b91c1c", "#ffffff"),
    "success": ("#15803d", "#ffffff", "#15803d", "#166534", "#ffffff"),
    "success_outline": (SUCCESS_BG, SUCCESS_TEXT, SUCCESS_BORDER, "#dcfce7", SUCCESS_TEXT),
    "info_outline": ("#eff6ff", "#1d4ed8", "#bfdbfe", "#dbeafe", "#1d4ed8"),
}


def make_button(
    parent,
    text,
    command,
    variant="secondary",
    padx=16,
    pady=8,
    font_size=10,
    bold=True,
):
    weight = "bold" if bold else "normal"
    btn = tk.Button(
        parent,
        text=text,
        command=command,
        relief="flat",
        bd=0,
        highlightthickness=1,
        highlightcolor=PRIMARY,
        padx=padx,
        pady=pady,
        font=("Segoe UI", font_size, weight),
        cursor="hand2",
    )
    style_button_variant(btn, variant)

    def on_hover_in(_e):
        if str(btn.cget("state")) != "disabled":
            _, _, _, hover_bg, hover_fg = btn._style_colors
            btn.configure(bg=hover_bg, fg=hover_fg)

    def on_hover_out(_e):
        if str(btn.cget("state")) != "disabled":
            bg, fg, _, _, _ = btn._style_colors
            btn.configure(bg=bg, fg=fg)

    btn.bind("<Enter>", on_hover_in)
    btn.bind("<Leave>", on_hover_out)
    return btn


def style_button_variant(btn, variant):
    colors = BUTTON_THEMES.get(variant, BUTTON_THEMES["secondary"])
    bg, fg, border_col, hover_bg, hover_fg = colors
    btn.configure(
        bg=bg,
        fg=fg,
        activebackground=hover_bg,
        activeforeground=hover_fg,
        highlightbackground=border_col,
    )
    btn._style_colors = colors


def make_card(parent, padx=20, pady=18, border_color=BORDER):
    return tk.Frame(
        parent,
        bg=BG_CARD,
        highlightthickness=1,
        highlightbackground=border_color,
        padx=padx,
        pady=pady,
    )


def days_ago_label(date_str):
    try:
        d = datetime.strptime(date_str.strip(), "%Y-%m-%d").date()
    except ValueError:
        return date_str
    diff = (date.today() - d).days
    if diff == 0:
        return "Today"
    if diff == 1:
        return "1 day ago"
    if diff > 1:
        return f"{diff} days ago"
    if diff == -1:
        return "Tomorrow"
    return f"In {-diff} days"


def load_tk_logo(max_height=72):
    logo_path = get_asset_path("ankita_logo.png")
    if not logo_path.exists():
        return None
    img = Image.open(logo_path)
    w, h = img.size
    if h > 0 and h != max_height:
        scaled_w = max(1, int(round(w * (max_height / h))))
        img = img.resize((scaled_w, max_height), Image.Resampling.LANCZOS)
    return ImageTk.PhotoImage(img)


def prompt_save_invoice_to_device(parent, invoice, settings):
    safe_no = "".join(
        ch if ch.isalnum() or ch in ("-", "_") else "_"
        for ch in str(invoice.get("invoice_no", "invoice"))
    )
    dest = filedialog.asksaveasfilename(
        parent=parent,
        title=f"Save Invoice {invoice['invoice_no']} to PC",
        initialfile=f"{safe_no}.pdf",
        defaultextension=".pdf",
        filetypes=[
            ("PDF Document (*.pdf)", "*.pdf"),
            ("Printable HTML Bill (*.html)", "*.html"),
        ],
    )
    if not dest:
        return
    try:
        saved_path = save_invoice_to_path(invoice, settings, dest)
        messagebox.showinfo(
            "Saved to PC",
            f"Invoice {invoice['invoice_no']} saved successfully to:\n{saved_path}",
            parent=parent,
        )
    except Exception as err:
        messagebox.showerror("Save Error", f"Could not save invoice:\n{err}", parent=parent)


class BigDropdown(tk.Frame):
    """Custom dropdown input with a larger arrow button and popup search list."""

    def __init__(
        self,
        parent,
        textvariable,
        values=None,
        readonly=False,
        on_select=None,
        width=24,
        font_size=10,
    ):
        super().__init__(
            parent,
            bg=BG_INPUT,
            highlightthickness=1,
            highlightbackground=BORDER,
            highlightcolor=PRIMARY,
        )
        self.textvariable = textvariable
        self._values = list(values or [])
        self.readonly = readonly
        self.on_select = on_select
        self._popup = None

        self.columnconfigure(0, weight=1)
        self.columnconfigure(1, weight=0)

        self.entry = tk.Entry(
            self,
            textvariable=self.textvariable,
            font=("Segoe UI", font_size),
            bg=BG_INPUT,
            fg=TEXT_DARK,
            relief="flat",
            bd=0,
            width=width,
            readonlybackground=BG_INPUT,
            state="readonly" if readonly else "normal",
        )
        self.entry.grid(row=0, column=0, sticky="ew", padx=(10, 4), pady=6)

        self.arrow_btn = tk.Button(
            self,
            text=" ▼ ",
            command=self.toggle_popup,
            relief="flat",
            bd=0,
            font=("Segoe UI", 12, "bold"),
            padx=8,
            pady=2,
            cursor="hand2",
            bg=PRIMARY_LIGHT,
            fg=PRIMARY,
            activebackground=PRIMARY,
            activeforeground="#ffffff",
        )
        self.arrow_btn.grid(row=0, column=1, sticky="ns")

        if readonly:
            self.entry.bind("<Button-1>", lambda _e: self.toggle_popup())
        self.entry.bind("<Down>", lambda _e: self.open_popup())
        self.entry.bind("<Escape>", lambda _e: self.close_popup())

    def set_values(self, values):
        self._values = list(values)

    def configure(self, cnf=None, **kw):
        if "values" in kw:
            self._values = list(kw.pop("values"))
        if kw or cnf:
            return super().configure(cnf, **kw)
        return None

    config = configure

    def toggle_popup(self):
        if self._popup is not None and self._popup.winfo_exists():
            self.close_popup()
        else:
            self.open_popup()

    def open_popup(self):
        self.close_popup()
        items = list(self._values)
        if not self.readonly:
            typed = self.textvariable.get().strip().lower()
            if typed and typed not in [v.lower() for v in items]:
                matched = [v for v in items if typed in v.lower()]
                if matched:
                    items = matched

        has_items = bool(items)
        if not items:
            items = ["(No items saved yet)"]

        self.update_idletasks()
        x = self.winfo_rootx()
        y = self.winfo_rooty() + self.winfo_height() + 2
        w = max(self.winfo_width(), 220)
        visible_rows = min(len(items), 8)

        popup = tk.Toplevel(self)
        popup.wm_overrideredirect(True)
        popup.wm_geometry(f"{w}x{visible_rows * 30 + 8}+{x}+{y}")
        popup.configure(bg=BORDER)

        inner = tk.Frame(popup, bg=BG_CARD, padx=2, pady=2)
        inner.pack(fill="both", expand=True, padx=1, pady=1)

        lb = tk.Listbox(
            inner,
            font=("Segoe UI", 11),
            bg=BG_CARD,
            fg=TEXT_DARK,
            selectbackground=PRIMARY,
            selectforeground="#ffffff",
            relief="flat",
            bd=0,
            activestyle="none",
            height=visible_rows,
        )
        sb = tk.Scrollbar(inner, orient="vertical", command=lb.yview)
        lb.configure(yscrollcommand=sb.set)
        lb.pack(side="left", fill="both", expand=True)
        if len(items) > 8:
            sb.pack(side="right", fill="y")

        for item in items:
            lb.insert("end", item)

        def pick_item(_event=None):
            if not has_items:
                self.close_popup()
                return
            sel = lb.curselection()
            if sel:
                self.textvariable.set(lb.get(sel[0]))
                self.close_popup()
                if self.on_select:
                    self.on_select()

        lb.bind("<ButtonRelease-1>", pick_item)
        lb.bind("<Return>", pick_item)
        lb.bind("<Escape>", lambda _e: self.close_popup())
        popup.bind("<FocusOut>", lambda _e: self.after(120, self._close_if_unfocused))

        self._popup = popup
        lb.focus_set()

    def _close_if_unfocused(self):
        if self._popup is None or not self._popup.winfo_exists():
            return
        focused = self.focus_get()
        if focused is None:
            self.close_popup()
            return
        try:
            if focused.winfo_toplevel() != self._popup:
                self.close_popup()
        except Exception:
            self.close_popup()

    def close_popup(self):
        if self._popup is not None:
            try:
                if self._popup.winfo_exists():
                    self._popup.destroy()
            except Exception:
                pass
            self._popup = None
