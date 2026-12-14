# AI-Powered Invoice & Payment Reconciliation System (ReconAI)

An intelligent full-stack financial reconciliation platform that automates invoice document OCR extraction, payment ledger ingestion, multi-stage AI-assisted matching, manual discrepancy review, and audit-ready reporting.

---

## Problem Statement

Finance and accounting teams spend significant manual effort extracting line items and totals from PDF/image invoices, cross-referencing bank/ERP payment exports, detecting duplicate submissions, investigating short payments or partial installments, and compiling audit reports. Manual spreadsheet reconciliation is slow, error-prone, and lacks transparent reasoning for exceptions.

## Objectives

- Automate structured data extraction from uploaded **PDF, JPG, and PNG** invoices with human-in-the-loop verification.
- Validate and ingest payment transaction batches from **CSV and Excel (`.xlsx` / `.xls`)** files with clear row-level error diagnostics.
- Execute a transparent, configurable reconciliation engine combining deterministic rules and fuzzy NLP/string similarity (`RapidFuzz`) to classify matches and explain every decision.
- Prevent automatic false positives by routing uncertain matches, duplicates, and discrepancies to **Manual Review & Approval**.
- Provide live analytics, audit history, and downloadable **CSV, Excel, and PDF** reconciliation reports.

---

## Key Features

- **Executive Dashboard:** Live metrics for total invoices, total payments, matched/unmatched/mismatched counts, total invoiced vs. reconciled amounts, reconciliation rate, Recharts visualizations, and recent activity log.
- **Invoice Upload & OCR Verification:** Drag-and-drop PDF/JPG/PNG ingestion, OpenCV image preprocessing (upscaling, denoising, CLAHE contrast enhancement), digital PDF text extraction (`pypdf`), scanned PDF/image OCR (`winocr` on Windows / `pytesseract` when Tesseract is installed), and a side-by-side verification modal to inspect the document or raw OCR text and correct fields before saving.
- **Payment Ledger Ingestion:** Pandas-based CSV/Excel parser supporting flexible header aliases, duplicate transaction protection, and detailed row-level validation warnings.
- **AI-Assisted Reconciliation Engine:**
  - Duplicate invoice detection (by normalized invoice number and `(vendor, amount, date)` signature).
  - Direct invoice reference matching (including multi-installment payment aggregation).
  - Fuzzy vendor name similarity (`RapidFuzz` with legal-suffix normalization).
  - Amount tolerance and partial payment detection (`5%–90%` underpayment vs. overpayment/fee discrepancy).
  - Date window comparison and unreferenced candidate matching routed to manual review.
  - Full step-by-step explanation and recommended review action per record.
- **Reports & Audit History:** Preview and export Summary, Matched, Unmatched, and Mismatch reports in CSV, Excel (`.xlsx`), and PDF formats, plus a filterable Processing History audit log.

---

## Technology Stack

- **Frontend:** React 19, Vite, Tailwind CSS v4, React Router, Axios, Recharts, Lucide Icons, Vitest + React Testing Library
- **Backend:** Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2.0 (SQLite for local dev, PostgreSQL-compatible schema)
- **AI & Data Processing:** OpenCV (`opencv-python-headless`), Pillow, `pypdf`, `pypdfium2`, `winocr` (Windows OCR) / `pytesseract` (optional Tesseract OCR), `RapidFuzz`, Pandas, OpenPyXL, ReportLab
- **Testing:** Pytest, FastAPI `TestClient`, Vitest

---

## Architecture

```text
+--------------------------+        REST / JSON / Multipart        +--------------------------------+
|  React + Vite Frontend   | <-----------------------------------> |        FastAPI Backend         |
|  - Dashboard (Recharts)  |        (Vite /api proxy in dev)       |  - /api/invoices (OCR + CRUD)  |
|  - Invoices + OCR Modal  |                                       |  - /api/payments (CSV/Excel)   |
|  - Payments Ledger       |                                       |  - /api/reconciliation         |
|  - Reconciliation &      |                                       |  - /api/reports (CSV/XLSX/PDF) |
|    Manual Review         |                                       |  - /api/dashboard & /history   |
|  - Reports & History     |                                       +---------------+----------------+
+--------------------------+                                                       |
                                                                                   v
                                                                   +---------------+----------------+
                                                                   |  OCR & AI Processing Layer     |
                                                                   |  - OpenCV + pypdf + pypdfium2  |
                                                                   |  - WinOCR / Tesseract          |
                                                                   |  - RapidFuzz + Rule Engine     |
                                                                   +---------------+----------------+
                                                                                   |
                                                                                   v
                                                                   +---------------+----------------+
                                                                   |  SQLAlchemy ORM                |
                                                                   |  (SQLite / PostgreSQL Ready)   |
                                                                   +--------------------------------+
```

---

## Folder Structure

```text
.
├── .env.example
├── .gitignore
├── README.md
├── backend/
│   ├── requirements.txt
│   ├── app/
│   │   ├── main.py                  # FastAPI entrypoint, lifespan & CORS
│   │   ├── api/                     # REST route modules
│   │   │   ├── dashboard.py
│   │   │   ├── invoices.py
│   │   │   ├── payments.py
│   │   │   ├── reconciliation.py
│   │   │   └── reports.py
│   │   ├── core/
│   │   │   ├── config.py            # Environment settings
│   │   │   └── security.py          # Extension, size, magic-byte & path validation
│   │   ├── db/
│   │   │   └── database.py          # SQLAlchemy engine & session setup
│   │   ├── models/
│   │   │   └── models.py            # Invoice, Payment, ReconciliationResult, ProcessingHistory
│   │   ├── ocr/
│   │   │   └── extractor.py         # OpenCV preprocessing, PDF/OCR & field extraction
│   │   ├── reconciliation/
│   │   │   └── engine.py            # Duplicate, reference, fuzzy & partial matching engine
│   │   ├── reports/
│   │   │   └── generator.py         # CSV, Excel, and PDF report builder
│   │   ├── schemas/
│   │   │   └── schemas.py           # Pydantic request/response schemas
│   │   └── services/
│   │       ├── history_service.py
│   │       ├── payment_service.py
│   │       └── serializers.py
│   ├── tests/
│   │   ├── conftest.py
│   │   └── test_reconciliation_system.py
│   └── uploads/
│       ├── invoices/
│       └── payments/
├── frontend/
│   ├── package.json
│   ├── vite.config.js
│   ├── index.html
│   └── src/
│       ├── App.jsx
│       ├── index.css
│       ├── components/              # Layout, Modals, StatCard, StatusBadge
│       ├── hooks/                   # useAsync
│       ├── pages/                   # Dashboard, Invoices, Payments, Reconciliation, Reports, History
│       ├── services/                # Axios API client
│       └── test/                    # Vitest setup and UI tests
└── sample_data/
    ├── generate_samples.py
    ├── invoices/                    # Synthetic PDF, PNG, and JPG invoices
    └── payments/                    # Synthetic CSV & Excel payment files
```

---

## Installation & Environment Setup

### 1. Environment Variables

Copy `.env.example` to `.env` in the project root (or `backend/.env`) and adjust values as needed:

```powershell
Copy-Item .env.example .env
```

> **Note on OCR Engines:** On Windows, the backend uses built-in Windows Media OCR (`winocr`) plus `pypdf`/`pypdfium2` out of the box—no external API keys or system software installations are required. If you deploy on Linux or prefer Tesseract OCR, install Tesseract on the host and set `OCR_ENGINE=tesseract` and `TESSERACT_CMD` in `.env`.

### 2. Backend Setup

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 3. Frontend Setup

```powershell
cd frontend
npm install
```
*(If PowerShell script execution policy blocks `npm`, use `npm.cmd install`.)*

---

## Running the Application

### Start Backend (FastAPI + Uvicorn)

```powershell
cd backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

- **Swagger UI (API Docs):** `http://127.0.0.1:8000/docs`
- **ReDoc:** `http://127.0.0.1:8000/redoc`
- **Health Check:** `http://127.0.0.1:8000/api/health`

### Start Frontend (Vite + React)

In a separate terminal:

```powershell
cd frontend
npm.cmd run dev
```

- **Web Application URL:** `http://localhost:5173`

---

## Running Tests

### Backend Tests (Pytest + FastAPI TestClient)

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -v
```

### Frontend Tests & Build (Vitest + Vite)

```powershell
cd frontend
npm.cmd test
npm.cmd run build
```

---

## Sample Workflow

1. Optionally regenerate synthetic test files:
   ```powershell
   .\backend\.venv\Scripts\python.exe .\sample_data\generate_samples.py
   ```
2. Open `http://localhost:5173` and navigate to **Invoices**.
3. Upload all synthetic invoices from `sample_data/invoices/` (PDF, PNG, and JPG). Inspect the extracted fields and click **Verify & Save** if adjustments are needed.
4. Navigate to **Payments** and upload `sample_data/payments/sample_payments.csv` (or `.xlsx`). Try `payments_with_validation_errors.csv` to observe row-level validation diagnostics.
5. Navigate to **Reconciliation**, optionally adjust matching thresholds under **Matching Rules**, and click **Run Reconciliation**.
6. Inspect the classifications (`Matched`, `Partially Matched`, `Unmatched`, `Amount Mismatch`, `Vendor Mismatch`, `Duplicate`, `Requires Manual Review`), click **Review** on uncertain matches to approve/reject them, and export CSV/Excel/PDF reports from the **Reports** page.

---

## Screenshots

> Add UI screenshots here once captured from your local deployment:
>
> - `docs/screenshots/dashboard.png` — Executive Dashboard & Charts
> - `docs/screenshots/invoice-ocr-modal.png` — Side-by-Side OCR Verification Modal
> - `docs/screenshots/reconciliation-table.png` — Reconciliation Results & Manual Review

---

## Security Notes

This project implements file extension + magic-byte validation, upload size limits, UUID-prefixed safe file storage with path-traversal guards, Pydantic input validation, ORM-parameterized queries (SQL injection protection), and environment-based configuration. However, **this local development release does not include user authentication/RBAC, TLS termination, malware scanning, or rate limiting** and should undergo a formal security review before production deployment.

---

## Future Enhancements

- Multi-user authentication, role-based access control (RBAC), and SSO.
- Asynchronous background job queue (Celery / ARQ) for high-volume batch OCR.
- Multi-currency live FX conversion rates during cross-currency reconciliation.
- Line-item level OCR extraction and ERP/accounting integrations (QuickBooks, Xero, NetSuite).
- Alembic database migrations for production PostgreSQL deployments.
