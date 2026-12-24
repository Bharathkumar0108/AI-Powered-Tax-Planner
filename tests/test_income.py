"""Phase 3 income details, authorization, validation, and persistence tests."""

import re
from decimal import Decimal

import pytest
from sqlalchemy.exc import IntegrityError

from app import create_app
from app.models import IncomeDetails, User, db


def _extract_csrf_token(html: str) -> str:
    match = re.search(r'name="csrf_token"[^>]*value="([^"]+)"', html)
    assert match, "CSRF token not found in HTML"
    return match.group(1)


def _register_and_login(client, full_name, email, password="Strong@Password1"):
    reg_page = client.get("/register")
    reg_token = _extract_csrf_token(reg_page.get_data(as_text=True))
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
    login_page = client.get("/login")
    login_token = _extract_csrf_token(login_page.get_data(as_text=True))
    resp = client.post(
        "/login",
        data={"csrf_token": login_token, "email": email, "password": password},
        follow_redirects=True,
    )
    assert resp.status_code == 200


def _sample_income_payload(csrf_token: str, **overrides) -> dict:
    payload = {
        "csrf_token": csrf_token,
        "full_name": "Priya Nair",
        "date_of_birth": "1994-05-18",
        "residential_status": "Resident",
        "employment_type": "Salaried",
        "financial_year": "FY 2025-26",
        "basic_salary": "600000.00",
        "dearness_allowance": "50000.00",
        "hra": "240000.00",
        "special_allowance": "180000.00",
        "other_allowances": "30000.00",
        "annual_bonus": "100000.00",
        "other_taxable_salary": "25000.00",
        "savings_interest": "12500.50",
        "fd_interest": "45000.00",
        "rental_income": "0.00",
        "dividend_income": "8500.25",
        "capital_gains": "150000.00",
        "other_income": "5000.00",
    }
    payload.update(overrides)
    return payload


@pytest.fixture
def app():
    return create_app("testing")


@pytest.fixture
def client(app):
    return app.test_client()


def test_save_taxpayer_salary_and_other_income_details(app, client):
    _register_and_login(client, "Priya Nair", "priya@example.com")

    form_page = client.get("/income")
    assert form_page.status_code == 200
    form_html = form_page.get_data(as_text=True)
    assert "Priya Nair" in form_html
    token = _extract_csrf_token(form_html)

    resp = client.post("/income", data=_sample_income_payload(token), follow_redirects=True)
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)
    assert "saved successfully" in html
    assert "₹12,25,000.00" in html  # total salary components
    assert "₹2,21,000.75" in html  # total other income incl. capital gains
    assert "₹1,50,000.00" in html  # capital gains separate

    with app.app_context():
        user = User.query.filter_by(email="priya@example.com").first()
        record = IncomeDetails.query.filter_by(user_id=user.id, financial_year="FY 2025-26").first()
        assert record is not None
        assert record.basic_salary == Decimal("600000.00")
        assert record.hra == Decimal("240000.00")
        assert record.capital_gains == Decimal("150000.00")
        assert record.total_salary_components == Decimal("1225000.00")
        assert record.total_other_income_excl_capital_gains == Decimal("71000.75")
        assert record.total_other_income == Decimal("221000.75")
        assert "600000" not in repr(record)

    # Dashboard shows saved summary without misleading tax amounts
    dash = client.get("/dashboard")
    assert dash.status_code == 200
    dash_html = dash.get_data(as_text=True)
    assert "FY 2025-26" in dash_html
    assert "Salaried" in dash_html
    assert "₹12,25,000.00" in dash_html
    assert "₹2,21,000.75" in dash_html
    assert "Complete" in dash_html


def test_update_existing_income_record(app, client):
    _register_and_login(client, "Priya Nair", "priya@example.com")
    token = _extract_csrf_token(client.get("/income").get_data(as_text=True))
    client.post("/income", data=_sample_income_payload(token), follow_redirects=True)

    with app.app_context():
        user = User.query.filter_by(email="priya@example.com").first()
        record_id = IncomeDetails.query.filter_by(user_id=user.id).first().id

    edit_page = client.get(f"/income/{record_id}/edit")
    assert edit_page.status_code == 200
    edit_token = _extract_csrf_token(edit_page.get_data(as_text=True))

    resp = client.post(
        f"/income/{record_id}/edit",
        data=_sample_income_payload(edit_token, basic_salary="700000.00", rental_income="120000.00", savings_interest=""),
        follow_redirects=True,
    )
    assert resp.status_code == 200
    assert "updated successfully" in resp.get_data(as_text=True)

    with app.app_context():
        user = User.query.filter_by(email="priya@example.com").first()
        records = IncomeDetails.query.filter_by(user_id=user.id).all()
        assert len(records) == 1
        assert records[0].basic_salary == Decimal("700000.00")
        assert records[0].rental_income == Decimal("120000.00")
        assert records[0].savings_interest == Decimal("0.00")


def test_prevent_duplicate_financial_year_records(app, client):
    _register_and_login(client, "Priya Nair", "priya@example.com")
    token = _extract_csrf_token(client.get("/income").get_data(as_text=True))
    client.post("/income", data=_sample_income_payload(token), follow_redirects=True)

    # Re-submitting /income for the same FY updates instead of duplicating
    token2 = _extract_csrf_token(client.get("/income").get_data(as_text=True))
    client.post("/income", data=_sample_income_payload(token2, annual_bonus="200000.00"), follow_redirects=True)

    with app.app_context():
        user = User.query.filter_by(email="priya@example.com").first()
        assert IncomeDetails.query.filter_by(user_id=user.id, financial_year="FY 2025-26").count() == 1

        # Database unique constraint also blocks direct duplicate insertion
        from datetime import date

        dup = IncomeDetails(
            user_id=user.id,
            financial_year="FY 2025-26",
            full_name="Priya Nair",
            date_of_birth=date(1994, 5, 18),
            residential_status="Resident",
            employment_type="Salaried",
        )
        db.session.add(dup)
        with pytest.raises(IntegrityError):
            db.session.commit()
        db.session.rollback()


def test_reject_negative_amounts_and_future_dob(client):
    _register_and_login(client, "Priya Nair", "priya@example.com")
    token = _extract_csrf_token(client.get("/income").get_data(as_text=True))

    resp = client.post(
        "/income",
        data=_sample_income_payload(
            token,
            basic_salary="-5000",
            capital_gains="-1",
            date_of_birth="2099-01-01",
        ),
    )
    assert resp.status_code == 400
    html = resp.get_data(as_text=True)
    assert "Amount must be 0 or greater." in html
    assert "cannot be in the future" in html


def test_prevent_unauthenticated_access_to_income_routes(client):
    for route in ("/income", "/income/view", "/income/1", "/income/1/edit"):
        resp = client.get(route)
        assert resp.status_code == 302
        assert "/login" in resp.headers["Location"]


def test_prevent_cross_user_access(app):
    client_a = app.test_client()
    client_b = app.test_client()

    _register_and_login(client_a, "User One", "user1@example.com")
    token_a = _extract_csrf_token(client_a.get("/income").get_data(as_text=True))
    client_a.post("/income", data=_sample_income_payload(token_a, full_name="User One"), follow_redirects=True)

    with app.app_context():
        user_a = User.query.filter_by(email="user1@example.com").first()
        record_a_id = IncomeDetails.query.filter_by(user_id=user_a.id).first().id

    _register_and_login(client_b, "User Two", "user2@example.com")
    assert client_b.get(f"/income/{record_a_id}").status_code == 403
    assert client_b.get(f"/income/{record_a_id}/edit").status_code == 403

    token_b = _extract_csrf_token(client_b.get("/income").get_data(as_text=True))
    post_forbidden = client_b.post(
        f"/income/{record_a_id}/edit",
        data=_sample_income_payload(token_b, full_name="Tampered"),
    )
    assert post_forbidden.status_code == 403

    with app.app_context():
        unchanged = db.session.get(IncomeDetails, record_a_id)
        assert unchanged.full_name == "User One"


def test_data_persists_across_app_restart(tmp_path, monkeypatch):
    db_file = tmp_path / "restart_test.db"
    db_uri = f"sqlite:///{db_file.as_posix()}"

    from app.config import TestingConfig

    monkeypatch.setattr(TestingConfig, "SQLALCHEMY_DATABASE_URI", db_uri)

    # First app instance: register, login, and save income record
    app1 = create_app("testing")
    client1 = app1.test_client()
    _register_and_login(client1, "Rohan Verma", "rohan@example.com")
    token1 = _extract_csrf_token(client1.get("/income").get_data(as_text=True))
    save_resp = client1.post(
        "/income",
        data=_sample_income_payload(token1, full_name="Rohan Verma", basic_salary="850000.00"),
        follow_redirects=True,
    )
    assert save_resp.status_code == 200
    with app1.app_context():
        db.engine.dispose()

    # Second app instance simulating full application restart
    app2 = create_app("testing")
    with app2.app_context():
        user = User.query.filter_by(email="rohan@example.com").first()
        assert user is not None
        record = IncomeDetails.query.filter_by(user_id=user.id, financial_year="FY 2025-26").first()
        assert record is not None
        assert record.basic_salary == Decimal("850000.00")
        assert record.total_salary_components == Decimal("1475000.00")
        db.engine.dispose()
