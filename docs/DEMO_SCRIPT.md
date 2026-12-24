# Live Demonstration Script — Tax Saving Assistant

Estimated runtime: **5–7 minutes**  
Preparation before presenting:
- Start the app with `python run.py` (or `waitress-serve --listen=127.0.0.1:8000 wsgi:app` with `FLASK_ENV=production` behind HTTPS).
- Open [http://127.0.0.1:5000](http://127.0.0.1:5000) in a clean browser window.
- Prepare a sample demo profile (e.g., `Salaried`, Basic `₹10,00,000`, HRA `₹2,00,000`, Special Allowance `₹3,00,000`, Savings Interest `₹15,000`, FD Interest `₹25,000`, Dividend `₹10,000`, Other `₹5,000`).
- *(Optional)* Start Ollama locally (`ollama serve`) if demonstrating live AI replies; otherwise mention that offline fallback (`503`) works cleanly without breaking the app.

---

### Step 1 — Opening the Application
- **Action:** Show the homepage (`/`), scroll briefly to the foundation overview and live health badge.
- **Say:** *"Good morning/afternoon everyone. This is Tax Saving Assistant — a full-stack web application designed for Indian individual taxpayers for FY 2025–26 (AY 2026–27). Notice the clean navy-and-sky financial dashboard design and the live `/health` status indicator confirming our Flask backend and SQLite database are connected."*

### Step 2 — Registering a User
- **Action:** Click **Create Account** (`/register`). Submit a demo account with a strong password.
- **Say:** *"Every user gets an isolated account protected by CSRF tokens and server-side validation. Passwords are never stored in plain text — they are hashed using Werkzeug before saving to SQLite. Duplicate emails and weak passwords are automatically rejected."*

### Step 3 — Logging In
- **Action:** Log in at `/login` and land on `/dashboard`.
- **Say:** *"Authentication uses Flask-Login with `HttpOnly`, `SameSite=Lax` session cookies, strong session protection, and sliding-window rate limiting to prevent brute-force login attempts. After login, users arrive at their private dashboard."*

### Step 4 — Entering Taxpayer Details
- **Action:** Click **Enter Income Details** (`/income`). Show Step 1 (**Personal Information**) and Step 2 (**Employment Information**).
- **Say:** *"Our multi-step form is designed for privacy: it does not collect Aadhaar, PAN, or bank account numbers. Full name is prefilled from the account, and date of birth is used strictly to compute the taxpayer's age category under CBDT Circular 28/2016."*

### Step 5 — Adding Income
- **Action:** Step through Step 3 (**Salary Details**), Step 4 (**Other Income Details**), and Step 5 (**Review & Save**). Save the record.
- **Say:** *"Each salary component is preserved separately so exemptions like HRA can be evaluated accurately later. Capital gains are kept separate because special tax rates apply. Notice the live Indian Rupee totals and review screen before saving with Decimal precision."*

### Step 6 — Adding Deductions
- **Action:** Open **Deductions** (`/deductions`), enter PPF (`₹1,50,000`), Health Insurance (`₹25,000`), NPS 80CCD(1B) (`₹50,000`), Savings Interest (`₹15,000`), and Metro HRA rent (`₹2,40,000`). Save and view `/deductions/dashboard`.
- **Say:** *"The deduction engine enforces statutory caps automatically — such as the combined ₹1,50,000 Section 80CCE limit, age-based Section 80D caps, ₹5,000 overall preventive check-up cap, non-cash payment checks, and the Section 10(13A) least-of-three HRA formula. On the Deduction Dashboard, progress bars clearly show used versus remaining capacity."*

### Step 7 — Comparing Tax Regimes
- **Action:** Open **Tax Calculator** (`/tax`) and click **Calculate Tax**. Show Old vs New cards and the progressive slab breakdown tables.
- **Say:** *"Crucially, we never let an AI model do tax arithmetic. All calculations run deterministically in Python using `decimal.Decimal` — including FY 2025–26 slabs, standard deductions, Section 87A rebate, marginal relief above ₹12 lakh, surcharge, 4% Health and Education Cess, and Sections 288A/288B rounding. For this sample profile, Old Regime tax is ₹1,57,560 and New Regime tax is ₹1,06,080 — a difference of ₹51,480."*

### Step 8 — Viewing Tax-Saving Recommendations
- **Action:** Open **Reports → Tax-Saving Analytics** (`/reports/savings`) or scroll to the **Tax Optimisation Scenarios** cards on `/deductions/dashboard`.
- **Say:** *"The optimisation engine re-runs the exact deterministic calculator to simulate unused capacities — such as employer NPS under Section 80CCD(2), which works even under the New Tax Regime up to 14% of Basic + DA. It always shows risk, lock-in, and suitability notes instead of blindly pushing investments."*

### Step 9 — Asking the AI Tax Assistant a Question
- **Action:** Open **AI Assistant** (`/assistant`). Point out the Ollama status pill, consent checkbox (`Use my saved tax calculation`), and click a suggested question such as *"Why is the New Regime better in my calculation?"*.
- **Say:** *"Our AI assistant uses a free-first local Ollama model combined with lightweight RAG over an 18-entry verified FY 2025–26 knowledge base. It receives only anonymized totals when the user consents — never name, email, DOB, or passwords — cites official `incometax.gov.in` and Budget 2025–26 links, and degrades gracefully if Ollama is offline."*

### Step 10 — Generating a PDF Report
- **Action:** Open **Reports** (`/reports`), click **Generate PDF Report**, show **Report History** (`/reports/history`), and click **Download**.
- **Say:** *"Finally, users can generate a branded, multi-page PDF report powered by ReportLab containing every income line, Old vs New comparison, deductions, optimisation scenarios, warnings, disclaimers, and `Page X of Y` footers. Reports are saved with UUID filenames outside public folders and protected by owner-only access checks. Thank you — I'm happy to answer your questions!"*
