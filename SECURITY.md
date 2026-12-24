# Security Policy & Hardening Overview

This document summarizes the security controls implemented in **Tax Saving Assistant** (Phases 1–8) and the known limitations to address before public internet deployment.

## Implemented Controls

- **Password Security:** Passwords are hashed using Werkzeug (`generate_password_hash` / `check_password_hash`). Plaintext passwords and hashes are excluded from templates, logs, and `__repr__` outputs.
- **Session & Cookie Protection:**
  - `HttpOnly=True` and `SameSite=Lax` on session and Flask-Login Remember Me cookies.
  - `Secure=True` automatically enforced under `ProductionConfig`.
  - `session_protection = "strong"` configured in Flask-Login.
  - `PERMANENT_SESSION_LIFETIME` set to 8 hours; Remember Me duration set to 14 days.
- **CSRF Protection:** Global `Flask-WTF` `CSRFProtect` validates all state-changing `POST` forms and AJAX requests (`X-CSRFToken` header). Logout, deletes, and PDF generation are strictly `POST`.
- **Authorization & IDOR Prevention:**
  - All financial, deduction, AI chat, and report routes require `@login_required`.
  - Every record-level query enforces `record.user_id == current_user.id` and returns `403 Forbidden` on unauthorized access attempts.
- **SQL Injection Prevention:** All database operations use SQLAlchemy ORM parameterized queries. No raw user-interpolated SQL strings exist.
- **SQLite Referential Integrity:** `PRAGMA foreign_keys=ON` is enforced on every SQLite connection so `ON DELETE CASCADE` removes dependent records cleanly.
- **XSS Protection:** Jinja2 auto-escaping is active across all templates. The AI chat client (`chat.js`) renders all user and AI text strictly via `textContent` (never `innerHTML`).
- **HTTP Security Headers:** Applied globally via `@app.after_request`:
  - `X-Content-Type-Options: nosniff`
  - `X-Frame-Options: DENY`
  - `Referrer-Policy: strict-origin-when-cross-origin`
  - `Permissions-Policy: geolocation=(), microphone=(), camera=()`
  - `Content-Security-Policy` restricting scripts, frames, forms, and base URIs
  - `Strict-Transport-Security` enabled when `SESSION_COOKIE_SECURE=True`
  - `Cache-Control: no-store` on authenticated non-static pages
- **Rate Limiting & Payload Caps:**
  - Sliding-window per-IP rate limiting on `POST /login` and `POST /register`.
  - Sliding-window per-user rate limiting on `POST /assistant/chat`.
  - Global `MAX_CONTENT_LENGTH` request size ceiling (1 MB default) with themed `413` handler.
- **PDF Report Safety:**
  - Generated PDFs use UUID filenames inside `instance/reports/` (excluded from Git).
  - Path resolution checks `target.is_relative_to(reports_dir)` to prevent path traversal.
  - Downloads require ownership validation and stream via `io.BytesIO`.
  - 10 MB maximum PDF size guard.
- **AI Privacy & Prompt Injection Defense:**
  - Local-first Ollama integration keeps data on-device with no third-party paid API calls.
  - Consent-gated context builder strips all PII (name, email, DOB, password, PAN, Aadhaar, bank numbers).
  - Delimited prompt framing (`<<<VERIFIED_TAX_KNOWLEDGE>>>`, `<<<USER_CALCULATED_RESULTS>>>`, `<<<USER_QUESTION>>>`) instructs the model to treat user/context text strictly as data.
- **Secret Management:** `SECRET_KEY` is read strictly from environment variables. `ProductionConfig` raises `ValueError` at startup if `SECRET_KEY` is missing. `.env`, `instance/*.db`, and `instance/reports/` are listed in `.gitignore`.
- **Logging Privacy:** Application logs omit passwords, session tokens, prompts, and financial amounts.

## Known Limitations & Recommendations Before Public Deployment

1. **In-Memory Rate Limiter:** Rate limiting uses an in-memory per-process store that resets on restart and is not shared across multiple WSGI workers. For multi-worker production hosting, migrate to a shared store (e.g., Redis) or reverse-proxy rate limiting.
2. **Proxy Headers:** If deployed behind Nginx/Caddy/a load balancer, configure Werkzeug `ProxyFix` carefully so `request.remote_addr` and HTTPS detection reflect the real client accurately.
3. **No MFA or Email Verification:** Password reset and email verification require an SMTP provider and are not yet implemented.
4. **Local SQLite Concurrency:** SQLite works well for single-instance/personal deployments. For high concurrent multi-user traffic, migrate to PostgreSQL via `DATABASE_URL`.
5. **External Chart.js CDN:** `analytics.js` loads Chart.js from jsDelivr CDN when online. For strict air-gapped deployments, self-host `chart.umd.min.js` inside `app/static/js/` and remove `https://cdn.jsdelivr.net` from CSP.
