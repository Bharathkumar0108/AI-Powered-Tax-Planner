"""Structured, verified Indian Income Tax Knowledge Base for FY 2025-26 (AY 2026-27).

Stored independently of chatbot logic so future financial years can be updated
cleanly. Official sources:
- Income Tax Department of India: https://www.incometax.gov.in/
- Union Budget 2025-26 (Finance Act, 2025): https://www.indiabudget.gov.in/budget2025-26/
"""

from dataclasses import dataclass

INCOME_TAX_URL = "https://www.incometax.gov.in/"
BUDGET_2025_26_URL = "https://www.indiabudget.gov.in/budget2025-26/"
FY_LABEL = "FY 2025-26 (AY 2026-27)"


@dataclass(frozen=True)
class KnowledgeEntry:
    """Single verified tax rule entry used for lightweight local RAG retrieval."""

    id: str
    section: str
    title: str
    financial_year: str
    keywords: tuple[str, ...]
    explanation: str
    eligibility: str
    limits: str
    regime_applicability: str
    source_url: str

    def to_source_dict(self) -> dict:
        return {
            "id": self.id,
            "section": self.section,
            "title": self.title,
            "url": self.source_url,
            "financial_year": self.financial_year,
        }

    def format_for_prompt(self) -> str:
        return (
            f"[{self.section} - {self.title} | {self.financial_year}]\n"
            f"Explanation: {self.explanation}\n"
            f"Eligibility: {self.eligibility}\n"
            f"Limits: {self.limits}\n"
            f"Regime: {self.regime_applicability}\n"
            f"Source: {self.source_url}"
        )


TAX_KNOWLEDGE_BASE: tuple[KnowledgeEntry, ...] = (
    KnowledgeEntry(
        id="regime_comparison",
        section="Section 115BAC vs Old Regime",
        title="Old Tax Regime vs New Tax Regime",
        financial_year=FY_LABEL,
        keywords=("old regime", "new regime", "difference", "compare", "better", "default", "115bac"),
        explanation=(
            "The New Tax Regime (Section 115BAC) is the default regime for FY 2025-26 with lower slab rates "
            "and a higher Section 87A rebate threshold of ₹12,00,000, but it removes most Chapter VI-A deductions "
            "and HRA exemption. The Old Tax Regime retains higher slab rates along with deductions such as 80C, "
            "80D, 80CCD(1B), Section 24(b) self-occupied interest, and HRA exemption."
        ),
        eligibility="Individual taxpayers may choose between the default New Regime and opting into the Old Regime each year (subject to business-income rules).",
        limits="New Regime: Standard deduction ₹75,000 & 87A rebate up to ₹60,000. Old Regime: Standard deduction ₹50,000 & 87A rebate up to ₹12,500.",
        regime_applicability="Applies to comparison of both regimes.",
        source_url=BUDGET_2025_26_URL,
    ),
    KnowledgeEntry(
        id="new_regime_slabs",
        section="Section 115BAC",
        title="New Tax Regime Slabs (FY 2025-26)",
        financial_year=FY_LABEL,
        keywords=("new tax regime", "new slab", "slab", "rates", "115bac", "4 lakh", "12 lakh", "24 lakh"),
        explanation=(
            "Under the New Tax Regime for FY 2025-26: Up to ₹4,00,000: 0%; ₹4,00,001–₹8,00,000: 5%; "
            "₹8,00,001–₹12,00,000: 10%; ₹12,00,001–₹16,00,000: 15%; ₹16,00,001–₹20,00,000: 20%; "
            "₹20,00,001–₹24,00,000: 25%; Above ₹24,00,000: 30%. Same slabs apply to all ages."
        ),
        eligibility="Default regime for individual taxpayers in FY 2025-26.",
        limits="Basic exemption ₹4,00,000 regardless of age or residency; max surcharge capped at 25%.",
        regime_applicability="New Tax Regime only.",
        source_url=BUDGET_2025_26_URL,
    ),
    KnowledgeEntry(
        id="old_regime_slabs",
        section="First Schedule, Finance Act",
        title="Old Tax Regime Slabs (FY 2025-26)",
        financial_year=FY_LABEL,
        keywords=("old tax regime", "old slab", "senior citizen", "super senior", "2.5 lakh", "3 lakh", "5 lakh"),
        explanation=(
            "For residents below 60 (and all Non-Residents): Up to ₹2,50,000: 0%; ₹2,50,001–₹5,00,000: 5%; "
            "₹5,00,001–₹10,00,000: 20%; Above ₹10,00,000: 30%. Resident senior citizens (60–79) have ₹3,00,000 "
            "basic exemption; resident super senior citizens (80+) have ₹5,00,000 basic exemption."
        ),
        eligibility="Individual taxpayers who opt out of the default New Tax Regime.",
        limits="Basic exemption: ₹2,50,000 (<60/NR), ₹3,00,000 (resident 60–79), ₹5,00,000 (resident 80+).",
        regime_applicability="Old Tax Regime only.",
        source_url=INCOME_TAX_URL,
    ),
    KnowledgeEntry(
        id="standard_deduction",
        section="Section 16(ia)",
        title="Standard Deduction for Salaried Individuals",
        financial_year=FY_LABEL,
        keywords=("standard deduction", "salary", "75000", "50000", "16(ia)"),
        explanation=(
            "A flat deduction available directly against gross salary income without needing investment proofs. "
            "It cannot exceed gross salary."
        ),
        eligibility="Salaried employees and pensioners receiving salary/pension income.",
        limits="₹75,000 under the New Tax Regime; ₹50,000 under the Old Tax Regime.",
        regime_applicability="Both regimes (different amounts).",
        source_url=BUDGET_2025_26_URL,
    ),
    KnowledgeEntry(
        id="section_87a",
        section="Section 87A",
        title="Tax Rebate under Section 87A",
        financial_year=FY_LABEL,
        keywords=("87a", "rebate", "zero tax", "12 lakh", "12.75 lakh", "5 lakh", "60000", "12500"),
        explanation=(
            "Section 87A reduces income tax payable for eligible resident individuals whose total taxable income "
            "is within the threshold. Under the New Regime, ordinary-rate tax is reduced up to ₹60,000 for "
            "income up to ₹12,00,000 (so salaried income up to ₹12,75,000 after ₹75,000 standard deduction can "
            "have nil tax). It does not offset special-rate capital gains taxes."
        ),
        eligibility="Resident individuals only (not available to Non-Residents).",
        limits="New Regime: max ₹60,000 (income ≤ ₹12,00,000). Old Regime: max ₹12,500 (income ≤ ₹5,00,000).",
        regime_applicability="Both regimes (different thresholds and caps).",
        source_url=BUDGET_2025_26_URL,
    ),
    KnowledgeEntry(
        id="marginal_relief",
        section="Section 87A Proviso / Surcharge Provisions",
        title="Marginal Relief",
        financial_year=FY_LABEL,
        keywords=("marginal relief", "cliff", "12 lakh", "slightly above", "50 lakh", "1 crore", "2 crore"),
        explanation=(
            "Marginal relief prevents a sudden jump in tax when income slightly exceeds a threshold. "
            "Under the New Tax Regime for FY 2025-26, if taxable income is slightly above ₹12,00,000, "
            "income tax before cess is capped at the amount of income earned above ₹12,00,000. "
            "Surcharge marginal relief similarly applies just above ₹50L, ₹1Cr, ₹2Cr (and ₹5Cr in Old Regime)."
        ),
        eligibility="Resident individuals just above ₹12,00,000 (New Regime 87A) or taxpayers just above surcharge thresholds.",
        limits="Caps incremental tax (before 4% cess) at the income exceeding the threshold.",
        regime_applicability="87A marginal relief: New Regime only. Surcharge marginal relief: Both regimes.",
        source_url=BUDGET_2025_26_URL,
    ),
    KnowledgeEntry(
        id="section_80c",
        section="Section 80C / 80CCE",
        title="Section 80C Investments & Combined Limit",
        financial_year=FY_LABEL,
        keywords=("80c", "ppf", "epf", "elss", "lic", "tuition", "home loan principal", "1.5 lakh", "80cce"),
        explanation=(
            "Section 80C provides a deduction for qualifying savings and payments such as PPF, EPF, ELSS mutual funds, "
            "life insurance premiums, eligible children's tuition fees, and home loan principal repayment."
        ),
        eligibility="Individuals and HUFs opting for the Old Tax Regime.",
        limits="Combined ceiling of ₹1,50,000 per financial year across Sections 80C, 80CCC, and 80CCD(1).",
        regime_applicability="Old Tax Regime only (not allowed under New Tax Regime).",
        source_url=INCOME_TAX_URL,
    ),
    KnowledgeEntry(
        id="section_80d",
        section="Section 80D",
        title="Health Insurance Premiums & Preventive Check-ups",
        financial_year=FY_LABEL,
        keywords=("80d", "health insurance", "mediclaim", "preventive checkup", "parents", "5000", "25000", "50000"),
        explanation=(
            "Section 80D allows deductions for medical insurance premiums for self, spouse, dependent children, "
            "and parents, plus preventive health check-ups within the overall cap. Insurance premiums must be paid "
            "via non-cash modes; preventive check-ups up to ₹5,000 overall may be paid in cash."
        ),
        eligibility="Individuals opting for the Old Tax Regime with eligible non-cash insurance payments.",
        limits="Self/family: ₹25,000 (₹50,000 if senior). Parents: ₹25,000 (₹50,000 if senior). Preventive check-up: ₹5,000 overall inside these caps.",
        regime_applicability="Old Tax Regime only (not allowed under New Tax Regime).",
        source_url=INCOME_TAX_URL,
    ),
    KnowledgeEntry(
        id="section_80ccd",
        section="Section 80CCD(1), 80CCD(1B) & 80CCD(2)",
        title="National Pension System (NPS) Deductions",
        financial_year=FY_LABEL,
        keywords=("80ccd", "nps", "pension", "80ccd(1)", "80ccd(1b)", "80ccd(2)", "employer nps", "14%", "50000"),
        explanation=(
            "NPS contributions have three sub-sections: 80CCD(1) covers employee contributions (capped at 10% of "
            "Basic+DA for salaried / 20% of GTI for non-salaried, inside the ₹1.5L Section 80CCE cap); "
            "80CCD(1B) allows an additional voluntary contribution up to ₹50,000; 80CCD(2) covers employer "
            "contributions and is one of the few deductions allowed under the New Tax Regime."
        ),
        eligibility="80CCD(1) and 80CCD(1B): Old Regime individuals. 80CCD(2): Salaried employees with employer NPS contribution.",
        limits="80CCD(1B): ₹50,000 (Old). 80CCD(2): 14% of Basic+DA under New Regime (all employees); 14% govt / 10% private under Old Regime; subject to ₹7.5L employer retiral pool.",
        regime_applicability="80CCD(1)/(1B): Old only. 80CCD(2): Both regimes.",
        source_url=BUDGET_2025_26_URL,
    ),
    KnowledgeEntry(
        id="section_24b",
        section="Section 24(b) & 24(a)",
        title="Home Loan Interest & House Property Rules",
        financial_year=FY_LABEL,
        keywords=("24b", "24(b)", "home loan", "interest", "self-occupied", "let-out", "house property", "2 lakh", "30000"),
        explanation=(
            "For self-occupied property under the Old Regime, home loan interest is deductible up to ₹2,00,000 "
            "for acquisition/construction loans sanctioned on/after 1 April 1999 and completed within 5 years "
            "(otherwise ₹30,000). For let-out property, Net Annual Value (rent minus municipal taxes) receives "
            "a 30% standard deduction under Section 24(a) before deducting home loan interest."
        ),
        eligibility="Taxpayers owning eligible self-occupied or let-out property with a qualifying housing loan.",
        limits="Self-occupied: ₹2,00,000 or ₹30,000 (Old only). Let-out loss set-off against other heads: max ₹2,00,000 (Old only; ₹0 set-off in New Regime).",
        regime_applicability="Self-occupied interest and house-property loss set-off: Old Tax Regime only.",
        source_url=INCOME_TAX_URL,
    ),
    KnowledgeEntry(
        id="section_80e",
        section="Section 80E",
        title="Education Loan Interest Deduction",
        financial_year=FY_LABEL,
        keywords=("80e", "education loan", "student loan", "higher education"),
        explanation=(
            "Allows deduction for interest paid on a loan taken from an approved financial institution or "
            "charitable institution for higher education of self, spouse, or children (principal is not covered)."
        ),
        eligibility="Individuals opting for the Old Tax Regime; available for up to 8 assessment years starting from the year repayment begins.",
        limits="No statutory monetary ceiling on eligible interest paid.",
        regime_applicability="Old Tax Regime only.",
        source_url=INCOME_TAX_URL,
    ),
    KnowledgeEntry(
        id="section_80g",
        section="Section 80G",
        title="Donations to Eligible Funds & Charities",
        financial_year=FY_LABEL,
        keywords=("80g", "donation", "charity", "cash 2000", "10be", "agi"),
        explanation=(
            "Provides 100% or 50% deduction for donations to approved funds/institutions, with or without a "
            "10% Adjusted Gross Total Income qualifying limit depending on the fund category."
        ),
        eligibility="Individuals opting for the Old Tax Regime with valid donation receipts; cash donations above ₹2,000 are disallowed.",
        limits="Depends on category (100%/50%, with/without 10% AGI limit). Cash cap: ₹2,000.",
        regime_applicability="Old Tax Regime only.",
        source_url=INCOME_TAX_URL,
    ),
    KnowledgeEntry(
        id="section_80tta",
        section="Section 80TTA",
        title="Savings Account Interest Deduction",
        financial_year=FY_LABEL,
        keywords=("80tta", "savings interest", "bank interest", "10000"),
        explanation=(
            "Allows non-senior individuals to deduct interest earned on savings accounts with banks, "
            "co-operative banks, or post offices. Fixed deposit interest is NOT covered under 80TTA."
        ),
        eligibility="Individuals below 60 years (and HUFs) opting for the Old Tax Regime.",
        limits="Up to ₹10,000 per financial year. Cannot be claimed together with Section 80TTB.",
        regime_applicability="Old Tax Regime only.",
        source_url=INCOME_TAX_URL,
    ),
    KnowledgeEntry(
        id="section_80ttb",
        section="Section 80TTB",
        title="Senior Citizen Deposit Interest Deduction",
        financial_year=FY_LABEL,
        keywords=("80ttb", "senior citizen interest", "fd interest", "fixed deposit", "50000"),
        explanation=(
            "Allows resident senior citizens (60+) to deduct interest earned on savings accounts, fixed deposits, "
            "and recurring deposits held with banks, co-operative banks, or post offices."
        ),
        eligibility="Resident senior citizens aged 60 or above opting for the Old Tax Regime.",
        limits="Up to ₹50,000 per financial year. Mutually exclusive with Section 80TTA.",
        regime_applicability="Old Tax Regime only.",
        source_url=INCOME_TAX_URL,
    ),
    KnowledgeEntry(
        id="hra_exemption",
        section="Section 10(13A)",
        title="House Rent Allowance (HRA) Exemption",
        financial_year=FY_LABEL,
        keywords=("hra", "house rent allowance", "rent paid", "metro", "non-metro", "10(13a)"),
        explanation=(
            "Salaried employees receiving HRA and paying actual rent can exempt the LEAST of three amounts: "
            "(1) Actual HRA received, (2) Rent paid minus 10% of Basic + DA, or "
            "(3) 50% of Basic + DA (Delhi, Mumbai, Kolkata, Chennai) or 40% (other cities)."
        ),
        eligibility="Salaried employees who receive HRA and actually pay rent under the Old Tax Regime.",
        limits="Least of the three statutory components; cannot exceed actual HRA received.",
        regime_applicability="Old Tax Regime only (not available under New Tax Regime).",
        source_url=INCOME_TAX_URL,
    ),
    KnowledgeEntry(
        id="cess",
        section="Finance Act Cess",
        title="Health and Education Cess (4%)",
        financial_year=FY_LABEL,
        keywords=("cess", "health and education cess", "4%", "4 percent"),
        explanation=(
            "A flat 4% Health and Education Cess is levied on income tax payable plus applicable surcharge "
            "(after Section 87A rebate and marginal relief) under both regimes."
        ),
        eligibility="Applies to all taxpayers with positive tax liability after rebate/relief.",
        limits="4% of (tax + surcharge).",
        regime_applicability="Both regimes.",
        source_url=BUDGET_2025_26_URL,
    ),
    KnowledgeEntry(
        id="surcharge",
        section="Finance Act Surcharge Schedule",
        title="Surcharge Rates & Regime Caps",
        financial_year=FY_LABEL,
        keywords=("surcharge", "50 lakh", "1 crore", "2 crore", "5 crore", "25%", "37%"),
        explanation=(
            "Surcharge applies as a percentage of income tax when total taxable income exceeds ₹50,00,000: "
            "10% (>₹50L–₹1Cr), 15% (>₹1Cr–₹2Cr), 25% (>₹2Cr–₹5Cr), and 37% (>₹5Cr under Old Regime only). "
            "The New Tax Regime caps the maximum surcharge at 25%."
        ),
        eligibility="High-income taxpayers with taxable income above ₹50,00,000.",
        limits="Max surcharge 25% (New Regime) vs 37% (Old Regime); marginal relief applies at each threshold.",
        regime_applicability="Both regimes (different top cap).",
        source_url=BUDGET_2025_26_URL,
    ),
    KnowledgeEntry(
        id="reduce_tax_overview",
        section="Tax Planning Principles",
        title="Legal Ways to Reduce Taxable Income",
        financial_year=FY_LABEL,
        keywords=("reduce", "save tax", "legally", "lower tax", "optimise", "optimize", "tips"),
        explanation=(
            "Legal tax reduction depends on which regime gives you the lower tax. Under the New Tax Regime, "
            "the primary lever is employer NPS contribution under Section 80CCD(2) (up to 14% of Basic+DA) plus "
            "the ₹75,000 standard deduction and ₹12L Section 87A rebate. Under the Old Tax Regime, eligible "
            "deductions include Section 80C (₹1.5L), 80CCD(1B) (₹50K), 80D, 80CCD(2), HRA (10(13A)), 24(b), "
            "80E, 80G, 80TTA/80TTB, 80U, and 80DD. Investments should always suit your risk, liquidity, and goals."
        ),
        eligibility="Depends on taxpayer category, regime selected, and statutory eligibility conditions.",
        limits="Subject to each individual section's statutory cap and payment-mode rules.",
        regime_applicability="Varies by section.",
        source_url=INCOME_TAX_URL,
    ),
)
