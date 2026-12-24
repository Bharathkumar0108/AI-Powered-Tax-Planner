"""Authoritative Indian Income Tax rules for FY 2025-26 (AY 2026-27).

All rates, slabs, thresholds, and deduction limits are centralized here so
calculation logic remains completely decoupled from statutory constants.

Official references:
- Income Tax Department of India: https://www.incometax.gov.in/
- Union Budget 2025-26 (Finance Act, 2025): https://www.indiabudget.gov.in/budget2025-26/
- Section 115BAC (New Tax Regime), Section 87A (Rebate), Sections 288A/288B (Rounding)
- Section 80CCD(2) (14% private-sector parity under New Regime, Finance (No. 2) Act, 2024)
- CBDT Circular No. 28/2016 (age reckoning for individuals born on 1 April)
"""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

FINANCIAL_YEAR = "FY 2025-26"
ASSESSMENT_YEAR = "AY 2026-27"
FY_END_DATE = date(2026, 3, 31)

OFFICIAL_SOURCES = {
    "Income Tax Department": "https://www.incometax.gov.in/",
    "Union Budget 2025-26": "https://www.indiabudget.gov.in/budget2025-26/",
}


@dataclass(frozen=True)
class TaxSlab:
    """Progressive income tax slab with inclusive lower? No: (lower_exclusive, upper_inclusive]."""

    lower: Decimal
    upper: Decimal | None  # None indicates no upper limit
    rate: Decimal


@dataclass(frozen=True)
class SurchargeTier:
    """Surcharge band applying to taxable income above threshold up to upper limit."""

    lower: Decimal
    upper: Decimal | None
    rate: Decimal


# ---------------------------------------------------------------------------
# New Tax Regime - Section 115BAC (Default Regime, FY 2025-26 / AY 2026-27)
# ---------------------------------------------------------------------------
NEW_REGIME_SLABS: tuple[TaxSlab, ...] = (
    TaxSlab(Decimal("0"), Decimal("400000"), Decimal("0.00")),
    TaxSlab(Decimal("400000"), Decimal("800000"), Decimal("0.05")),
    TaxSlab(Decimal("800000"), Decimal("1200000"), Decimal("0.10")),
    TaxSlab(Decimal("1200000"), Decimal("1600000"), Decimal("0.15")),
    TaxSlab(Decimal("1600000"), Decimal("2000000"), Decimal("0.20")),
    TaxSlab(Decimal("2000000"), Decimal("2400000"), Decimal("0.25")),
    TaxSlab(Decimal("2400000"), None, Decimal("0.30")),
)

NEW_REGIME_STANDARD_DEDUCTION = Decimal("75000")
NEW_REGIME_87A_INCOME_LIMIT = Decimal("1200000")
NEW_REGIME_87A_MAX_REBATE = Decimal("60000")
NEW_REGIME_87A_MARGINAL_RELIEF = True

NEW_REGIME_SURCHARGE_TIERS: tuple[SurchargeTier, ...] = (
    SurchargeTier(Decimal("5000000"), Decimal("10000000"), Decimal("0.10")),
    SurchargeTier(Decimal("10000000"), Decimal("20000000"), Decimal("0.15")),
    SurchargeTier(Decimal("20000000"), None, Decimal("0.25")),
)

# ---------------------------------------------------------------------------
# Old Tax Regime - Individual (FY 2025-26 / AY 2026-27)
# ---------------------------------------------------------------------------
OLD_REGIME_SLABS_BELOW_60: tuple[TaxSlab, ...] = (
    TaxSlab(Decimal("0"), Decimal("250000"), Decimal("0.00")),
    TaxSlab(Decimal("250000"), Decimal("500000"), Decimal("0.05")),
    TaxSlab(Decimal("500000"), Decimal("1000000"), Decimal("0.20")),
    TaxSlab(Decimal("1000000"), None, Decimal("0.30")),
)

OLD_REGIME_SLABS_SENIOR_60_79: tuple[TaxSlab, ...] = (
    TaxSlab(Decimal("0"), Decimal("300000"), Decimal("0.00")),
    TaxSlab(Decimal("300000"), Decimal("500000"), Decimal("0.05")),
    TaxSlab(Decimal("500000"), Decimal("1000000"), Decimal("0.20")),
    TaxSlab(Decimal("1000000"), None, Decimal("0.30")),
)

OLD_REGIME_SLABS_SUPER_SENIOR_80_PLUS: tuple[TaxSlab, ...] = (
    TaxSlab(Decimal("0"), Decimal("500000"), Decimal("0.00")),
    TaxSlab(Decimal("500000"), Decimal("1000000"), Decimal("0.20")),
    TaxSlab(Decimal("1000000"), None, Decimal("0.30")),
)

OLD_REGIME_STANDARD_DEDUCTION = Decimal("50000")
OLD_REGIME_87A_INCOME_LIMIT = Decimal("500000")
OLD_REGIME_87A_MAX_REBATE = Decimal("12500")
OLD_REGIME_87A_MARGINAL_RELIEF = False

OLD_REGIME_SURCHARGE_TIERS: tuple[SurchargeTier, ...] = (
    SurchargeTier(Decimal("5000000"), Decimal("10000000"), Decimal("0.10")),
    SurchargeTier(Decimal("10000000"), Decimal("20000000"), Decimal("0.15")),
    SurchargeTier(Decimal("20000000"), Decimal("50000000"), Decimal("0.25")),
    SurchargeTier(Decimal("50000000"), None, Decimal("0.37")),
)

# ---------------------------------------------------------------------------
# Health & Education Cess
# ---------------------------------------------------------------------------
HEALTH_EDUCATION_CESS_RATE = Decimal("0.04")

# ---------------------------------------------------------------------------
# Statutory Deduction Limits
# ---------------------------------------------------------------------------
LIMIT_80C_COMBINED = Decimal("150000")  # Section 80CCE (80C + 80CCC + 80CCD(1))
LIMIT_80CCD_1B = Decimal("50000")
RATE_80CCD_1_SALARIED = Decimal("0.10")
RATE_80CCD_1_NON_SALARIED = Decimal("0.20")
LIMIT_80D_SELF_BELOW_60 = Decimal("25000")
LIMIT_80D_SELF_SENIOR = Decimal("50000")
LIMIT_80D_PARENTS_BELOW_60 = Decimal("25000")
LIMIT_80D_PARENTS_SENIOR = Decimal("50000")
LIMIT_80D_PREVENTIVE_OVERALL = Decimal("5000")
LIMIT_24B_SELF_OCCUPIED = Decimal("200000")
LIMIT_24B_SELF_OCCUPIED_REDUCED = Decimal("30000")
SECTION_24B_CUTOFF_DATE = date(1999, 4, 1)
SECTION_24A_STANDARD_DEDUCTION_RATE = Decimal("0.30")
LIMIT_HP_LOSS_SETOFF_OLD = Decimal("200000")
LIMIT_80G_CASH = Decimal("2000")
RATE_80G_QUALIFYING_LIMIT = Decimal("0.10")
LIMIT_80U_NORMAL = Decimal("75000")
LIMIT_80U_SEVERE = Decimal("125000")
LIMIT_80DD_NORMAL = Decimal("75000")
LIMIT_80DD_SEVERE = Decimal("125000")
LIMIT_80TTA = Decimal("10000")
LIMIT_80TTB = Decimal("50000")
RATE_80CCD_2_GOVT = Decimal("0.14")
RATE_80CCD_2_PRIVATE_OLD = Decimal("0.10")
RATE_80CCD_2_PRIVATE_NEW = Decimal("0.14")
LIMIT_EMPLOYER_RETIRAL_POOL = Decimal("750000")  # Section 17(2)(vii)

# Section 10(13A) HRA Exemption Rules
HRA_METRO_RATE = Decimal("0.50")
HRA_NON_METRO_RATE = Decimal("0.40")
HRA_RENT_EXCESS_RATE = Decimal("0.10")

# Residential statuses considered "resident in India" under Section 6 for Section 87A
RESIDENT_STATUSES_FOR_87A = frozenset(
    {"Resident", "Resident but Not Ordinarily Resident"}
)
