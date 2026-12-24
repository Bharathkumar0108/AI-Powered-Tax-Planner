"""Unit and integration tests for Phase 4 Indian Income Tax Calculation Engine (FY 2025-26)."""

import re
from datetime import date
from decimal import Decimal

import pytest

from app import create_app
from app.tax.calculator import TaxInput, calculate_regime_tax, compare_regimes
from app.tax.deductions import DeductionInput
from app.tax.tax_utils import calculate_age_for_fy, round_to_nearest_10


def _extract_csrf_token(html: str) -> str:
    match = re.search(r'name="csrf_token"[^>]*value="([^"]+)"', html)
    assert match, "CSRF token not found"
    return match.group(1)


# ---------------------------------------------------------------------------
# 1. Zero income & below basic exemption limit
# ---------------------------------------------------------------------------
def test_zero_income_both_regimes():
    inp = TaxInput(
        date_of_birth=date(1992, 6, 15),
        residential_status="Resident",
        employment_type="Salaried",
    )
    comp = compare_regimes(inp)
    assert comp.old_regime.final_tax == Decimal("0.00")
    assert comp.new_regime.final_tax == Decimal("0.00")
    assert comp.old_regime.standard_deduction == Decimal("0.00")
    assert comp.new_regime.standard_deduction == Decimal("0.00")
    assert comp.lower_tax_regime == "equal"
    assert comp.is_complete is True


def test_income_below_basic_exemption_limit():
    inp_old = TaxInput(
        date_of_birth=date(1990, 1, 1),
        residential_status="Resident",
        employment_type="Other",
        other_income=Decimal("250000"),
    )
    assert calculate_regime_tax(inp_old, "old").final_tax == Decimal("0.00")

    inp_new = TaxInput(
        date_of_birth=date(1990, 1, 1),
        residential_status="Resident",
        employment_type="Other",
        other_income=Decimal("400000"),
    )
    assert calculate_regime_tax(inp_new, "new").final_tax == Decimal("0.00")


# ---------------------------------------------------------------------------
# 2 & 3. Slab boundaries and just above each boundary (New Regime, Non-Resident
#    so raw slab tax is visible without Section 87A masking)
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("income", "expected_slab_tax", "expected_final"),
    [
        (Decimal("400000"), Decimal("0.00"), Decimal("0.00")),
        (Decimal("400010"), Decimal("0.50"), Decimal("0.00")),
        (Decimal("800000"), Decimal("20000.00"), Decimal("20800.00")),
        (Decimal("800010"), Decimal("20001.00"), Decimal("20800.00")),
        (Decimal("1200000"), Decimal("60000.00"), Decimal("62400.00")),
        (Decimal("1200010"), Decimal("60001.50"), Decimal("62400.00")),
        (Decimal("1600000"), Decimal("120000.00"), Decimal("124800.00")),
        (Decimal("1600010"), Decimal("120002.00"), Decimal("124800.00")),
        (Decimal("2000000"), Decimal("200000.00"), Decimal("208000.00")),
        (Decimal("2000010"), Decimal("200002.50"), Decimal("208000.00")),
        (Decimal("2400000"), Decimal("300000.00"), Decimal("312000.00")),
        (Decimal("2500000"), Decimal("330000.00"), Decimal("343200.00")),
    ],
)
def test_new_regime_slab_boundaries(income, expected_slab_tax, expected_final):
    inp = TaxInput(
        date_of_birth=date(1990, 5, 10),
        residential_status="Non-Resident",
        employment_type="Other",
        other_income=income,
    )
    res = calculate_regime_tax(inp, "new")
    assert res.tax_before_rebate == expected_slab_tax
    assert res.final_tax == expected_final


# ---------------------------------------------------------------------------
# 4. New regime calculation with Standard Deduction & 87A
# ---------------------------------------------------------------------------
def test_new_regime_salaried_1275000_zero_tax():
    inp = TaxInput(
        date_of_birth=date(1993, 3, 12),
        residential_status="Resident",
        employment_type="Salaried",
        gross_salary=Decimal("1275000"),
    )
    res = calculate_regime_tax(inp, "new")
    assert res.standard_deduction == Decimal("75000.00")
    assert res.taxable_income == Decimal("1200000.00")
    assert res.tax_before_rebate == Decimal("60000.00")
    assert res.rebate_87a == Decimal("60000.00")
    assert res.final_tax == Decimal("0.00")


# ---------------------------------------------------------------------------
# 5, 6, 7. Old regime: Below 60, Senior (60-79), Super Senior (80+)
# ---------------------------------------------------------------------------
def test_old_regime_below_60():
    inp = TaxInput(
        date_of_birth=date(1990, 7, 20),
        residential_status="Resident",
        employment_type="Other",
        other_income=Decimal("1000000"),
    )
    res = calculate_regime_tax(inp, "old")
    assert res.tax_before_rebate == Decimal("112500.00")
    assert res.health_education_cess == Decimal("4500.00")
    assert res.final_tax == Decimal("117000.00")


def test_old_regime_senior_citizen():
    # Born 1 April 1966 -> turns 60 on 31 March 2026 (CBDT Circular 28/2016)
    assert calculate_age_for_fy(date(1966, 4, 1)) == 60
    inp = TaxInput(
        date_of_birth=date(1966, 4, 1),
        residential_status="Resident",
        employment_type="Other",
        other_income=Decimal("1000000"),
    )
    res = calculate_regime_tax(inp, "old")
    assert res.tax_before_rebate == Decimal("110000.00")
    assert res.health_education_cess == Decimal("4400.00")
    assert res.final_tax == Decimal("114400.00")


def test_old_regime_super_senior_citizen():
    inp = TaxInput(
        date_of_birth=date(1945, 2, 10),
        residential_status="Resident",
        employment_type="Other",
        other_income=Decimal("1000000"),
    )
    res = calculate_regime_tax(inp, "old")
    assert res.tax_before_rebate == Decimal("100000.00")
    assert res.health_education_cess == Decimal("4000.00")
    assert res.final_tax == Decimal("104000.00")


def test_non_resident_senior_gets_below_60_limit():
    inp = TaxInput(
        date_of_birth=date(1950, 1, 1),
        residential_status="Non-Resident",
        employment_type="Other",
        other_income=Decimal("1000000"),
    )
    res = calculate_regime_tax(inp, "old")
    assert res.tax_before_rebate == Decimal("112500.00")
    assert res.rebate_87a == Decimal("0.00")


# ---------------------------------------------------------------------------
# 8. Standard deduction capping
# ---------------------------------------------------------------------------
def test_standard_deduction_capped_at_salary():
    inp = TaxInput(
        date_of_birth=date(1995, 8, 5),
        residential_status="Resident",
        employment_type="Salaried",
        gross_salary=Decimal("40000"),
    )
    old_res = calculate_regime_tax(inp, "old")
    new_res = calculate_regime_tax(inp, "new")
    assert old_res.standard_deduction == Decimal("40000.00")
    assert new_res.standard_deduction == Decimal("40000.00")
    assert old_res.taxable_income == Decimal("0.00")
    assert new_res.taxable_income == Decimal("0.00")


# ---------------------------------------------------------------------------
# 9. Section 80C combined cap & regime restrictions (plus 80CCD(2), 80D, 80TTA/80TTB)
# ---------------------------------------------------------------------------
def test_deduction_caps_and_new_regime_restrictions():
    claims = DeductionInput(
        section_80c=Decimal("180000"),
        section_80ccc=Decimal("20000"),
        section_80ccd_1b=Decimal("70000"),
        section_80ccd_2=Decimal("100000"),
        is_govt_employee=False,
        section_80d_self_family=Decimal("35000"),
        section_80d_parents=Decimal("60000"),
        parents_senior=True,
        section_24b_self_occupied_interest=Decimal("250000"),
        section_80tta_or_80ttb_savings_interest=Decimal("15000"),
        section_80g_eligible_donation=Decimal("10000"),
    )
    inp = TaxInput(
        date_of_birth=date(1990, 5, 1),
        residential_status="Resident",
        employment_type="Salaried",
        gross_salary=Decimal("1500000"),
        salary_basic_plus_da=Decimal("800000"),
        savings_interest=Decimal("20000"),
        deduction_claims=claims,
    )

    old_res = calculate_regime_tax(inp, "old")
    # 80C+80CCC capped at 1.5L, 80CCD(1B) at 50k, 80CCD(2) private old 10% of 8L = 80k,
    # 80D self 25k + senior parents 50k = 75k, 24(b) 2L, 80TTA 10k, unverified 80G excluded.
    assert old_res.other_deductions == Decimal("565000.00")

    new_res = calculate_regime_tax(inp, "new")
    # New regime allows ONLY 80CCD(2) at 14% of 8L = 1,12,000 -> claim 1,00,000 allowed!
    assert new_res.other_deductions == Decimal("100000.00")


# ---------------------------------------------------------------------------
# 10 & 11. Section 87A old and new regime rebates
# ---------------------------------------------------------------------------
def test_section_87a_old_regime_rebate_boundary():
    eligible = TaxInput(
        date_of_birth=date(1992, 1, 1),
        residential_status="Resident",
        employment_type="Other",
        other_income=Decimal("500000"),
    )
    res_el = calculate_regime_tax(eligible, "old")
    assert res_el.tax_before_rebate == Decimal("12500.00")
    assert res_el.rebate_87a == Decimal("12500.00")
    assert res_el.final_tax == Decimal("0.00")

    above = TaxInput(
        date_of_birth=date(1992, 1, 1),
        residential_status="Resident",
        employment_type="Other",
        other_income=Decimal("500100"),
    )
    res_ab = calculate_regime_tax(above, "old")
    assert res_ab.rebate_87a == Decimal("0.00")
    assert res_ab.marginal_relief_87a == Decimal("0.00")
    assert res_ab.tax_before_rebate == Decimal("12520.00")
    assert res_ab.final_tax == Decimal("13020.00")


def test_section_87a_new_regime_rebate():
    inp = TaxInput(
        date_of_birth=date(1992, 1, 1),
        residential_status="Resident",
        employment_type="Other",
        other_income=Decimal("1200000"),
    )
    res = calculate_regime_tax(inp, "new")
    assert res.tax_before_rebate == Decimal("60000.00")
    assert res.rebate_87a == Decimal("60000.00")
    assert res.final_tax == Decimal("0.00")


# ---------------------------------------------------------------------------
# 12. New regime marginal relief around ₹12 lakh & surcharge marginal relief
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("income", "expected_mr", "expected_cess", "expected_final"),
    [
        (Decimal("1210000"), Decimal("51500.00"), Decimal("400.00"), Decimal("10400.00")),
        (Decimal("1270000"), Decimal("500.00"), Decimal("2800.00"), Decimal("72800.00")),
        (Decimal("1275000"), Decimal("0.00"), Decimal("2850.00"), Decimal("74100.00")),
    ],
)
def test_new_regime_marginal_relief_above_12_lakh(income, expected_mr, expected_cess, expected_final):
    inp = TaxInput(
        date_of_birth=date(1992, 1, 1),
        residential_status="Resident",
        employment_type="Other",
        other_income=income,
    )
    res = calculate_regime_tax(inp, "new")
    assert res.marginal_relief_87a == expected_mr
    assert res.health_education_cess == expected_cess
    assert res.final_tax == expected_final


def test_surcharge_and_marginal_relief_above_50_lakh():
    inp = TaxInput(
        date_of_birth=date(1988, 1, 1),
        residential_status="Resident",
        employment_type="Other",
        other_income=Decimal("5010000"),
    )
    res = calculate_regime_tax(inp, "new")
    assert res.surcharge_rate == Decimal("0.10")
    assert res.surcharge_before_relief == Decimal("108300.00")
    assert res.surcharge_marginal_relief == Decimal("101300.00")
    assert res.tax_before_cess == Decimal("1090000.00")
    assert res.health_education_cess == Decimal("43600.00")
    assert res.final_tax == Decimal("1133600.00")


# ---------------------------------------------------------------------------
# 13. Health & Education Cess verification
# ---------------------------------------------------------------------------
def test_health_education_cess_4_percent():
    inp = TaxInput(
        date_of_birth=date(1990, 1, 1),
        residential_status="Resident",
        employment_type="Other",
        other_income=Decimal("1600000"),
    )
    res = calculate_regime_tax(inp, "new")
    assert res.tax_before_cess == Decimal("120000.00")
    assert res.health_education_cess == Decimal("4800.00")
    assert res.final_tax == Decimal("124800.00")


# ---------------------------------------------------------------------------
# 15. Invalid negative income
# ---------------------------------------------------------------------------
def test_invalid_negative_income_rejected():
    inp = TaxInput(
        date_of_birth=date(1990, 1, 1),
        residential_status="Resident",
        employment_type="Salaried",
        gross_salary=Decimal("-100"),
    )
    with pytest.raises(ValueError, match="cannot be negative"):
        calculate_regime_tax(inp, "new")


# ---------------------------------------------------------------------------
# 16. Unsupported income categories flagged clearly
# ---------------------------------------------------------------------------
def test_unsupported_income_categories_flagged():
    inp = TaxInput(
        date_of_birth=date(1990, 1, 1),
        residential_status="Resident",
        employment_type="Salaried",
        gross_salary=Decimal("1000000"),
        rental_income=Decimal("180000"),
        capital_gains=Decimal("50000"),
    )
    comp = compare_regimes(inp)
    assert comp.is_complete is False
    assert comp.definitive_recommendation is False
    assert "Rental / House Property Income" in comp.unsupported_categories
    assert "Capital Gains (Special Rates)" in comp.unsupported_categories
    # Rental & Capital Gains must NOT be folded into ordinary-rate gross income
    assert comp.new_regime.gross_income == Decimal("1000000.00")
    assert comp.old_regime.gross_income == Decimal("1000000.00")


# ---------------------------------------------------------------------------
# 17. Old vs New regime comparison
# ---------------------------------------------------------------------------
def test_old_vs_new_regime_comparison():
    inp = TaxInput(
        date_of_birth=date(1990, 1, 1),
        residential_status="Resident",
        employment_type="Salaried",
        gross_salary=Decimal("1500000"),
    )
    comp = compare_regimes(inp)
    # Old: 15L - 50k = 14.5L -> 1,12,500 + 30% of 4.5L (1,35,000) = 2,47,500 * 1.04 = 2,57,400
    # New: 15L - 75k = 14.25L -> 60,000 + 15% of 2.25L (33,750) = 93,750 * 1.04 = 97,500
    assert comp.old_regime.final_tax == Decimal("257400.00")
    assert comp.new_regime.final_tax == Decimal("97500.00")
    assert comp.lower_tax_regime == "new"
    assert comp.tax_difference == Decimal("159900.00")
    assert comp.definitive_recommendation is True


# ---------------------------------------------------------------------------
# 18. Statutory rounding (Sections 288A & 288B)
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (Decimal("0.00"), Decimal("0.00")),
        (Decimal("124.99"), Decimal("120.00")),
        (Decimal("125.00"), Decimal("130.00")),
        (Decimal("125.99"), Decimal("130.00")),
        (Decimal("1200004.90"), Decimal("1200000.00")),
        (Decimal("1200005.10"), Decimal("1200010.00")),
    ],
)
def test_section_288a_288b_rounding(raw, expected):
    assert round_to_nearest_10(raw) == expected


# ---------------------------------------------------------------------------
# Flask route integration tests for /tax
# ---------------------------------------------------------------------------
def test_tax_route_requires_login():
    app = create_app("testing")
    client = app.test_client()
    resp = client.get("/tax")
    assert resp.status_code == 302
    assert "/login" in resp.headers["Location"]


def test_tax_route_calculates_from_saved_income():
    app = create_app("testing")
    client = app.test_client()

    reg_token = _extract_csrf_token(client.get("/register").get_data(as_text=True))
    client.post(
        "/register",
        data={
            "csrf_token": reg_token,
            "full_name": "Karan Mehta",
            "email": "karan@example.com",
            "password": "Strong@Password1",
            "confirm_password": "Strong@Password1",
        },
        follow_redirects=True,
    )
    login_token = _extract_csrf_token(client.get("/login").get_data(as_text=True))
    client.post(
        "/login",
        data={"csrf_token": login_token, "email": "karan@example.com", "password": "Strong@Password1"},
        follow_redirects=True,
    )

    inc_token = _extract_csrf_token(client.get("/income").get_data(as_text=True))
    client.post(
        "/income",
        data={
            "csrf_token": inc_token,
            "full_name": "Karan Mehta",
            "date_of_birth": "1990-06-15",
            "residential_status": "Resident",
            "employment_type": "Salaried",
            "financial_year": "FY 2025-26",
            "basic_salary": "1500000.00",
            "dearness_allowance": "0",
            "hra": "0",
            "special_allowance": "0",
            "other_allowances": "0",
            "annual_bonus": "0",
            "other_taxable_salary": "0",
            "savings_interest": "0",
            "fd_interest": "0",
            "rental_income": "0",
            "dividend_income": "0",
            "capital_gains": "0",
            "other_income": "0",
        },
        follow_redirects=True,
    )

    tax_page = client.get("/tax")
    assert tax_page.status_code == 200
    tax_token = _extract_csrf_token(tax_page.get_data(as_text=True))

    calc_resp = client.post(
        "/tax",
        data={"csrf_token": tax_token, "financial_year": "FY 2025-26"},
        follow_redirects=True,
    )
    assert calc_resp.status_code == 200
    html = calc_resp.get_data(as_text=True)
    assert "₹2,57,400.00" in html  # Old regime
    assert "₹97,500.00" in html  # New regime
    assert "₹1,59,900.00" in html  # Difference
    assert "Lower Tax Under New Tax Regime" in html
