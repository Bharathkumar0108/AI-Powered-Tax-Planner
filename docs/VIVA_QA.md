# 40 Viva Questions and Answers — Tax Saving Assistant

Clear, concise answers designed to be spoken naturally during a project viva.

---

### Python & Flask

**1. Why did you choose Flask instead of Django?**  
Flask is lightweight and modular, allowing us to organize blueprints cleanly (`auth`, `income`, `deductions`, `tax`, `ai`, `reports`) without unnecessary boilerplate while keeping full control over SQLAlchemy, security headers, and API endpoints.

**2. What is the Flask application factory pattern?**  
Instead of creating a global `app = Flask(__name__)` object, we define a `create_app(config_name)` function. This lets us create isolated instances for development, testing (in-memory SQLite), and production (`DEBUG=False`).

**3. What are Flask Blueprints?**  
Blueprints divide a large Flask app into reusable feature modules with their own routes and URL prefixes — for example `/income`, `/deductions`, `/tax`, `/assistant`, and `/reports`.

**4. Why do you use `decimal.Decimal` instead of `float` for tax math?**  
Binary floating-point numbers cause tiny rounding errors (like `0.1 + 0.2 = 0.30000000000000004`). `Decimal` guarantees exact base-10 arithmetic for rupees and paise.

**5. Why is Python 3.14 suitable for this project?**  
All dependencies we selected (`Flask 3.1.3`, `Flask-SQLAlchemy 3.1.1`, `ReportLab 5.1.3`, `Waitress 3.0.2`, `pytest 9.1.1`) install and run cleanly on Python 3.14.5 with full test verification.

### Database & SQLAlchemy

**6. Why did you choose SQLite for this application?**  
SQLite is serverless, zero-configuration, built into Python, and ideal for personal/single-instance deployments. Because we use SQLAlchemy ORM, switching to PostgreSQL later only requires changing `DATABASE_URL`.

**7. What does `PRAGMA foreign_keys=ON` do in SQLite?**  
SQLite disables foreign-key enforcement per connection by default. Enabling it via an SQLAlchemy `connect` event ensures `ON DELETE CASCADE` actually deletes dependent records when a user is removed.

**8. How do you prevent duplicate income or deduction records for the same year?**  
Both at the route level (checking for an existing record before inserting) and at the database level using a composite `UniqueConstraint("user_id", "financial_year")`.

**9. What is the purpose of `created_at` and `updated_at` timestamps?**  
They provide auditability — letting users see when their profile, income records, or generated PDF reports were created or last modified.

**10. How do you safely back up a live SQLite database?**  
Our `scripts/backup_db.py` script uses Python's built-in `sqlite3.Connection.backup()` API (online-safe hot backup) and verifies the resulting file with `PRAGMA integrity_check`.

### Authentication & Authorization

**11. How are user passwords stored securely?**  
Using Werkzeug's `generate_password_hash()` (salted hashing) and verified with `check_password_hash()`. Plaintext passwords are never saved, displayed, or logged.

**12. How does Flask-Login manage user sessions?**  
It stores the authenticated user ID in a signed cookie (`HttpOnly`, `SameSite=Lax`, and `Secure` in production) and reloads the user via `@login_manager.user_loader` on each request.

**13. What is the difference between authentication and authorization?**  
Authentication verifies *who* you are (login). Authorization verifies *what* you can access — for instance, checking `record.user_id == current_user.id` and returning `403 Forbidden` if another user tries to view your data.

**14. Why is logout a `POST` request instead of a `GET` link?**  
Using `POST` with a CSRF token prevents attackers from forcing a user to log out via a hidden image tag or malicious link.

### Indian Income Tax Basics

**15. What is the difference between Financial Year (FY) and Assessment Year (AY)?**  
The Financial Year is the year in which income is earned (`FY 2025–26`: 1 April 2025 to 31 March 2026). The Assessment Year is the following year in which that income is assessed and filed (`AY 2026–27`).

**16. What are the basic exemption limits under the Old Tax Regime?**  
For resident individuals: `₹2,50,000` (below 60), `₹3,00,000` (60–79), and `₹5,00,000` (80+). Non-Residents always get `₹2,50,000` regardless of age.

**17. How do you determine a taxpayer's age for FY 2025–26?**  
We calculate age as of `31 March 2026`, following CBDT Circular No. 28/2016 (a person born on 1 April turns 60 or 80 on 31 March of the preceding year).

**18. What is Health and Education Cess?**  
An additional `4%` charge levied on `(income tax + surcharge)` after rebate and marginal relief under both regimes.

**19. What are Sections 288A and 288B?**  
Section 288A rounds total taxable income to the nearest multiple of `₹10`. Section 288B rounds the final tax payable to the nearest multiple of `₹10`.

### Old vs New Tax Regimes & Deductions

**20. What are the FY 2025–26 New Tax Regime slabs?**  
`0–4L`: 0%, `4–8L`: 5%, `8–12L`: 10%, `12–16L`: 15%, `16–20L`: 20%, `20–24L`: 25%, and above `24L`: 30%.

**21. What is the Standard Deduction under both regimes?**  
`₹75,000` under the New Tax Regime and `₹50,000` under the Old Tax Regime, available only against eligible salary/pension income.

**22. How does Section 87A rebate work in FY 2025–26?**  
Resident individuals get up to `₹60,000` rebate under the New Regime if taxable income is `≤ ₹12,00,000`, making salaried income up to `₹12,75,000` effectively zero tax. Under the Old Regime, the rebate is up to `₹12,500` for income `≤ ₹5,00,000`.

**23. What is Marginal Relief?**  
It prevents a cliff effect when income slightly crosses a threshold (like `₹12,00,000` in the New Regime or surcharge thresholds at `₹50L/₹1Cr/₹2Cr/₹5Cr`). The incremental tax before cess cannot exceed the extra income earned above the threshold.

**24. What is the difference between Section 80C and Section 80CCD(1B)?**  
Section 80C (pooled with 80CCC and 80CCD(1) under Section 80CCE) has a combined cap of `₹1,50,000`. Section 80CCD(1B) gives an *additional* `₹50,000` deduction for voluntary Tier-I NPS contributions under the Old Regime.

**25. Which NPS deduction is allowed under the New Tax Regime?**  
Employer NPS contribution under **Section 80CCD(2)** — up to **14% of Basic + DA** for both government and private-sector employees under the New Tax Regime (subject to the `₹7.5 lakh` combined employer retiral pool).

**26. How does the HRA exemption (Section 10(13A)) work?**  
Under the Old Regime, salaried employees exempt the **least of three**: actual HRA received, rent paid minus 10% of (Basic + DA), or 50% (metro) / 40% (non-metro) of (Basic + DA).

**27. Why do you keep Capital Gains separate from ordinary income?**  
Because STCG and LTCG often attract special tax rates (such as Sections 111A, 112, 112A) and Section 87A rebate does not offset special-rate taxes.

### AI, LLMs, RAG & Ollama

**28. Why don't you let the AI model calculate the user's tax?**  
LLMs are probabilistic text generators and can make arithmetic errors or hallucinate tax rules. In our system, Python calculates every rupee deterministically, and the AI only *explains* the verified output.

**29. What is RAG (Retrieval-Augmented Generation)?**  
Before calling the LLM, we retrieve the most relevant verified rules from our local FY 2025–26 knowledge base and pass them as context. This anchors the answer in factual sources and lets us attach official links.

**30. How does your local retriever work without a vector database?**  
It scores all 18 structured knowledge entries using normalized keyword phrase matches, exact section-number boosts (like `80c`, `87a`, `24b`), and token overlap — keeping the app lightweight and zero-cost.

**31. What is Ollama and why did you choose it?**  
Ollama runs open-source LLMs locally on your own hardware over HTTP (`http://127.0.0.1:11434`), avoiding paid API keys and keeping financial context off third-party clouds.

**32. What happens if Ollama is not running?**  
The Flask backend catches the connection error and returns a clean HTTP `503` message. All other features — auth, income, deductions, tax calculation, charts, and PDF export — continue working normally.

**33. What is prompt injection and how do you defend against it?**  
Prompt injection is when user input tries to override system instructions (e.g., *"ignore previous rules"*). We separate system instructions from delimited data blocks (`<<<VERIFIED_TAX_KNOWLEDGE>>>`, `<<<USER_CALCULATED_RESULTS>>>`, `<<<USER_QUESTION>>>`), strip control characters, and enforce length limits.

### Charts, PDF, Security, Testing & Deployment

**34. How do you handle Chart.js when the user is offline?**  
If the Chart.js CDN cannot load (`typeof Chart === "undefined"`), `analytics.js` reveals a friendly fallback message without throwing errors, and every verified figure remains visible in HTML tables.

**35. Why do your PDFs use `Rs.` instead of the `₹` symbol?**  
ReportLab's built-in Helvetica font does not include the Unicode `₹` glyph (`U+20B9`), which would display as a missing box. Using `Rs.` with Indian digit grouping ensures clean rendering in every PDF viewer.

**36. How do you prevent path traversal and unauthorized PDF downloads?**  
PDFs use random UUID filenames stored inside `instance/reports/`. Downloads verify `report.user_id == current_user.id`, check `target.is_relative_to(reports_dir)`, and stream bytes safely via `io.BytesIO`.

**37. What security headers does the app send?**  
`X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`, `Permissions-Policy`, `Content-Security-Policy`, `Cache-Control: no-store` on authenticated responses, and `Strict-Transport-Security` when `SESSION_COOKIE_SECURE=True`.

**38. What is IDOR and how did you prevent it?**  
Insecure Direct Object Reference happens when a user edits a URL ID (like `/income/2` or `/reports/5/download`) to access another user's record. Every single record route checks ownership explicitly and returns `403`.

**39. How do you test the AI assistant without downloading a model?**  
Automated tests mock `requests.post` and the AI provider interface, allowing us to deterministically test success responses, offline errors (`503`), missing models, timeouts (`504`), invalid JSON (`502`), and XSS escaping.

**40. Why do you use Waitress or Gunicorn instead of `python run.py` in production?**  
Flask's built-in server is single-purpose for local debugging (`DEBUG=True`). Production WSGI servers like Waitress (Windows/cross-platform) and Gunicorn (Linux) handle concurrent requests safely with debug disabled.
