# Deployment & Launch Plan — Tax Saving Assistant

> **Important:** Do **not** deploy externally, create cloud accounts, purchase domains, or upload real taxpayer data until you have reviewed this plan and verified environment secrets, HTTPS, and persistent storage on your target host.

---

## 1. Verified Hosting Platform Comparison

| Platform | Cost / Free Tier | Python 3.14 | Persistent SQLite & PDFs? | HTTPS | Ollama on Host? | Key Limitations |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **PythonAnywhere (Beginner)** | **$0/mo** (no card) | Check system image (often up to 3.13; verify in Account > System Image) | **Yes** (`/home/<user>/` persists across reloads) | **Yes** (free Let's Encrypt on `*.pythonanywhere.com`) | No | Outbound HTTP allowlisted; manual reload every ~3 months; no custom domain on free tier |
| **Render (Free Web Service)** | **$0/mo** (free Postgres expires in **30 days**) | Yes (via `PYTHON_VERSION` or Docker) | **No** (ephemeral filesystem wipes SQLite & PDFs on restart/redeploy) | **Yes** | No | Needs external persistent Postgres (e.g., Neon/Supabase) + external file storage, OR paid plan (~$7/mo + disk) |
| **Fly.io** | Metered / small allowance (**card required**) | Yes (Docker) | **Yes** (mounted NVMe volume, single machine only) | **Yes** | No (RAM cost) | Requires credit card; region-locked volumes; keep replicas = `1` for SQLite |
| **Railway** | Credit / trial-based (metered ongoing) | Yes (Nixpacks/Docker) | **Yes** (mounted volume, single replica) | **Yes** | No | Ongoing free hosting not guaranteed after trial credits |
| **Local Windows + Waitress** | **$0/mo** | **Yes (`3.14.5`)** | **Yes** (local disk) | Behind local proxy/TLS | **Yes (full local Ollama)** | Private LAN/device use unless fronted by a secure tunnel/VPS |

### Recommended Strategy
1. **Free Public Hosting (No Credit Card, Persistent SQLite & PDFs):** **PythonAnywhere (Beginner)** — *only after confirming the Python version available on your chosen system image supports all pinned wheels in `requirements.txt` (if Python 3.13 is the newest image, re-verify `pip install -r requirements.txt` inside a 3.13 virtualenv first).*
2. **Exact Python 3.14 + Full Privacy + Live Ollama AI:** **Local Windows + Waitress** (`waitress-serve --listen=127.0.0.1:8000 wsgi:app`). Best for personal/academic demos involving real tax figures.
3. **Scalable Public Production (Later, if multi-user):** Any Docker/PaaS host (Render/Fly/Railway) with **PostgreSQL** (`DATABASE_URL`) instead of SQLite.

---

## 2. Production Configuration & Files

- **WSGI Entry Point:** [wsgi.py](wsgi.py) (`app = create_app(os.environ.get("FLASK_ENV", "production"))`).
- **PaaS Process File:** [Procfile](Procfile) (`web: gunicorn --workers 1 --threads 4 --bind 0.0.0.0:$PORT wsgi:app` — single worker keeps SQLite write-safe).
- **Proxy Awareness:** Set `BEHIND_PROXY=true` when behind Nginx, Caddy, Render, or Fly so Werkzeug `ProxyFix` resolves real HTTPS scheme and client IPs for rate limiting. Keep `false` locally.
- **Database Normalization:** `postgres://` URLs are auto-normalized to `postgresql://` for SQLAlchemy 2.x.
- **Health Check:** Configure platform uptime monitoring on `GET /health` → `200 {"database": "connected", "status": "ok"}`.
- **Optional Ollama:** If the host cannot run Ollama, leave `OLLAMA_BASE_URL` unset/unreachable; the AI Assistant degrades gracefully (`503`) while all tax, deduction, chart, and PDF features keep working.

---

## 3. Database Backup, Restore & Migration Strategy

### Online-Safe Backup (SQLite)
Uses Python's built-in `sqlite3.Connection.backup()` API and verifies `PRAGMA integrity_check`:

```powershell
python scripts/backup_db.py
```

Backups are saved to `backups/` (gitignored). Store encrypted off-device copies before production upgrades.

### Safe Restore
Saves a `.pre_restore.bak` copy of the current DB before restoring:

```powershell
python scripts/backup_db.py --restore backups/<backup_file>.db --target instance/tax_saving_assistant.db
```

### Schema Migrations
- Current installs auto-create missing tables safely via `db.create_all()` without deleting existing data.
- Before altering columns in a live production database, always run `python scripts/backup_db.py` first.
- When upgrading to multi-user PostgreSQL or evolving schemas heavily, adopt `Flask-Migrate` (Alembic) against a **staging copy** first.

---

## 4. Platform-Specific Deployment Commands

### A. Local Production Check (Windows — Waitress)
```powershell
$env:FLASK_ENV="production"
$env:SECRET_KEY="$(python -c 'import secrets; print(secrets.token_hex(32))')"
$env:BEHIND_PROXY="false"
waitress-serve --listen=127.0.0.1:8000 wsgi:app
```

### B. PythonAnywhere (Manual Setup — After Your Approval)
1. Push repository to a **private** GitHub repo (ensure `.env`, `instance/*.db`, `instance/reports/`, and `backups/` are excluded).
2. In PythonAnywhere Bash Console:
   ```bash
   git clone <your-private-repo-url> ~/Tax-Saving-Assistant
   cd ~/Tax-Saving-Assistant
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```
3. Create `.env` with `FLASK_ENV=production`, a 64-char random `SECRET_KEY`, `BEHIND_PROXY=true`, and absolute `DATABASE_URL=sqlite:////home/<user>/Tax-Saving-Assistant/instance/tax_saving_assistant.db`.
4. In the **Web** tab WSGI file:
   ```python
   import sys
   path = '/home/<user>/Tax-Saving-Assistant'
   if path not in sys.path:
       sys.path.append(path)
   from wsgi import app as application
   ```
5. Click **Reload** and verify `https://<user>.pythonanywhere.com/health`.

### C. Linux VPS / Gunicorn + HTTPS Proxy
```bash
pip install gunicorn
export FLASK_ENV=production
export SECRET_KEY="<64-char-random-hex>"
export BEHIND_PROXY=true
gunicorn --workers 1 --threads 4 --bind 127.0.0.1:8000 wsgi:app
```

---

## 5. Troubleshooting

| Symptom | Likely Cause | Fix |
| :--- | :--- | :--- |
| `ValueError: SECRET_KEY must be set...` | `FLASK_ENV=production` without `SECRET_KEY` | Set a 64-char random `SECRET_KEY` in environment / `.env` |
| Login redirects back to login repeatedly | `Secure` cookie sent over plain HTTP | Serve behind HTTPS (`ProductionConfig`), or use `FLASK_ENV=development` strictly locally |
| `503` on `/assistant/chat` | Ollama not running / not available on cloud host | Expected when Ollama is absent; start `ollama serve` locally and pull the model if desired |
| SQLite `database is locked` | Multiple Gunicorn worker processes | Keep `--workers 1 --threads 4`, or migrate to PostgreSQL |
| `429 Too Many Requests` on `/login` | Rate limiter triggered (20/min/IP) | Wait 60s or adjust `AUTH_RATE_LIMIT_REQUESTS` |

---

## 6. Final Deployment Checklist

- [ ] Hosting platform selected & Python version verified against `requirements.txt`
- [ ] `FLASK_ENV=production`, unique 64-char `SECRET_KEY`, and `BEHIND_PROXY` configured
- [ ] `.env`, `instance/*.db`, `instance/reports/`, and `backups/` excluded from Git
- [ ] Persistent storage confirmed for SQLite & `instance/reports/` (or PostgreSQL configured)
- [ ] HTTPS active & `Strict-Transport-Security` header verified
- [ ] Optional custom domain DNS/TLS verified
- [ ] End-to-end smoke test: register → login → save income → save deductions → calculate tax → generate & download PDF → logout
- [ ] AI Assistant graceful fallback (`503` message when Ollama unavailable) confirmed
- [ ] `scripts/backup_db.py` tested & backup schedule configured
- [ ] Uptime check pointed at `GET /health`
