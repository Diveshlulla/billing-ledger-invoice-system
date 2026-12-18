# Billing, Ledger & Invoice Management System

A full-stack billing, client ledger, payment tracking, and invoice printing application built with Python, Flask, SQLite, HTML/CSS, and JavaScript. Designed to run locally on Windows as a lightweight desktop web app (via an app-mode Edge/Chrome window) with an optional standalone `.exe` build using PyInstaller.

## Key Features

- **Dashboard Overview**: Live counters for total invoices, 30+ day overdue invoices, clients, products, total billed amount, and pending collections.
- **Invoice Generation & Editing**:
  - Auto-incrementing or custom numeric invoice numbers with duplicate validation.
  - Searchable customer and product dropdowns with keyboard navigation (`ArrowUp` / `ArrowDown` / `Enter`) and unit auto-fill.
  - Dynamic line-item rows with live amount calculation, optional LR No., transport name, and notes.
- **Client Management & FIFO Ledger**:
  - Manage customer profiles (name, business name, phone, address) and view per-client billed, paid, and outstanding balances.
  - Record payments (with optional transaction ID / UTR and notes) that automatically settle oldest unpaid bills first (FIFO), or target a specific invoice.
  - Edit or delete payments with automatic recalculation of invoice statuses (`Paid`, `Partial`, `Unpaid`).
  - Print or download custom date-range **Client Ledger Statements** (including opening balance before the start date and running balance per entry).
  - Bulk-download client invoices for any date range as a `.zip` archive (PDF or HTML).
- **Payments & Overdue Tracking**:
  - Global Payments page with date-wise ordering (latest/oldest first), live search, and quick receive/edit actions.
  - Automatic 30-day overdue highlighting (`row-overdue`) and dedicated **Overdue Invoices** view.
- **2-Up Printable Bills & PDF Export**:
  - Custom 2-up A4 bill layout with `|| ॐ साईं राम ||` header, logo, item breakdown, amount in words (Indian numbering system), `CUT HERE` divider, and signature blocks.
  - Direct PDF generation using headless Microsoft Edge or Chrome (with automatic HTML fallback).
- **Admin, Security & Backups**:
  - App Lock authentication using `PBKDF2-HMAC-SHA256` password/PIN hashing with `hmac.compare_digest`.
  - Configurable company details, currency symbol, and invoice prefix.
  - One-click `.db` database backup/restore and CSV invoice export.

## Tech Stack

- **Backend**: Python, Flask, Werkzeug, SQLite (`sqlite3`)
- **Frontend**: HTML5, Jinja2, CSS3, Vanilla JavaScript
- **Printing / Export**: Headless Chromium PDF generation, `zipfile`, CSV export
- **Desktop Packaging**: `main.py` launcher, PyInstaller (`AnkitaTradersBilling.spec`, `build_exe.bat`), plus legacy Tkinter/ttkbootstrap UI modules in `ui/`
- **Testing**: Python `unittest` + Flask test client

## Project Structure

```text
├── main.py                  # Desktop launcher (starts local Flask server + app window)
├── web_app.py               # Flask routes, session auth, and request handlers
├── database.py              # SQLite schema, migrations, FIFO ledger, and backup/restore
├── printing.py              # 2-up invoice & ledger statement HTML/PDF rendering
├── templates/               # Jinja2 HTML templates
├── static/                  # CSS stylesheet and client-side JS helpers
├── assets/                  # Logos and application icon
├── ui/                      # Tkinter / ttkbootstrap desktop UI components
├── tests/                   # Unit and end-to-end Flask tests
├── requirements.txt         # Python dependencies
├── Start_App.bat            # Windows quick-start script
└── build_exe.bat            # PyInstaller single-file Windows .exe builder
```

## Getting Started

1. **Clone the repository**
   ```powershell
   git clone <your-repo-url>
   cd <repo-folder>
   ```

2. **Install dependencies**
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```

3. **Run the application**
   ```powershell
   python main.py
   ```
   *(Default login credentials: Username `admin`, Password `1234`. You can update or disable App Lock anytime from the **Admin** tab.)*

## Running Tests

```powershell
python -m unittest discover -s tests -t . -v
```

## Building Windows `.exe` (Optional)

Run `build_exe.bat` on Windows to install PyInstaller and bundle the app into `dist\AnkitaTradersBilling.exe`.
