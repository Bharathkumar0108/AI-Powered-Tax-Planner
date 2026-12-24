"""Phase 5 deduction management, HRA, 24(b), optimisation, and isolation tests."""

import re
from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy.exc import IntegrityError

from app import create_app
from app.models import DeductionDetails, IncomeDetails, User, db
from app.tax.calculator import TaxInput, calculate_regime_tax, compare_regimes
from app.tax.deductions import (
    DeductionInput,
    calculate_house_property_24b,
    calculate_hra_exemption,
    process_deductions,
)
from app.tax.optimizer import generate_optimisation_report


def _extract_csrf_token(html: str) -> str:
    match = re.search(r'name="csrf_token"[^>]*value="([^"]+)"', html)
    assert match, "CSRF token not found"
    return match.group(1)


def _register_and_login(client, full_name, email, password="Strong@Password1"):
    reg_token = _extract_csrf_token(client.get("/register").get_data(as_text=True))
    client.post(
        "/register",
        data={
            "csrf_token": reg_token,
            "full_name": full_name,
            "email": email,
            "password": password,
            "confirm_password": password,
        },
        follow_redirects=True,
    )
    login_token = _extract_csrf_token(client.get("/login").get_data(as_text=True))
    resp = client.post(
        "/login",
        data={"csrf_token": login_token, "email": email, "password": password},
        follow_redirects=True,
    )
    assert resp.status_code == 200


def _save_income(client, basic="1000000.00", da="0.00", hra="300000.00", special="200000.00", savings="15000.00", rental="0.00"):
    token = _extract_csrf_token(client.get("/income").get_data(as_text=True))
    client.post(
        "/income",
        data={
            "csrf_token": token,
            "full_name": "Meera Iyer",
            "date_of_birth": "1991-04-10",
            "residential_status": "Resident",
            "employment_type": "Salaried",
            "financial_year": "FY 2025-26",
            "basic_salary": basic,
            "dearness_allowance": da,
            "hra": hra,
            "special_allowance": special,
            "other_allowances": "0",
            "annual_bonus": "0",
            "other_taxable_salary": "0",
            "savings_interest": savings,
            "fd_interest": "0",
            "rental_income": rental,
            "dividend_income": "0",
            "capital_gains": "0",
            "other_income": "0",
        },
        follow_redirects=True,
    )


# ---------------------------------------------------------------------------
# 1. Section 80C combined limit (with 80CCD(1) % cap)
# ---------------------------------------------------------------------------
def test_section_80c_combined_limit():
    claims = DeductionInput(
        section_80c=Decimal("120000"),
        section_80ccd_1=Decimal("80000"),  # Salaried 10% of 6L = 60k; combined 120k+60k=180k -> capped at 150k
    )
    res = process_deductions(
        "old",
        claims,
        age=32,
        is_resident=True,
        employment_type="Salaried",
        salary_basic_plus_da=Decimal("600000"),
        savings_interest_income=Decimal("0"),
        fd_interest_income=Decimal("0"),
        gross_total_income=Decimal("1000000"),
    )
    assert res.breakdown["Section 80C / 80CCC / 80CCD(1) (Combined)"] == Decimal("150000.00")
    assert res.total == Decimal("150000.00")


# ---------------------------------------------------------------------------
# 2. Section 80D age-based limits, preventive check-up ₹5k cap & cash rule
# ---------------------------------------------------------------------------
def test_section_80d_age_limits_and_preventive_cap():
    claims = DeductionInput(
        section_80d_self_family=Decimal("24000"),
        preventive_checkup_self_family=Decimal("4000"),  # 24k + 4k = 28k -> capped at 25k
        section_80d_parents=Decimal("48000"),
        parents_senior=True,
        preventive_checkup_parents=Decimal("3000"),  # shared 5k prev cap -> only 1k left -> 49k <= 50k
        health_ins_paid_non_cash=True,
    )
    res = process_deductions(
        "old",
        claims,
        age=34,
        is_resident=True,
        employment_type="Salaried",
        salary_basic_plus_da=Decimal("800000"),
        savings_interest_income=Decimal("0"),
        fd_interest_income=Decimal("0"),
    )
    assert res.breakdown["Section 80D (Health Insurance)"] == Decimal("74000.00")

    cash_claims = DeductionInput(
        section_80d_self_family=Decimal("20000"),
        preventive_checkup_self_family=Decimal("4000"),
        health_ins_paid_non_cash=False,
    )
    cash_res = process_deductions(
        "old",
        cash_claims,
        age=34,
        is_resident=True,
        employment_type="Salaried",
        salary_basic_plus_da=Decimal("800000"),
        savings_interest_income=Decimal("0"),
        fd_interest_income=Decimal("0"),
    )
    # Insurance disallowed for cash payment; ₹4,000 preventive check-up still allowed
    assert cash_res.breakdown["Section 80D (Health Insurance)"] == Decimal("4000.00")


# ---------------------------------------------------------------------------
# 3 & 4. Section 80CCD(1B) & 80CCD(2) eligibility
# ---------------------------------------------------------------------------
def test_section_80ccd_1b_and_2_eligibility():
    claims = DeductionInput(
        section_80ccd_1b=Decimal("75000"),
        section_80ccd_2=Decimal("130000"),
        is_govt_employee=False,
    )
    old_res = process_deductions(
        "old",
        claims,
        age=35,
        is_resident=True,
        employment_type="Salaried",
        salary_basic_plus_da=Decimal("1000000"),
        savings_interest_income=Decimal("0"),
        fd_interest_income=Decimal("0"),
    )
    assert old_res.breakdown["Section 80CCD(1B) (Additional NPS)"] == Decimal("50000.00")
    assert old_res.breakdown["Section 80CCD(2) (Employer NPS)"] == Decimal("100000.00")  # 10% private Old

    new_res = process_deductions(
        "new",
        claims,
        age=35,
        is_resident=True,
        employment_type="Salaried",
        salary_basic_plus_da=Decimal("1000000"),
        savings_interest_income=Decimal("0"),
        fd_interest_income=Decimal("0"),
    )
    assert "Section 80CCD(1B) (Additional NPS)" not in new_res.breakdown
    assert new_res.breakdown["Section 80CCD(2) (Employer NPS)"] == Decimal("130000.00")  # up to 14% = 1.4L New


# ---------------------------------------------------------------------------
# 5. Section 24(b) conditions (self-occupied ₹2L vs ₹30K, let-out Old vs New)
# ---------------------------------------------------------------------------
def test_section_24b_self_occupied_and_let_out():
    repair_claim = DeductionInput(
        hp_property_type="self_occupied",
        section_24b_self_occupied_interest=Decimal("120000"),
        home_loan_purpose="repair_renewal",
    )
    assert calculate_house_property_24b(regime="old", claims=repair_claim).loss_deduction_against_other_heads == Decimal("30000.00")
    assert calculate_house_property_24b(regime="new", claims=repair_claim).loss_deduction_against_other_heads == Decimal("0.00")

    acq_claim = DeductionInput(
        hp_property_type="self_occupied",
        section_24b_self_occupied_interest=Decimal("260000"),
        home_loan_purpose="acquisition_construction",
        home_loan_sanction_date=date(2020, 6, 1),
        property_completed_within_5y=True,
    )
    assert calculate_house_property_24b(regime="old", claims=acq_claim).loss_deduction_against_other_heads == Decimal("200000.00")

    let_out = DeductionInput(
        hp_property_type="let_out",
        hp_annual_rent_received=Decimal("300000"),
        hp_municipal_taxes_paid=Decimal("20000"),
        section_24b_self_occupied_interest=Decimal("450000"),
    )
    # NAV = 2,80,000; 30% std ded = 84,000; income = 2,80,000 - 84,000 - 4,50,000 = -2,54,000
    lo_old = calculate_house_property_24b(regime="old", claims=let_out)
    assert lo_old.loss_deduction_against_other_heads == Decimal("200000.00")
    assert lo_old.loss_carried_forward == Decimal("54000.00")

    lo_new = calculate_house_property_24b(regime="new", claims=let_out)
    assert lo_new.loss_deduction_against_other_heads == Decimal("0.00")
    assert lo_new.loss_carried_forward == Decimal("254000.00")


# ---------------------------------------------------------------------------
# 6. HRA least-of-three calculation (Metro vs Non-Metro, Old vs New)
# ---------------------------------------------------------------------------
def test_hra_least_of_three():
    # Basic+DA = 6,00,000; HRA = 2,40,000; Rent = 2,20,000
    # Rent - 10% = 2,20,000 - 60,000 = 1,60,000
    # Metro 50% = 3,00,000; Non-Metro 40% = 2,40,000 -> exempt = 1,60,000
    old_hra = calculate_hra_exemption(
        regime="old",
        employment_type="Salaried",
        basic_salary=Decimal("600000"),
        dearness_allowance=Decimal("0"),
        hra_received=Decimal("240000"),
        rent_paid=Decimal("220000"),
        city_type="metro",
    )
    assert old_hra.exempt_amount == Decimal("160000.00")

    new_hra = calculate_hra_exemption(
        regime="new",
        employment_type="Salaried",
        basic_salary=Decimal("600000"),
        dearness_allowance=Decimal("0"),
        hra_received=Decimal("240000"),
        rent_paid=Decimal("220000"),
        city_type="metro",
    )
    assert new_hra.exempt_amount == Decimal("0.00")


# ---------------------------------------------------------------------------
# 7, 8, 9. Section 80E, 80G (cash & 10% AGI limit), 80TTA / 80TTB
# ---------------------------------------------------------------------------
def test_80e_80g_80tta_80ttb():
    claims = DeductionInput(
        section_80e_education_loan=Decimal("45000"),
        section_80g_eligible_donation=Decimal("100000"),
        section_80g_category="50_with_limit",
        section_80g_non_cash=True,
        section_80tta_or_80ttb_savings_interest=Decimal("18000"),
        section_80ttb_fd_interest=Decimal("40000"),
    )
    # Non-senior: GTI=10L, other VI-A = 45k (80E) + 10k (80TTA) = 55k
    # Adjusted GTI = 9,45,000 -> 10% = 94,500 -> 50% = 47,250
    non_sr = process_deductions(
        "old",
        claims,
        age=35,
        is_resident=True,
        employment_type="Salaried",
        salary_basic_plus_da=Decimal("600000"),
        savings_interest_income=Decimal("20000"),
        fd_interest_income=Decimal("50000"),
        gross_total_income=Decimal("1000000"),
    )
    assert non_sr.breakdown["Section 80E (Education Loan Interest)"] == Decimal("45000.00")
    assert non_sr.breakdown["Section 80TTA (Savings Account Interest)"] == Decimal("10000.00")
    assert "Section 80TTB (Senior Deposit Interest)" not in non_sr.breakdown
    assert non_sr.breakdown["Section 80G (Eligible Donations)"] == Decimal("47250.00")

    # Senior resident: gets 80TTB capped at 50k (NOT 80TTA + 80TTB!)
    sr = process_deductions(
        "old",
        claims,
        age=65,
        is_resident=True,
        employment_type="Other",
        salary_basic_plus_da=Decimal("0"),
        savings_interest_income=Decimal("20000"),
        fd_interest_income=Decimal("50000"),
        gross_total_income=Decimal("1000000"),
    )
    assert sr.breakdown["Section 80TTB (Senior Deposit Interest)"] == Decimal("50000.00")
    assert "Section 80TTA (Savings Account Interest)" not in sr.breakdown

    # Cash donation > ₹2,000 disallowed
    cash_80g = DeductionInput(
        section_80g_eligible_donation=Decimal("5000"),
        section_80g_category="100_no_limit",
        section_80g_non_cash=False,
    )
    cash_res = process_deductions(
        "old",
        cash_80g,
        age=35,
        is_resident=True,
        employment_type="Other",
        salary_basic_plus_da=Decimal("0"),
        savings_interest_income=Decimal("0"),
        fd_interest_income=Decimal("0"),
        gross_total_income=Decimal("1000000"),
    )
    assert cash_res.total == Decimal("0.00")


# ---------------------------------------------------------------------------
# 10, 11. Old vs New regime deduction eligibility (incl. 80U/80DD)
# ---------------------------------------------------------------------------
def test_old_vs_new_regime_80u_80dd_eligibility():
    claims = DeductionInput(
        section_80c=Decimal("150000"),
        disability_80u_level="severe",
        dependent_disability_80dd_level="normal",
    )
    inp = TaxInput(
        date_of_birth=date(1990, 5, 1),
        residential_status="Resident",
        employment_type="Salaried",
        gross_salary=Decimal("1500000"),
        salary_basic_plus_da=Decimal("800000"),
        deduction_claims=claims,
    )
    comp = compare_regimes(inp)
    assert comp.old_regime.other_deductions == Decimal("350000.00")  # 1.5L + 1.25L + 75k
    assert comp.new_regime.other_deductions == Decimal("0.00")


# ---------------------------------------------------------------------------
# 12, 13, 14. Duplicate prevention, recalculation on changes, user isolation
# ---------------------------------------------------------------------------
def test_deduction_crud_duplicate_prevention_recalc_and_isolation():
    app = create_app("testing")
    client_a = app.test_client()
    client_b = app.test_client()

    _register_and_login(client_a, "Meera Iyer", "meera@example.com")
    _save_income(client_a)

    # Tax before deductions
    tax_token0 = _extract_csrf_token(client_a.get("/tax").get_data(as_text=True))
    before_html = client_a.post("/tax", data={"csrf_token": tax_token0, "financial_year": "FY 2025-26"}).get_data(as_text=True)
    # 15,15,000 gross salary+savings -> Old without deductions: 14,65,000 -> 1,12,500 + 30% * 4,65,000 (1,39,500) = 2,52,000 * 1.04 = ₹2,62,080
    assert "₹2,62,080.00" in before_html

    # Save deductions with 80C=1.5L, HRA rent=3L (metro), 80CCD(1B)=50k
    d_token = _extract_csrf_token(client_a.get("/deductions").get_data(as_text=True))
    save_resp = client_a.post(
        "/deductions",
        data={
            "csrf_token": d_token,
            "financial_year": "FY 2025-26",
            "ppf_80c": "150000",
            "epf_80c": "0",
            "elss_80c": "0",
            "lic_80c": "0",
            "tuition_fees_80c": "0",
            "home_loan_principal_80c": "0",
            "other_80c": "0",
            "health_ins_self_spouse": "25000",
            "health_ins_children": "0",
            "health_ins_parents": "0",
            "preventive_checkup_self_family": "0",
            "preventive_checkup_parents": "0",
            "health_ins_paid_non_cash": "y",
            "nps_employee_80ccd_1": "0",
            "nps_voluntary_80ccd_1b": "50000",
            "nps_employer_80ccd_2": "0",
            "hp_property_type": "none",
            "home_loan_interest": "0",
            "home_loan_purpose": "acquisition_construction",
            "hp_annual_rent_received": "0",
            "hp_municipal_taxes_paid": "0",
            "edu_loan_interest_80e": "0",
            "donation_80g_amount": "0",
            "donation_80g_category": "none",
            "donation_80g_non_cash": "y",
            "savings_interest_80tta": "15000",
            "senior_fd_interest_80ttb": "0",
            "disability_80u_level": "none",
            "dependent_disability_80dd_level": "none",
            "hra_basic_salary": "1000000",
            "hra_dearness_allowance": "0",
            "hra_received": "300000",
            "hra_rent_paid": "300000",
            "hra_city_type": "metro",
        },
        follow_redirects=True,
    )
    assert save_resp.status_code == 200
    assert "Deduction details for FY 2025-26 saved successfully" in save_resp.get_data(as_text=True)

    # Tax recalculates cleanly after deductions (HRA exempt = 2L, 80C=1.5L, 80D=25k, 1B=50k, 80TTA=10k)
    tax_token1 = _extract_csrf_token(client_a.get("/tax").get_data(as_text=True))
    after_html = client_a.post("/tax", data={"csrf_token": tax_token1, "financial_year": "FY 2025-26"}).get_data(as_text=True)
    # Gross 15,15,000 - HRA 2L - Std 50k - (1.5L+25k+50k+10k=2.35L) = 10,30,000 -> 1,12,500 + 9,000 = 1,21,500 * 1.04 = ₹1,26,360
    assert "₹1,26,360.00" in after_html

    # Duplicate DB constraint & user isolation check
    with app.app_context():
        user_a = User.query.filter_by(email="meera@example.com").first()
        ded_a = DeductionDetails.query.filter_by(user_id=user_a.id).first()
        assert ded_a is not None
        ded_a_id = ded_a.id

        dup = DeductionDetails(user_id=user_a.id, financial_year="FY 2025-26")
        db.session.add(dup)
        with pytest.raises(IntegrityError):
            db.session.commit()
        db.session.rollback()

    _register_and_login(client_b, "Other User", "other@example.com")
    csrf_b = _extract_csrf_token(client_b.get("/deductions").get_data(as_text=True))
    assert client_b.post(f"/deductions/{ded_a_id}/delete", data={"csrf_token": csrf_b}).status_code == 403


# ---------------------------------------------------------------------------
# 15. Tax optimisation scenario accuracy (deterministic recalculation)
# ---------------------------------------------------------------------------
def test_optimisation_scenario_matches_engine():
    inp = TaxInput(
        date_of_birth=date(1990, 5, 1),
        residential_status="Resident",
        employment_type="Salaried",
        gross_salary=Decimal("1800000"),
        salary_basic_plus_da=Decimal("1000000"),
        deduction_claims=DeductionInput(),
    )
    report = generate_optimisation_report(inp)
    s_80c = next(s for s in report.scenarios if s.section == "Section 80C")
    assert s_80c.additional_amount == Decimal("150000.00")

    # Independently verify Old Regime tax reduction matches calculator
    sim = compare_regimes(
        TaxInput(
            date_of_birth=date(1990, 5, 1),
            residential_status="Resident",
            employment_type="Salaried",
            gross_salary=Decimal("1800000"),
            salary_basic_plus_da=Decimal("1000000"),
            deduction_claims=DeductionInput(section_80c=Decimal("150000")),
        )
    )
    assert s_80c.projected_tax == sim.old_regime.final_tax
    assert s_80c.estimated_tax_reduction == report.baseline_old_tax - sim.old_regime.final_tax

    # 80CCD(2) New Regime scenario: 14% of 10L = 1,40,000
    s_ccd2 = next(s for s in report.scenarios if s.section == "Section 80CCD(2)")
    assert s_ccd2.additional_amount == Decimal("140000.00")
    assert s_ccd2.estimated_tax_reduction > Decimal("0.00")


def test_optimisation_80d_does_not_credit_cash_insurance():
    inp = TaxInput(
        date_of_birth=date(1990, 5, 1),
        residential_status="Resident",
        employment_type="Salaried",
        gross_salary=Decimal("1800000"),
        salary_basic_plus_da=Decimal("1000000"),
        deduction_claims=DeductionInput(
            section_80d_self_family=Decimal("25000"),
            preventive_checkup_self_family=Decimal("5000"),
            health_ins_paid_non_cash=False,
        ),
    )
    report = generate_optimisation_report(inp)
    s_80d = next(s for s in report.scenarios if s.section == "Section 80D")
    # Self cap 25k minus 5k preventive check-up = 20k + parents cap 25k = 45k new non-cash capacity
    assert s_80d.additional_amount == Decimal("45000.00")
    assert "cash-paid" in s_80d.explanation.lower()


def test_section_24b_dashboard_summary_caps_and_let_out():
    from app.tax.deductions import summarize_deductions_for_dashboard

    # Self-occupied repair loan -> cap ₹30,000, disallowed ₹90,000
    repair = DeductionInput(
        hp_property_type="self_occupied",
        section_24b_self_occupied_interest=Decimal("120000"),
        home_loan_purpose="repair_renewal",
    )
    rows_repair = summarize_deductions_for_dashboard(
        repair,
        age=35,
        is_resident=True,
        employment_type="Salaried",
        salary_basic_plus_da=Decimal("800000"),
        savings_interest_income=Decimal("0"),
        fd_interest_income=Decimal("0"),
        gross_total_income=Decimal("1200000"),
    )
    row_24b = next(r for r in rows_repair if "24(b)" in r.section)
    assert row_24b.max_limit == Decimal("30000")
    assert row_24b.eligible_old == Decimal("30000.00")
    assert row_24b.disallowed_old == Decimal("90000.00")
    assert row_24b.remaining_old == Decimal("0.00")

    # Let-out property -> no ₹2L interest cap, disallowed is 0
    let_out = DeductionInput(
        hp_property_type="let_out",
        hp_annual_rent_received=Decimal("300000"),
        hp_municipal_taxes_paid=Decimal("20000"),
        section_24b_self_occupied_interest=Decimal("450000"),
    )
    rows_lo = summarize_deductions_for_dashboard(
        let_out,
        age=35,
        is_resident=True,
        employment_type="Salaried",
        salary_basic_plus_da=Decimal("800000"),
        savings_interest_income=Decimal("0"),
        fd_interest_income=Decimal("0"),
        gross_total_income=Decimal("1200000"),
    )
    lo_24b = next(r for r in rows_lo if "24(b)" in r.section)
    assert lo_24b.max_limit is None
    assert lo_24b.eligible_old == Decimal("200000.00")
    assert lo_24b.disallowed_old == Decimal("0.00")


def test_gross_total_income_used_consistently_in_optimizer_and_analytics():
    # Salaried 15L - 50k std ded = 14.5L GTI (not 15L gross_income)
    # 80G 100_with_limit donation of 2L -> 10% of 14.5L = 1,45,000
    inp = TaxInput(
        date_of_birth=date(1990, 5, 1),
        residential_status="Resident",
        employment_type="Salaried",
        gross_salary=Decimal("1500000"),
        salary_basic_plus_da=Decimal("1000000"),
        deduction_claims=DeductionInput(
            section_80g_eligible_donation=Decimal("200000"),
            section_80g_category="100_with_limit",
            section_80g_non_cash=True,
        ),
    )
    comp = compare_regimes(inp)
    assert comp.old_regime.gross_total_income == Decimal("1450000.00")
    assert comp.old_regime.deduction_breakdown["Section 80G (Eligible Donations)"] == Decimal("145000.00")
