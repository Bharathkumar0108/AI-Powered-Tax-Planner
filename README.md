# Tax Saving Assistant

![Python](https://img.shields.io/badge/Python-3.14.5-0b1f3a?logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-3.1.3-0ea5e9?logo=flask&logoColor=white)
![SQLAlchemy](https://img.shields.io/badge/SQLAlchemy-2.0.52-1b3f73)
![SQLite](https://img.shields.io/badge/Database-SQLite-0284c7?logo=sqlite&logoColor=white)
![ReportLab](https://img.shields.io/badge/PDF-ReportLab_5.1.3-0b1f3a)
![Tests](https://img.shields.io/badge/Pytest-97_passed-10b981)
![AI](https://img.shields.io/badge/AI-Local_Ollama_(Optional)-38bdf8)

**AI-Powered Tax Planning and Optimisation System** for Indian individual taxpayers (**FY 2025–26 / AY 2026–27**).

A full-stack Flask web application combining **100% deterministic Python tax calculations** (`decimal.Decimal`), comprehensive deduction management and optimisation, interactive analytics charts, ReportLab PDF export, and a **free-first, privacy-preserving local AI assistant** (Ollama + lightweight local RAG).

> **Status:** Phases 1–11 implemented and locally verified (`97 passed, 1 warning`). **Not yet deployed externally.**

## Repository Description

> *Full-stack Indian Income Tax Planning & Optimisation web app (FY 2025–26 / AY 2026–27) built with Python 3.14, Flask, SQLAlchemy, Chart.js, ReportLab, and optional local Ollama RAG. Deterministic calculations, Old vs New regime comparison, deduction optimiser, PDF reports, and hardened security.*

## Features

- **Secure Authentication & Isolation:** Registration, login, Remember Me, CSRF-protected `POST` logout, profile management, salted Werkzeug hashing, rate limiting, and strict `403` ownership checks.
- **Taxpayer & Income Management:** 5-section responsive wizard capturing personal details, employment type, separate salary components, ordinary income, and separate capital gains (no Aadhaar, PAN, or bank account numbers collected).
- **Deterministic Tax Engine (`FY 2025–26`):** Independent Old and New Regime (`Section 115BAC`) calculations, age-based Old Regime limits (`<60`, `60–79`, `80+`, CBDT Circular 28/2016), standard deduction (`₹75K`/`₹50K`), Section 87A rebate, marginal relief (`₹12L` New Regime + surcharge thresholds), 4% cess, and Sections 288A/288B rounding.
- **Deduction Management & Optimiser:** Sections `80C`/`80CCE`, `80D` (preventive check-up & non-cash rules), `80CCD(1)/(1B)/(2)`, `24(b)`/`24(a)` house property, `80E`, `80G`, `80TTA`/`80TTB`, `80U`, `80DD`, and `10(13A)` HRA least-of-three exemption, plus deterministic unused-limit simulation scenarios.
- **AI Tax Assistant (Local Ollama + RAG):** 18-entry verified FY 2025–26 knowledge base with official `incometax.gov.in` & Budget 2025–26 links, anonymized consent-gated personal context, prompt-injection delimiters, XSS-safe rendering, and graceful offline fallback (`503`).
- **Reports, Charts & PDF Export:** Chart.js visualizations (with offline tabular fallback), multi-page ReportLab PDF reports, and paginated owner-only Report History.
- **Security Hardening:** Global CSP, `X-Frame-Options: DENY`, `nosniff`, `Referrer-Policy`, `Permissions-Policy`, HSTS (production), `Cache-Control: no-store`, `MAX_CONTENT_LENGTH` (1 MB), and SQLite `PRAGMA foreign_keys=ON`.

## Architecture Overview

```mermaid
flowchart LR
    Browser["Web Browser"] --> WSGI["Waitress / Gunicorn"] --> Flask["Flask App Factory\n(Security Headers & CSRF)"]
    Flask --> BP["Blueprints: auth | income | deductions | tax | ai | reports"]
    BP --> Engine["Deterministic Python Tax Engine (Decimal)"]
    BP --> DB[("SQLite / SQLAlchemy")]
    BP --> PDF["ReportLab PDF Store\n(instance/reports/)"]
    BP --> RAG["Local RAG + Optional Ollama LLM"]
```

For all 7 detailed diagrams (ER diagram, Auth sequence, Tax workflow, RAG flow), see [docs/ARCHITECTURE_DIAGRAMS.md](docs/ARCHITECTURE_DIAGRAMS.md).

## Documentation & Presentation Pack

- **[Project Report (27 Sections)](docs/PROJECT_REPORT.md)**
- **[System Design Diagrams (Mermaid)](docs/ARCHITECTURE_DIAGRAMS.md)**
- **[PowerPoint Presentation (15 Slides)](docs/Tax_Saving_Assistant_Presentation.pptx)**
- **[Live Demonstration Script](docs/DEMO_SCRIPT.md)**
- **[40 Viva Questions & Answers](docs/VIVA_QA.md)**
- **[Final Project Checklist](docs/FINAL_PROJECT_CHECKLIST.md)**
- **[Security Overview](SECURITY.md)**
- **[Deployment Guide](DEPLOYMENT.md)**

## Installation & Setup (Python 3.14)

```powershell
cd Tax-Saving-Assistant
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
python -c "import secrets; print(secrets.token_hex(32))"
```
Paste the generated random value into `SECRET_KEY` inside `.env`.

## Usage

**Local development:**
```bash
python run.py
```
Open [http://127.0.0.1:5000](http://127.0.0.1:5000).

**Local production WSGI (Waitress):**
```powershell
$env:FLASK_ENV="production"
$env:SECRET_KEY="<your-64-char-random-hex-key>"
waitress-serve --listen=127.0.0.1:8000 wsgi:app
```

**Automated test suite (isolated DBs, mocked Ollama):**
```bash
python -m pytest -v
```

**SQLite backup & restore:**
```bash
python scripts/backup_db.py
python scripts/backup_db.py --restore backups/<backup>.db --target instance/tax_saving_assistant.db
```

**Optional Ollama setup:**
```bash
# After installing from https://ollama.com/download
ollama pull llama3.2:3b
```

## Screenshots

No screenshots are fabricated in this repository. To display real screenshots on GitHub, capture them from your running local instance into `docs/screenshots/` and link them here:
- `docs/screenshots/01_homepage.png` – Homepage
- `docs/screenshots/03_dashboard.png` – Authenticated Dashboard
- `docs/screenshots/05_deductions_dashboard.png` – Deductions & Optimisation
- `docs/screenshots/06_tax_calculator.png` – Old vs New Regime Calculator
- `docs/screenshots/07_ai_assistant.png` – AI Tax Assistant
- `docs/screenshots/08_reports_analytics.png` – Analytics Charts

## Known Limitations & Future Improvements

- Special-rate **Capital Gains** (`111A`/`112`/`112A`) and **Business/Self-Employed PGBP** schedules are flagged as incomplete pending future support.
- In-memory rate limiting resets on restart and is per-process.
- `Flask-Login 0.6.3` emits one third-party `DeprecationWarning` for `datetime.utcnow()` on Python 3.14.
- External cloud deployment has not been executed yet; see [DEPLOYMENT.md](DEPLOYMENT.md).
- Future roadmap: Capital Gains & 44AD/44ADA modules, Form 16 local parsing, PostgreSQL + Redis + Flask-Migrate, self-hosted Chart.js, and MFA/email reset.
