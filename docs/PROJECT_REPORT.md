# PROJECT REPORT

---

## 1. Title Page

**Project Title:** Tax Saving Assistant – AI-Powered Tax Planning and Optimisation System  
**Target Jurisdiction:** India (Individual Taxpayers)  
**Supported Financial Year:** FY 2025–26 (Assessment Year 2026–27)  
**Primary Runtime:** Python 3.14 (`3.14.5` verified)  
**Framework:** Flask 3.1.3 & SQLAlchemy 2.0  
**AI Integration:** Optional Local Ollama LLM + Lightweight Local RAG  
**Report Date:** December 2026  

---

## 2. Abstract

**Tax Saving Assistant** is a full-stack web application built to help Indian individual taxpayers record annual income details, manage eligible tax deductions, compare the **Old Tax Regime** and **New Tax Regime (Section 115BAC)** for **FY 2025–26 (AY 2026–27)**, simulate unused tax-saving capacities, understand rules through an optional local AI assistant grounded in verified official knowledge, and export downloadable PDF summary reports. Unlike black-box AI calculators, every rupee calculation is executed deterministically in Python using `decimal.Decimal` arithmetic, while the optional language model strictly explains verified facts and exact computed figures.

---

## 3. Introduction

Indian personal income tax legislation provides two parallel tax regimes for individuals — the default **New Tax Regime** with lower slab rates and a higher Section 87A rebate threshold (`₹12,00,000`), and the **Old Tax Regime** preserving Chapter VI-A deductions and HRA exemption. Taxpayers routinely struggle to evaluate which regime results in lower liability, apply statutory limits accurately, and track remaining deduction capacity without risking arithmetic errors or exposing sensitive identity documents.

---

## 4. Problem Statement

Existing online calculators frequently suffer from one or more limitations:
- Single-page stateless tools that do not persist taxpayer profiles or track changes over the year.
- Unclear assumptions or hidden errors around statutory caps (e.g., combined Section 80CCE limits, ₹5,000 overall preventive health check-up cap, Section 87A marginal relief, and surcharge marginal relief).
- Over-reliance on cloud AI chatbots that hallucinate tax rules or perform incorrect arithmetic.
- Unnecessary collection of highly sensitive identifiers (PAN, Aadhaar, bank account numbers) for basic planning estimates.

---

## 5. Project Objectives

1. Build a modular, secure Flask web application with authenticated user isolation.
2. Provide structured FY 2025–26 taxpayer, salary, and other-income management without collecting PAN, Aadhaar, or bank numbers.
3. Implement a deterministic Python tax calculation engine for both Old and New Tax Regimes verified against official government sources.
4. Implement deduction management, eligibility validation, HRA least-of-three calculation, Section 24(b) rules, and a deterministic tax optimisation engine.
5. Integrate a free-first local AI Tax Assistant (Ollama + lightweight local RAG) that explains rules and exact calculations without performing tax arithmetic.
6. Deliver interactive analytics charts (Chart.js) and downloadable ReportLab PDF reports with paginated history.
7. Harden the application for production deployment using Waitress/Gunicorn, security headers, CSRF protection, rate limiting, and SQLite backup utilities.

---

## 6. Existing System

- **Manual Spreadsheets:** Prone to formula errors and difficult to keep updated with Finance Act revisions.
- **Static Web Calculators:** Rarely retain history, enforce non-cash payment/age conditions, or generate auditable downloadable PDF reports.
- **Generic AI Chatbots:** Can miscalculate slab boundaries, confuse outdated FY slabs with FY 2025–26 provisions, and risk sending private financial details to third-party servers.

---

## 7. Proposed System

The proposed **Tax Saving Assistant** combines:
- Persistent, user-isolated SQLite storage managed through SQLAlchemy ORM.
- A decoupled statutory rules module (`app/tax/tax_rules.py`) separated from calculation logic (`app/tax/calculator.py`, `app/tax/deductions.py`, `app/tax/optimizer.py`).
- Privacy-first, consent-gated local AI explanations using Ollama + a verified 18-entry local knowledge base.
- Branded ReportLab PDF generation and responsive visual dashboards.
- Graceful degradation when optional external components (Ollama, Chart.js CDN) are unavailable.

---

## 8. Scope of the Project

**In Scope:**
- Individual resident, RNOR, and non-resident taxpayers for **FY 2025–26 (AY 2026–27)**.
- Salaried income components, ordinary-rate interest/dividend/other income, self-occupied and let-out house property (when configured via Deductions), and Chapter VI-A deductions (`80C`, `80D`, `80CCD(1)/(1B)/(2)`, `24(b)`, `80E`, `80G`, `80TTA`, `80TTB`, `80U`, `80DD`) plus `10(13A)` HRA exemption.
- Old vs New regime comparison, marginal relief, surcharge, 4% cess, Sections 288A/288B rounding.

**Out of Scope (Flagged Clearly as Warnings):**
- Special-rate Capital Gains (`STCG`/`LTCG` under Sections 111A, 112, 112A).
- Business / Self-Employed PGBP schedules (44AD/44ADA, depreciation, expenses).
- Official ITR e-filing submission, Form 16 parsing, MFA, and email password reset.

---

## 9. Functional Requirements

- User registration, login, logout (`POST`), profile update, and session protection.
- Create, view, edit, and delete FY 2025–26 taxpayer & income details.
- Create, view, edit, and delete deduction, HRA, and house-property records.
- Independent Old and New Tax Regime calculation and comparison with slab breakdowns.
- Deterministic unused-limit simulation scenarios with suitability/risk disclaimers.
- AI chatbot with suggested questions, conversation history, clear/delete controls, source citations, and consent toggle.
- Tax Summary, Regime Comparison, Income, Deduction, and Tax-Saving analytics views with Chart.js visualizations.
- PDF report generation, paginated Report History, owner-only download, and deletion.
- JSON health check endpoint (`GET /health`).

---

## 10. Non-Functional Requirements

- **Accuracy:** Exact `decimal.Decimal` arithmetic; zero floating-point currency rounding bugs.
- **Security:** Salted Werkzeug password hashes, CSRF protection, `403` IDOR checks, HTTP security headers, rate limiting, `MAX_CONTENT_LENGTH` (1 MB), and zero PII in LLM prompts or logs.
- **Reliability:** Graceful handling of offline Ollama (`503`), timeouts (`504`), invalid JSON (`502`), and offline Chart.js CDN.
- **Performance:** Sub-100 ms local WSGI responses for typical pages and calculations.
- **Usability:** Responsive navy/sky/white layout for desktop and mobile with Indian Rupee (`₹`) formatting.
- **Maintainability:** Modular Flask Blueprints and decoupled statutory rules.

---

## 11. Hardware Requirements

- **Minimum (without local AI):** Dual-core CPU, 4 GB RAM, 500 MB free disk space.
- **Recommended (with local Ollama `llama3.2:3b`):** Quad-core CPU, 8 GB RAM (or GPU optional), 4 GB free disk space.

---

## 12. Software Requirements

- Operating System: Windows 11, Linux, or macOS.
- Python: **3.14** (verified on `3.14.5`).
- Browser: Modern Chromium, Firefox, Edge, or Safari.
- Version Control: Git.
- Optional: Ollama (`https://ollama.com/download`) for local LLM answers.

---

## 13. Technology Stack

| Layer | Technology / Version |
| :--- | :--- |
| Language | Python `3.14.5` |
| Web Framework | Flask `3.1.3`, Flask-Login `0.6.3`, Flask-WTF `1.3.0` |
| WSGI Server | Waitress `3.0.2` (cross-platform); Gunicorn supported on Linux |
| ORM & Database | Flask-SQLAlchemy `3.1.1`, SQLAlchemy `2.0.52`, SQLite |
| Validation & Config | WTForms `3.3.2`, email-validator `2.4.0`, python-dotenv `1.2.3` |
| PDF & Testing | ReportLab `5.1.3`, pypdf `7.4.2`, pytest `9.1.1` |
| Frontend & Charts | HTML5, CSS3, Vanilla JS, Chart.js `4.4.7` (CDN + offline fallback) |
| Optional AI | Local Ollama HTTP API (`requests 2.34.2`) |

---

## 14. System Architecture

The application follows the **Flask Application Factory** pattern (`app/__init__.py`) registering six feature blueprints:
- `auth` – Registration, login, logout, profile, dashboard, IP rate limiter.
- `income` – 5-section taxpayer & income wizard, summary, edit, delete.
- `deductions` – Multi-section deduction form, dashboard, delete.
- `tax` – Deterministic tax rules, rounding/age utils, deduction validation, calculator, optimiser, `/tax` route.
- `ai` – Knowledge base, local keyword/section RAG retriever, anonymized context builder, Ollama provider, chat routes.
- `reports` – Analytics payload builder, ReportLab PDF generator, paginated history, download, delete.

Editable architecture, workflow, RAG, and ER diagrams are stored in [docs/ARCHITECTURE_DIAGRAMS.md](ARCHITECTURE_DIAGRAMS.md).

---

## 15. Database Design

Six normalized tables managed via SQLAlchemy ORM with `PRAGMA foreign_keys=ON` enforced per SQLite connection:
1. **`users`** – `id`, `full_name`, `email` (unique, indexed), `password_hash`, `created_at`, `updated_at`.
2. **`income_details`** – Linked to `users.id` (`ON DELETE CASCADE`), unique `(user_id, financial_year)`, `Numeric(14, 2)` columns for separate salary components and other income, non-negative `CHECK` constraints.
3. **`deduction_details`** – 44 columns linked to `users.id`, unique `(user_id, financial_year)`, storing `80C`, `80D`, `80CCD`, `24(b)`/house property, `80E`, `80G`, `80TTA`/`80TTB`, `80U`, `80DD`, and `10(13A)` HRA inputs with non-negative `CHECK` constraints.
4. **`conversations`** – Private chat threads owned by `user_id`.
5. **`chat_messages`** – Ordered messages with role `CHECK ('user', 'assistant')` and persisted JSON source citations.
6. **`tax_reports`** – Metadata pointing to UUID `.pdf` files under `instance/reports/`.

---

## 16. Module Description

- **Auth Module (`app/auth/`):** Password policy (8+ chars, upper/lower/number/special), email normalization, safe internal `?next=` redirect validation, and sliding-window login/register rate limiting (`20 / 60s`).
- **Income Module (`app/income/`):** 5-step wizard with live INR subtotals, Review & Save step, auto-jump to first server-side error step, and full CRUD with `403` ownership checks.
- **Tax Calculation Engine (`app/tax/`):** Pure deterministic Python logic covering FY 2025–26 rules, `calculate_hra_exemption()`, `calculate_house_property_24b()`, `process_deductions()`, `calculate_regime_tax()`, `compare_regimes()`, and `generate_optimisation_report()`.
- **Deductions Module (`app/deductions/`):** Prefills salary/HRA/rent from saved income, displays progress bars for limit usage, disallowed amounts, and unused capacity.
- **AI Module (`app/ai/`):** 18-entry verified knowledge base, keyword/section retriever, pluggable `BaseAIProvider` + `OllamaProvider`, prompt-injection delimiters, and per-user rate limiter (`15 / 60s`).
- **Reports Module (`app/reports/`):** Reuses Phase 4/5 engines (zero duplicated math), exposes 4 Chart.js visualizations, builds multi-page ReportLab PDFs (`Rs.` ASCII prefix for universal font support), and paginates Report History (`10/page`).

---

## 17. Tax Calculation Methodology

1. Determine taxpayer age as of **31 March 2026** (CBDT Circular No. 28/2016) and residency.
2. Sum supported ordinary-rate gross income (excluding capital gains and unconfigured rental income).
3. Apply **Section 10(13A) HRA exemption** (Old Regime only).
4. Apply **Standard Deduction** (`₹75,000` New / `₹50,000` Old, capped at salary).
5. Apply **House Property Section 24(a)/24(b)** rules (self-occupied `₹2L`/`₹30K` conditions; let-out `NAV − 30% − interest`; Old Regime loss set-off capped at `₹2L`; New Regime loss set-off disallowed).
6. Apply regime-eligible **Chapter VI-A deductions** enforcing combined caps and preventing duplicate claims (e.g., `80TTA` vs `80TTB` mutual exclusion).
7. Round taxable income to nearest `₹10` (**Section 288A**).
8. Compute progressive slab tax with `Decimal`.
9. Apply **Section 87A rebate** (residents only: up to `₹60,000` ≤ `₹12L` New; up to `₹12,500` ≤ `₹5L` Old) and **marginal relief** (`₹12L` New Regime + surcharge thresholds).
10. Add surcharge (`10%/15%/25%` New max; up to `37%` Old) and **4% Health & Education Cess**.
11. Round final tax payable to nearest `₹10` (**Section 288B**).

---

## 18. AI Assistant Architecture

- **Free-First Design:** Connects over local HTTP to Ollama (`OLLAMA_BASE_URL`, `OLLAMA_MODEL`), avoiding paid cloud API keys.
- **Local RAG:** Retrieves up to 4 verified entries from `TAX_KNOWLEDGE_BASE` matching the user's question and passes them inside `<<<VERIFIED_TAX_KNOWLEDGE>>>` delimiters.
- **Consent & Privacy:** Only when `Use my saved tax calculation` is checked does `context_builder.py` append anonymized deterministic results inside `<<<USER_CALCULATED_RESULTS>>>` (never name, email, DOB, password, PAN, Aadhaar, or bank details).
- **Guardrails:** Explicit educational system prompt prohibiting invented tax laws, CA impersonation, or credential requests; strict `textContent` rendering in JavaScript prevents XSS.

---

## 19. Tax Regime Comparison

| Parameter (FY 2025–26) | Old Tax Regime | New Tax Regime (`Section 115BAC`) |
| :--- | :--- | :--- |
| Basic Exemption | `₹2.5L` (<60/NR), `₹3L` (60–79), `₹5L` (80+) | `₹4,00,000` (all ages) |
| Number of Slabs | 4 (<60/60–79) / 3 (80+) | 7 (0%, 5%, 10%, 15%, 20%, 25%, 30%) |
| Standard Deduction | `₹50,000` | `₹75,000` |
| Section 87A Rebate | Max `₹12,500` (income ≤ `₹5L`) | Max `₹60,000` (income ≤ `₹12L`) |
| 87A Marginal Relief | No | Yes (above `₹12L`) |
| Chapter VI-A & HRA | Allowed (subject to statutory caps) | Only `Section 80CCD(2)` (up to `14%` Basic+DA) |
| Top Surcharge Rate | `37%` (> `₹5 Cr`) | `25%` (> `₹2 Cr`) |

---

## 20. Security Implementation

- Salted Werkzeug password hashing & `HttpOnly` / `SameSite=Lax` / `Secure` (prod) cookies.
- Global `Flask-WTF` CSRF protection across forms and AJAX requests (`X-CSRFToken`).
- Explicit `403 Forbidden` ownership checks on every income, deduction, chat, and report route.
- SQLAlchemy ORM parameterized queries + `PRAGMA foreign_keys=ON`.
- Security headers: `CSP`, `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Referrer-Policy`, `Permissions-Policy`, `HSTS` (prod), and `Cache-Control: no-store` on authenticated responses.
- Sliding-window rate limiting on `/login`, `/register`, and `/assistant/chat`, plus `MAX_CONTENT_LENGTH` (1 MB).
- UUID PDF storage outside public static folders, path-traversal verification (`is_relative_to`), and `io.BytesIO` downloads.
- Full details documented in [../SECURITY.md](../SECURITY.md).

---

## 21. Testing Methodology

- Automated unit and integration tests using **pytest** (`tests/` directory) against isolated in-memory / temporary SQLite databases (never touching real user data).
- Shared `tests/conftest.py` fixture isolates in-memory rate limiters between test functions without disabling rate limiting.
- External Ollama HTTP calls are mocked to test success, connection refused, missing model, timeout, and invalid JSON paths deterministically.
- Generated PDFs are parsed and text-verified using `pypdf.PdfReader`.
- End-to-end HTTP QA executed against a live local **Waitress** WSGI server (`DEBUG=False`).

---

## 22. Test Results

- **Automated Test Suite (`python -m pytest -q`):** **`97 passed, 1 warning in 32.18s`**
  - `test_foundation.py` (7 tests) – PASSED
  - `test_auth.py` (11 tests) – PASSED
  - `test_income.py` (7 tests) – PASSED
  - `test_tax_calculator.py` (39 tests, incl. slab boundaries, marginal relief, surcharge) – PASSED
  - `test_deductions.py` (9 tests) – PASSED
  - `test_ai_assistant.py` (9 tests, mocked Ollama) – PASSED
  - `test_reports.py` (6 tests, incl. `pypdf` verification & path traversal) – PASSED
  - `test_security_and_e2e.py` (9 tests, incl. headers, HSTS, rate limits, `413`, FK cascade, `₹6 Cr` surcharge, pagination) – PASSED
- **SQLite Integrity (`instance/tax_saving_assistant.db`):** `PRAGMA integrity_check: ok`, `PRAGMA foreign_key_check: []`.
- **Measured Local Waitress Response Times (Isolated DB):** `GET /` `14.1 ms`, `GET /health` `3.9 ms`, `POST /login` `103.3 ms`, `GET /dashboard` `3.6 ms`, `POST /tax` `7.1 ms`, `POST /assistant/chat` (offline `503`) `46.3 ms`, `POST /reports/generate` `51.3 ms`, `GET /reports/<id>/download` `17.8 ms`.
- **Known Warning:** 1 third-party `DeprecationWarning` inside `Flask-Login 0.6.3` (`datetime.utcnow()` for Remember Me cookies on Python 3.14).

---

## 23. Screenshots of the Actual Application

> **Honesty Notice:** No screenshots have been fabricated or generated artificially. To complete this section for academic/portfolio submission, run `python run.py`, populate a demo account, and capture actual screenshots of the following screens into `docs/screenshots/`:
> - `01_homepage.png` – Landing page (`/`)
> - `02_register_login.png` – Registration & Login pages (`/register`, `/login`)
> - `03_dashboard.png` – Authenticated dashboard (`/dashboard`)
> - `04_income_wizard.png` – 5-section Income Details wizard (`/income`)
> - `05_deductions_dashboard.png` – Deduction Dashboard & Optimisation cards (`/deductions/dashboard`)
> - `06_tax_calculator.png` – Old vs New Regime Calculator & slab breakdown (`/tax`)
> - `07_ai_assistant.png` – AI Tax Assistant chat interface (`/assistant`)
> - `08_reports_analytics.png` – Regime & Income/Deduction Chart.js analytics (`/reports/comparison`)
> - `09_pdf_report.png` – Generated ReportLab PDF opened in a viewer

---

## 24. Limitations

- Special-rate **Capital Gains** (`111A`/`112`/`112A`) and **Business/Self-Employed PGBP** schedules are flagged as incomplete rather than estimated inaccurately.
- **External deployment** has not yet been executed (awaiting hosting choice in Phase 9).
- **Live Ollama inference** requires manual installation of Ollama and pulling a local model.
- **In-memory rate limiting** is per-process and resets on server restart.
- **SQLite** is best suited for single-worker personal/low-concurrency hosting.
- **Chart.js** loads from jsDelivr CDN (falls back gracefully to tables offline).
- No MFA or SMTP-based password reset / email verification yet.

---

## 25. Future Enhancements

- Full Capital Gains (`STCG`/`LTCG`) and surcharge-cap computation schedules.
- Business / Freelancer (`Section 44AD` / `44ADA`) presumptive income support.
- Form 16 / AIS PDF import helper (local parsing, no cloud upload).
- Multi-year financial tracking (`FY 2026–27+` via decoupled `tax_rules.py`).
- PostgreSQL + Redis rate limiting + Flask-Migrate (Alembic) for large multi-user hosting.
- Self-hosted Chart.js bundle for strict air-gapped environments.
- Optional email verification / password reset and MFA.

---

## 26. Conclusion

**Tax Saving Assistant** delivers a clean, secure, and thoroughly tested web application demonstrating how deterministic financial software engineering and privacy-first local AI can work together safely. By strictly separating statutory Python arithmetic from LLM explanation, enforcing strong access controls, and validating 97 automated tests plus a real Waitress WSGI walkthrough, the system is ready for controlled demonstration and approved deployment.

---

## 27. References

1. Income Tax Department of India — [https://www.incometax.gov.in/](https://www.incometax.gov.in/)
2. Union Budget 2025–26 (Finance Act, 2025) — [https://www.indiabudget.gov.in/budget2025-26/](https://www.indiabudget.gov.in/budget2025-26/)
3. Income Tax Act, 1961 — Sections `10(13A)`, `16(ia)`, `24(a)`, `24(b)`, `80C`, `80CCE`, `80CCD(1)/(1B)/(2)`, `80D`, `80DD`, `80E`, `80G`, `80TTA`, `80TTB`, `80U`, `87A`, `115BAC`, `288A`, `288B`
4. CBDT Circular No. 28/2016 (Age reckoning for taxpayers born on 1 April)
5. Flask Documentation — [https://flask.palletsprojects.com/](https://flask.palletsprojects.com/)
6. SQLAlchemy 2.0 Documentation — [https://docs.sqlalchemy.org/](https://docs.sqlalchemy.org/)
7. Ollama Documentation — [https://ollama.com/](https://ollama.com/)
8. ReportLab User Guide — [https://docs.reportlab.com/](https://docs.reportlab.com/)
9. Chart.js Documentation — [https://www.chartjs.org/docs/](https://www.chartjs.org/docs/)
