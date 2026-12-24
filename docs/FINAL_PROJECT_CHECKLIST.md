# Final Project Checklist — Tax Saving Assistant

Use this checklist before final submission, demonstration, or deployment.

## 1. Source Code
- [x] Application factory pattern (`app/__init__.py`)
- [x] Clean blueprint separation (`auth`, `income`, `deductions`, `tax`, `ai`, `reports`)
- [x] Zero duplicated tax calculation logic across modules
- [x] Python 3.14 compatibility verified (`Python 3.14.5`)
- [x] Clean `requirements.txt` with pinned versions

## 2. Documentation
- [x] Professional `README.md` with badges, features, setup, architecture & links
- [x] Complete Project Report (`docs/PROJECT_REPORT.md`)
- [x] 7 editable Mermaid diagrams (`docs/ARCHITECTURE_DIAGRAMS.md`)
- [x] Demonstration script (`docs/DEMO_SCRIPT.md`)
- [x] 40 Viva Questions & Answers (`docs/VIVA_QA.md`)
- [x] `SECURITY.md` and `DEPLOYMENT.md`

## 3. Database
- [x] 6 normalized tables (`users`, `income_details`, `deduction_details`, `conversations`, `chat_messages`, `tax_reports`)
- [x] `PRAGMA foreign_keys=ON` enforced on SQLite connections
- [x] Unique constraints preventing duplicate FY income/deduction entries
- [x] Non-negative `CHECK` constraints on monetary columns
- [x] `PRAGMA integrity_check` passed (`ok`), `PRAGMA foreign_key_check` passed (`[]`)
- [x] Online-safe backup & restore script (`scripts/backup_db.py`) verified

## 4. Automated Tests
- [x] Full `pytest` suite passes: **`97 passed, 1 warning`**
- [x] Isolated temporary/in-memory DBs (real DB never modified by tests)
- [x] Mocked AI responses (no live Ollama download required for CI/tests)
- [x] PDF text extraction verified via `pypdf`
- [x] Local Waitress 14-step end-to-end journey verified with measured timings

## 5. Security
- [x] Werkzeug password hashing (no plaintext passwords or hashes exposed)
- [x] Global CSRF protection (`Flask-WTF`) + `POST` logout/deletes
- [x] `403` IDOR ownership checks on all user resources
- [x] Rate limiting on `/login`, `/register`, and `/assistant/chat`
- [x] Global security headers (CSP, `X-Frame-Options`, `nosniff`, `Referrer-Policy`, `Permissions-Policy`, HSTS in prod, `no-store` auth cache)
- [x] `MAX_CONTENT_LENGTH` (1 MB) + `413` handler
- [x] XSS-safe `textContent` AI chat rendering & Jinja auto-escaping
- [x] Prompt-injection delimiter framing & PII-stripped AI context
- [x] UUID PDF filenames & path-traversal protection

## 6. Deployment
- [x] `wsgi.py` and `Procfile` ready
- [x] Conditional `ProxyFix` via `BEHIND_PROXY`
- [x] Hosting comparison & free-tier limitations documented
- [ ] External hosting target chosen & live HTTPS URL verified *(awaiting user approval)*

## 7. Screenshots
- [ ] Capture actual screenshots of `/`, `/register`, `/login`, `/dashboard`, `/income`, `/deductions/dashboard`, `/tax`, `/assistant`, `/reports`, and a downloaded PDF from your running app *(placeholders marked clearly — no fake screenshots created)*

## 8. PowerPoint Presentation
- [x] 15-slide styled deck generated (`docs/Tax_Saving_Assistant_Presentation.pptx`)
- [ ] Drop captured real screenshots into Slide 13 (*Application Demonstration*) if presenting visually

## 9. Project Report
- [x] All 27 required sections written accurately (`docs/PROJECT_REPORT.md`)
- [ ] Insert captured real screenshots into Section 23 before PDF/print submission

## 10. Viva Preparation
- [x] 40 Q&As reviewed (`docs/VIVA_QA.md`)
- [ ] Practice 5–7 minute walkthrough using `docs/DEMO_SCRIPT.md`

## 11. GitHub Repository
- [x] `.gitignore` excludes `.env`, `instance/*.db`, `instance/reports/`, `backups/`, `*.bak`, `__pycache__/`, `.pytest_cache/`
- [ ] Run `git init`, verify `git status` shows zero secrets/DB files, and push to a private/public repo when ready
