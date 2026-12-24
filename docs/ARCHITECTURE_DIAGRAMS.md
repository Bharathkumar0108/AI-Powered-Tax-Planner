# System Design Diagrams — Tax Saving Assistant

All diagrams are provided in editable **Mermaid** format. They render directly on GitHub, VS Code Markdown preview, and [mermaid.live](https://mermaid.live/).

---

## 1. Overall System Architecture

```mermaid
flowchart TB
    Browser["Web Browser (Desktop / Mobile)"]
    WSGI["Waitress / Gunicorn WSGI Server"]
    subgraph FlaskApp["Flask Application Factory (app/__init__.py)"]
        Headers["Security Headers / CSRF / ProxyFix / Rate Limiter"]
        Auth["auth blueprint (/register, /login, /logout, /profile, /dashboard)"]
        Income["income blueprint (/income, /income/view, /income/<id>)"]
        Deductions["deductions blueprint (/deductions, /deductions/dashboard)"]
        Tax["tax blueprint (/tax)"]
        AI["ai blueprint (/assistant, /assistant/chat)"]
        Reports["reports blueprint (/reports/*, PDF export & history)"]
    end
    subgraph Core["Deterministic Python Core (Decimal Arithmetic)"]
        Rules["tax_rules.py (FY 2025-26 / AY 2026-27)"]
        Calc["calculator.py & tax_utils.py"]
        DedLogic["deductions.py (80C/80D/80CCD/24b/HRA/80E/80G/80TTA/80TTB/80U/80DD)"]
        Opt["optimizer.py (Unused-Limit Simulations)"]
    end
    subgraph AIStack["Free-First AI & RAG Layer"]
        KB["knowledge_base.py (18 Verified Entries)"]
        Ret["retriever.py (Local Keyword/Section RAG)"]
        Ctx["context_builder.py (Anonymized Totals Only)"]
        Ollama["Local Ollama HTTP API (Optional)"]
    end
    DB[("SQLite / SQLAlchemy ORM\nPRAGMA foreign_keys=ON")]
    PDFStore[("instance/reports/\nUUID .pdf Files")]

    Browser -->|"HTTPS / HTTP"| WSGI --> Headers
    Headers --> Auth & Income & Deductions & Tax & AI & Reports
    Auth & Income & Deductions & AI & Reports --> DB
    Tax & Deductions & Reports --> Calc
    Calc --> Rules & DedLogic & Opt
    AI --> Ret --> KB
    AI --> Ctx --> Calc
    AI -->|"POST /api/chat (optional)"| Ollama
    Reports -->|"ReportLab"| PDFStore
```

---

## 2. Application Workflow

```mermaid
flowchart LR
    Start(["Open Application"]) --> Auth{"Logged In?"}
    Auth -->|"No"| RegLog["Register or Login"]
    RegLog --> Dash["Dashboard"]
    Auth -->|"Yes"| Dash
    Dash --> Inc["Enter Income Details\n(FY 2025-26)"]
    Inc --> Ded["Enter Deductions, NPS,\n24(b) & HRA"]
    Ded --> Calc["Calculate Tax\n(Old & New Regimes)"]
    Calc --> Opt["Review Optimisation\nScenarios"]
    Calc --> Chat["Ask AI Tax Assistant\n(Verified RAG)"]
    Calc --> Rep["Analytics Charts &\nDownload PDF Report"]
    Rep --> Hist["Report History\n(Paginated)"]
```

---

## 3. User Authentication Workflow

```mermaid
sequenceDiagram
    actor User
    participant Browser
    participant Auth as Flask Auth Blueprint
    participant Limiter as Rate Limiter (IP)
    participant DB as SQLite (users)

    User->>Browser: Submit Registration Form + CSRF Token
    Browser->>Auth: POST /register
    Auth->>Limiter: Check rate limit (20/60s)
    Limiter-->>Auth: Allowed
    Auth->>DB: Check unique email & insert hashed password
    DB-->>Auth: User created
    Auth-->>Browser: Redirect /login (success flash)

    User->>Browser: Submit Credentials + CSRF Token
    Browser->>Auth: POST /login
    Auth->>Limiter: Check rate limit
    Auth->>DB: Query user by normalized email
    Auth->>Auth: check_password_hash(stored_hash, input)
    alt Valid Credentials
        Auth-->>Browser: Set HttpOnly SameSite=Lax session cookie & redirect /dashboard
    else Invalid Credentials
        Auth-->>Browser: 401 Generic "Invalid email or password"
    end
```

---

## 4. Tax Calculation Workflow

```mermaid
flowchart TD
    In["Saved IncomeDetails + DeductionDetails"] --> Val["Validate Age (CBDT 28/2016)\n& Residential Status"]
    Val --> Gross["Compute Supported Ordinary Gross Income\n(Flag Rental/Capital Gains/PGBP if unconfigured)"]
    Gross --> HRA["Apply HRA Exemption Sec. 10(13A)\n(Old Regime Only)"]
    HRA --> Std["Apply Standard Deduction Sec. 16(ia)\nOld: Rs. 50,000 | New: Rs. 75,000"]
    Std --> HP["Apply House Property Sec. 24(a)/24(b)\n(Loss set-off Old only, max Rs. 2L)"]
    HP --> Ded["Apply Regime-Eligible Chapter VI-A\n(80C/80CCD/80D/80E/80G/80TTA/80TTB/80U/80DD)"]
    Ded --> R288A["Round Taxable Income (Sec. 288A)\nto nearest Rs. 10"]
    R288A --> Slabs["Apply Progressive Slabs\n(Decimal arithmetic)"]
    Slabs --> Rebate["Apply Section 87A Rebate\n(Residents only)"]
    Rebate --> MR["Apply Marginal Relief\n(New > Rs. 12L & Surcharge Thresholds)"]
    MR --> Sur["Apply Surcharge\n(Old max 37% | New max 25%)"]
    Sur --> Cess["Add 4% Health & Education Cess"]
    Cess --> R288B["Round Final Tax (Sec. 288B)\nto nearest Rs. 10"]
    R288B --> Out["Return RegimeResult Breakdown"]
```

---

## 5. AI Assistant and Local RAG Workflow

```mermaid
flowchart TD
    Q["Authenticated User Sends Question\n(POST /assistant/chat + X-CSRFToken)"] --> RL{"Rate Limit\n(15 req/60s)"}
    RL -->|"Exceeded"| E429["Return 429 Error"]
    RL -->|"OK"| Val["Validate Non-Empty & Length <= 1500\nStrip Control Chars"]
    Val --> Ret["Retrieve Top 4 Verified Entries\n(FY 2025-26 Knowledge Base)"]
    Val --> Consent{"Use My Saved\nTax Data?"}
    Consent -->|"Yes"| Ctx["Build Anonymized Deterministic Summary\n(No Name/Email/DOB/PAN/Aadhaar)"]
    Consent -->|"No"| Prompt["Assemble Delimited Prompt\n<<<VERIFIED_TAX_KNOWLEDGE>>>"]
    Ctx --> Prompt
    Ret --> Prompt
    Prompt --> LLM["Call Local Ollama (/api/chat)\nwith Educational System Prompt"]
    LLM -->|"Success"| Save["Save ChatMessage + Source Refs\nin SQLite"]
    Save --> Resp["Return Answer + Verified Source Chips\n+ Deterministic Optimisation Cards"]
    LLM -->|"Offline / Missing Model / Timeout"| Err["Return Graceful 503 / 504\n(App Continues Working)"]
```

---

## 6. Database Entity Relationship Diagram

```mermaid
erDiagram
    USERS ||--o{ INCOME_DETAILS : owns
    USERS ||--o{ DEDUCTION_DETAILS : owns
    USERS ||--o{ CONVERSATIONS : owns
    USERS ||--o{ TAX_REPORTS : owns
    CONVERSATIONS ||--o{ CHAT_MESSAGES : contains
    USERS ||--o{ CHAT_MESSAGES : owns

    USERS {
        int id PK
        string full_name
        string email UK
        string password_hash
        datetime created_at
        datetime updated_at
    }

    INCOME_DETAILS {
        int id PK
        int user_id FK
        string financial_year
        string full_name
        date date_of_birth
        string residential_status
        string employment_type
        numeric basic_salary
        numeric dearness_allowance
        numeric hra
        numeric special_allowance
        numeric other_allowances
        numeric annual_bonus
        numeric other_taxable_salary
        numeric savings_interest
        numeric fd_interest
        numeric rental_income
        numeric dividend_income
        numeric capital_gains
        numeric other_income
        datetime created_at
        datetime updated_at
    }

    DEDUCTION_DETAILS {
        int id PK
        int user_id FK
        string financial_year
        numeric ppf_elss_epf_lic_etc_80c
        numeric health_ins_and_preventive_80d
        numeric nps_80ccd_1_1b_2
        string hp_property_type
        numeric home_loan_interest
        numeric edu_loan_80e
        numeric donation_80g
        numeric savings_fd_80tta_80ttb
        string disability_80u_80dd
        numeric hra_inputs
        datetime created_at
        datetime updated_at
    }

    CONVERSATIONS {
        int id PK
        int user_id FK
        string title
        datetime created_at
        datetime updated_at
    }

    CHAT_MESSAGES {
        int id PK
        int conversation_id FK
        int user_id FK
        string role
        text content
        text sources_json
        datetime created_at
    }

    TAX_REPORTS {
        int id PK
        int user_id FK
        string financial_year
        string assessment_year
        string title
        string filename UK
        int file_size_bytes
        numeric old_regime_tax
        numeric new_regime_tax
        string lower_tax_regime
        boolean is_complete
        datetime created_at
    }
```

---

## 7. Old vs New Tax Regime Comparison Process

```mermaid
flowchart LR
    Input["TaxInput\n(Validated Decimals)"] --> Old["calculate_regime_tax('old')\nAge slabs, Rs.50K std ded,\nHRA + 80C/80D/NPS/24(b)/etc.,\n87A <= Rs.5L, max 37% surcharge"]
    Input --> New["calculate_regime_tax('new')\n7 slabs (0-30%), Rs.75K std ded,\n80CCD(2) 14% only,\n87A <= Rs.12L + MR, max 25% surcharge"]
    Old & New --> Cmp["Compare Final Tax\n(Sec. 288B Rounded)"]
    Cmp --> Complete{"Unsupported\nIncome Present?"}
    Complete -->|"No"| Def["Definitive Lower-Tax Regime\n+ Exact Difference + Explanation"]
    Complete -->|"Yes"| Prelim["Preliminary Comparison\n+ Warning Banner (No Final Claim)"]
```
