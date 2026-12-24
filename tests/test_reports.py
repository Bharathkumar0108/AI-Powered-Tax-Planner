"""Phase 7 Reports, Analytics, PDF Generation, and Security tests."""

import io
import re
from pathlib import Path

import pytest
from pypdf import PdfReader

from app import create_app
from app.models import TaxReport, User, db
from app.reports.pdf_generator import resolve_safe_report_path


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
    client.post(
        "/login",
        data={"csrf_token": login_token, "email": email, "password": password},
        follow_redirects=True,
    )


def _save_income(client, basic="1000000", hra="200000", special="300000", savings="15000", fd="25000", rental="0", cap_gains="0"):
    token = _extract_csrf_token(client.get("/income").get_data(as_text=True))
    client.post(
        "/income",
        data={
            "csrf_token": token,
            "full_name": "Vikram Desai",
            "date_of_birth": "1990-08-15",
            "residential_status": "Resident",
            "employment_type": "Salaried",
            "financial_year": "FY 2025-26",
            "basic_salary": basic,
            "dearness_allowance": "0",
            "hra": hra,
            "special_allowance": special,
            "other_allowances": "0",
            "annual_bonus": "0",
            "other_taxable_salary": "0",
            "savings_interest": savings,
            "fd_interest": fd,
            "rental_income": rental,
            "dividend_income": "10000",
            "capital_gains": cap_gains,
            "other_income": "5000",
        },
        follow_redirects=True,
    )


def _save_deductions(client):
    token = _extract_csrf_token(client.get("/deductions").get_data(as_text=True))
    client.post(
        "/deductions",
        data={
            "csrf_token": token,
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
            "hra_received": "200000",
            "hra_rent_paid": "240000",
            "hra_city_type": "metro",
        },
        follow_redirects=True,
    )


@pytest.fixture
def app(tmp_path):
    application = create_app("testing")
    application.instance_path = str(tmp_path / "instance")
    return application


@pytest.fixture
def client(app):
    return app.test_client()


def test_reports_require_authentication(client):
    for url in (
        "/reports",
        "/reports/comparison",
        "/reports/income",
        "/reports/deductions",
        "/reports/savings",
        "/reports/history",
        "/reports/1/download",
    ):
        resp = client.get(url)
        assert resp.status_code == 302
        assert "/login" in resp.headers["Location"]


def test_missing_income_shows_empty_state_safely(client):
    _register_and_login(client, "New User", "new@example.com")
    html = client.get("/reports").get_data(as_text=True)
    assert "Income Details Required" in html

    token = _extract_csrf_token(html)
    gen_resp = client.post("/reports/generate", data={"csrf_token": token}, follow_redirects=True)
    assert gen_resp.status_code == 200
    assert "enter your income details" in gen_resp.get_data(as_text=True).lower()


def test_summary_comparison_income_deduction_and_savings_analytics(client):
    _register_and_login(client, "Vikram Desai", "vikram@example.com")
    _save_income(client)
    _save_deductions(client)

    # Tax Summary
    summary_html = client.get("/reports").get_data(as_text=True)
    assert "Old Tax Regime" in summary_html
    assert "New Tax Regime" in summary_html
    assert "Section 87A Rebate" in summary_html

    # Comparison Analytics + Chart payload
    comp_html = client.get("/reports/comparison").get_data(as_text=True)
    assert "regimeChartData" in comp_html
    assert "Why this result?" in comp_html

    # Income Analytics + Chart payload
    inc_html = client.get("/reports/income").get_data(as_text=True)
    assert "incomeChartData" in inc_html
    assert "₹15,00,000.00" in inc_html  # Salary
    assert "₹40,000.00" in inc_html     # Interest (15k + 25k)

    # Deduction Analytics + Chart payload (no double-counting: 80TTA capped at 10k)
    ded_html = client.get("/reports/deductions").get_data(as_text=True)
    assert "deductionChartData" in ded_html
    assert "₹1,50,000.00" in ded_html  # 80C
    assert "₹10,000.00" in ded_html     # 80TTA cap

    # Tax-Saving Analytics
    sav_html = client.get("/reports/savings").get_data(as_text=True)
    assert "Actual Tax Payable" in sav_html
    assert "Potential Scenario Savings" in sav_html
    assert "80CCD(2)" in sav_html


def test_unsupported_income_flagged_in_analytics_and_pdf(app, client):
    _register_and_login(client, "Vikram Desai", "vikram@example.com")
    _save_income(client, rental="180000", cap_gains="75000")

    inc_html = client.get("/reports/income").get_data(as_text=True)
    assert "Excluded / Separate-Rate Income Categories" in inc_html
    assert "Rental Income" in inc_html
    assert "Capital Gains" in inc_html

    token = _extract_csrf_token(client.get("/reports").get_data(as_text=True))
    client.post("/reports/generate", data={"csrf_token": token}, follow_redirects=True)

    with app.app_context():
        rep = TaxReport.query.first()
        assert rep is not None
        assert rep.is_complete is False

        pdf_path = resolve_safe_report_path(app.instance_path, rep.filename)
        reader = PdfReader(str(pdf_path))
        full_text = "\n".join(page.extract_text() or "" for page in reader.pages)
        assert "Preliminary" in full_text
        assert "Capital gains" in full_text


def test_pdf_generation_content_history_download_isolation_and_delete(app):
    client_a = app.test_client()
    client_b = app.test_client()

    _register_and_login(client_a, "Vikram Desai", "vikram@example.com")
    _save_income(client_a)
    _save_deductions(client_a)

    token_a = _extract_csrf_token(client_a.get("/reports").get_data(as_text=True))
    gen_resp = client_a.post("/reports/generate", data={"csrf_token": token_a}, follow_redirects=True)
    assert gen_resp.status_code == 200
    assert "PDF report generated successfully" in gen_resp.get_data(as_text=True)

    with app.app_context():
        user_a = User.query.filter_by(email="vikram@example.com").first()
        rep = TaxReport.query.filter_by(user_id=user_a.id).first()
        assert rep is not None
        rep_id = rep.id
        pdf_path = resolve_safe_report_path(app.instance_path, rep.filename)
        assert pdf_path.is_file()
        assert rep.file_size_bytes > 1000

    # Download as owner returns valid PDF matching exact sections and figures
    dl_resp = client_a.get(f"/reports/{rep_id}/download")
    assert dl_resp.status_code == 200
    assert dl_resp.mimetype == "application/pdf"
    assert dl_resp.data.startswith(b"%PDF")

    reader = PdfReader(io.BytesIO(dl_resp.data))
    assert len(reader.pages) >= 1
    pdf_text = "\n".join(page.extract_text() or "" for page in reader.pages)
    assert "TAX SAVING ASSISTANT" in pdf_text
    assert "FY 2025-26" in pdf_text
    assert "AY 2026-27" in pdf_text
    assert "Vikram Desai" in pdf_text
    assert "Old Tax Regime" in pdf_text
    assert "New Tax Regime" in pdf_text
    assert "Section 87A Rebate" in pdf_text
    assert "Health & Education Cess" in pdf_text
    assert "Disclaimer:" in pdf_text
    assert "Rs." in pdf_text
    assert "Page 1 of" in pdf_text

    # Cross-user download & delete blocked (403)
    _register_and_login(client_b, "Other User", "other@example.com")
    assert client_b.get(f"/reports/{rep_id}/download").status_code == 403
    token_b = _extract_csrf_token(client_b.get("/reports/history").get_data(as_text=True))
    assert client_b.post(f"/reports/{rep_id}/delete", data={"csrf_token": token_b}).status_code == 403

    # Owner deletes report (both DB record and file removed)
    del_resp = client_a.post(f"/reports/{rep_id}/delete", data={"csrf_token": token_a}, follow_redirects=True)
    assert del_resp.status_code == 200
    assert "Report deleted" in del_resp.get_data(as_text=True)
    with app.app_context():
        assert db.session.get(TaxReport, rep_id) is None
    assert not Path(pdf_path).exists()


def test_path_traversal_blocked(app):
    with pytest.raises(ValueError):
        resolve_safe_report_path(app.instance_path, "../../etc/passwd")
    with pytest.raises(ValueError):
        resolve_safe_report_path(app.instance_path, "../secret.db")
