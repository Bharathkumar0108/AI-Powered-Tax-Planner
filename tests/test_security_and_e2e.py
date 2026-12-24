"""Phase 8 security hardening, production config, surcharge edge-case, pagination, and E2E tests."""

import re
from datetime import date
from decimal import Decimal
from unittest.mock import MagicMock

import pytest

from app import create_app
from app.ai.service import AIServiceError, OllamaProvider
from app.auth.routes import auth_rate_limiter
from app.config import ProductionConfig
from app.models import IncomeDetails, TaxReport, User, db
from app.tax.calculator import TaxInput, calculate_regime_tax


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


@pytest.fixture(autouse=True)
def reset_auth_limiter():
    auth_rate_limiter.reset()
    yield
    auth_rate_limiter.reset()


def test_security_headers_dev_and_authenticated_no_store():
    app = create_app("testing")
    client = app.test_client()

    pub = client.get("/")
    assert pub.headers["X-Content-Type-Options"] == "nosniff"
    assert pub.headers["X-Frame-Options"] == "DENY"
    assert pub.headers["Referrer-Policy"] == "strict-origin-when-cross-origin"
    assert "geolocation=()" in pub.headers["Permissions-Policy"]
    assert "default-src 'self'" in pub.headers["Content-Security-Policy"]
    assert "frame-ancestors 'none'" in pub.headers["Content-Security-Policy"]

    _register_and_login(client, "Sec User", "sec@example.com")
    dash = client.get("/dashboard")
    assert "no-store" in dash.headers["Cache-Control"]


def test_production_config_security_flags_and_hsts(monkeypatch):
    monkeypatch.setattr(ProductionConfig, "SECRET_KEY", "a" * 64)
    app = create_app("production")
    assert app.config["DEBUG"] is False
    assert app.config["SESSION_COOKIE_SECURE"] is True
    assert app.config["REMEMBER_COOKIE_SECURE"] is True
    assert app.config["SESSION_COOKIE_HTTPONLY"] is True
    assert app.config["SESSION_COOKIE_SAMESITE"] == "Lax"

    client = app.test_client()
    resp = client.get("/health")
    assert resp.status_code == 200
    assert "max-age=31536000" in resp.headers["Strict-Transport-Security"]


def test_income_delete_owner_and_cross_user_isolation():
    app = create_app("testing")
    client_a = app.test_client()
    client_b = app.test_client()

    _register_and_login(client_a, "Owner A", "a@example.com")
    tok_a = _extract_csrf_token(client_a.get("/income").get_data(as_text=True))
    client_a.post(
        "/income",
        data={
            "csrf_token": tok_a,
            "full_name": "Owner A",
            "date_of_birth": "1991-02-14",
            "residential_status": "Resident",
            "employment_type": "Salaried",
            "financial_year": "FY 2025-26",
            "basic_salary": "900000",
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

    with app.app_context():
        user_a = User.query.filter_by(email="a@example.com").first()
        inc_id = IncomeDetails.query.filter_by(user_id=user_a.id).first().id

    _register_and_login(client_b, "Other B", "b@example.com")
    tok_b = _extract_csrf_token(client_b.get("/dashboard").get_data(as_text=True))
    assert client_b.post(f"/income/{inc_id}/delete", data={"csrf_token": tok_b}).status_code == 403

    del_resp = client_a.post(f"/income/{inc_id}/delete", data={"csrf_token": tok_a}, follow_redirects=True)
    assert del_resp.status_code == 200
    assert "deleted successfully" in del_resp.get_data(as_text=True)

    with app.app_context():
        assert db.session.get(IncomeDetails, inc_id) is None


def test_auth_login_rate_limit():
    app = create_app("testing")
    app.config["AUTH_RATE_LIMIT_REQUESTS"] = 2
    app.config["AUTH_RATE_LIMIT_WINDOW_SECONDS"] = 60
    client = app.test_client()

    token = _extract_csrf_token(client.get("/login").get_data(as_text=True))
    r1 = client.post("/login", data={"csrf_token": token, "email": "x@y.com", "password": "wrong"})
    r2 = client.post("/login", data={"csrf_token": token, "email": "x@y.com", "password": "wrong"})
    r3 = client.post("/login", data={"csrf_token": token, "email": "x@y.com", "password": "wrong"})
    assert r1.status_code == 401
    assert r2.status_code == 401
    assert r3.status_code == 429
    assert "Too many login attempts" in r3.get_data(as_text=True)


def test_oversized_request_returns_413():
    app = create_app("testing")
    app.config["MAX_CONTENT_LENGTH"] = 256
    client = app.test_client()
    resp = client.post("/login", data="x" * 1024, content_type="application/x-www-form-urlencoded")
    assert resp.status_code == 413
    assert "Request Too Large" in resp.get_data(as_text=True)


def test_sqlite_foreign_keys_cascade_on_user_delete(tmp_path, monkeypatch):
    from app.config import TestingConfig

    db_file = tmp_path / "fk_cascade.db"
    monkeypatch.setattr(TestingConfig, "SQLALCHEMY_DATABASE_URI", f"sqlite:///{db_file.as_posix()}")

    app = create_app("testing")
    with app.app_context():
        user = User(full_name="Cascade Test", email="cascade@example.com")
        user.set_password("Strong@Password1")
        db.session.add(user)
        db.session.flush()
        inc = IncomeDetails(
            user_id=user.id,
            financial_year="FY 2025-26",
            full_name="Cascade Test",
            date_of_birth=date(1992, 1, 1),
            residential_status="Resident",
            employment_type="Salaried",
        )
        db.session.add(inc)
        db.session.commit()
        inc_id = inc.id

        # Delete user and confirm SQLite PRAGMA foreign_keys=ON cascades
        db.session.delete(user)
        db.session.commit()
        assert db.session.get(IncomeDetails, inc_id) is None
        db.engine.dispose()


def test_high_income_surcharge_old_37_vs_new_25_cap():
    inp = TaxInput(
        date_of_birth=date(1985, 1, 1),
        residential_status="Resident",
        employment_type="Other",
        other_income=Decimal("60000000"),  # ₹6 Cr
    )
    old_res = calculate_regime_tax(inp, "old")
    new_res = calculate_regime_tax(inp, "new")
    assert old_res.surcharge_rate == Decimal("0.37")
    assert new_res.surcharge_rate == Decimal("0.25")
    assert old_res.final_tax > new_res.final_tax


def test_report_history_pagination_and_missing_404():
    app = create_app("testing")
    client = app.test_client()
    _register_and_login(client, "Pager User", "pager@example.com")

    with app.app_context():
        user = User.query.filter_by(email="pager@example.com").first()
        for i in range(12):
            db.session.add(
                TaxReport(
                    user_id=user.id,
                    financial_year="FY 2025-26",
                    assessment_year="AY 2026-27",
                    title=f"Report #{i}",
                    filename=f"mock_{i}.pdf",
                    file_size_bytes=2048,
                    old_regime_tax=Decimal("100000.00"),
                    new_regime_tax=Decimal("50000.00"),
                    lower_tax_regime="new",
                    is_complete=True,
                )
            )
        db.session.commit()

    page1 = client.get("/reports/history?page=1")
    assert page1.status_code == 200
    assert "Page 1 of 2" in page1.get_data(as_text=True)

    page2 = client.get("/reports/history?page=2")
    assert page2.status_code == 200
    assert "Page 2 of 2" in page2.get_data(as_text=True)

    assert client.get("/reports/99999/download").status_code == 404


def test_ollama_invalid_json_handled_safely(monkeypatch):
    mock_resp = MagicMock(status_code=200)
    mock_resp.json.side_effect = ValueError("bad json")
    monkeypatch.setattr("app.ai.service.requests.post", lambda *a, **kw: mock_resp)

    provider = OllamaProvider("http://127.0.0.1:11434", "llama3.2:3b")
    with pytest.raises(AIServiceError, match="invalid JSON"):
        provider.generate("What is 80C?")


def test_income_form_rejects_dob_after_fy_end():
    app = create_app("testing")
    client = app.test_client()
    _register_and_login(client, "DOB Test", "dob@example.com")
    tok = _extract_csrf_token(client.get("/income").get_data(as_text=True))
    resp = client.post(
        "/income",
        data={
            "csrf_token": tok,
            "full_name": "DOB Test",
            "date_of_birth": "2026-06-01",
            "residential_status": "Resident",
            "employment_type": "Salaried",
            "financial_year": "FY 2025-26",
            "basic_salary": "500000",
        },
    )
    assert resp.status_code == 400
    assert "31-03-2026" in resp.get_data(as_text=True)


def test_safe_redirect_blocks_backslash_and_external_urls():
    app = create_app("testing")
    client = app.test_client()
    _register_and_login(client, "Redir User", "redir@example.com")
    # Log out then log back in with malicious next parameter
    dash_tok = _extract_csrf_token(client.get("/dashboard").get_data(as_text=True))
    client.post("/logout", data={"csrf_token": dash_tok})

    login_tok = _extract_csrf_token(client.get("/login").get_data(as_text=True))
    resp = client.post(
        "/login?next=/\\evil.com",
        data={"csrf_token": login_tok, "email": "redir@example.com", "password": "Strong@Password1"},
    )
    assert resp.status_code == 302
    assert resp.headers["Location"].endswith("/dashboard")


def test_firebase_config_injection_and_csp():
    app = create_app("testing")
    app.config["FIREBASE_API_KEY"] = ""
    app.config["FIREBASE_PROJECT_ID"] = ""
    client = app.test_client()

    disabled_resp = client.get("/")
    assert "firebase-init.js" not in disabled_resp.get_data(as_text=True)
    assert "https://www.gstatic.com" not in disabled_resp.headers["Content-Security-Policy"]

    app.config["FIREBASE_API_KEY"] = "test-api-key"
    app.config["FIREBASE_PROJECT_ID"] = "test-project"
    app.config["FIREBASE_AUTH_DOMAIN"] = "test-project.firebaseapp.com"
    app.config["FIREBASE_MEASUREMENT_ID"] = "G-TEST1234"
    enabled_resp = client.get("/")
    html = enabled_resp.get_data(as_text=True)
    assert "firebaseConfigData" in html
    assert "firebase-init.js" in html
    assert "test-project" in html
    assert "https://www.gstatic.com" in enabled_resp.headers["Content-Security-Policy"]
    assert "https://*.google-analytics.com" in enabled_resp.headers["Content-Security-Policy"]


def test_vercel_entrypoint_production_smoke():
    import os
    import subprocess
    import sys

    env = os.environ.copy()
    env["VERCEL"] = "1"
    env["FLASK_ENV"] = "production"
    env["SECRET_KEY"] = "vercel-test-secret-key-at-least-32-chars"
    env.pop("DATABASE_URL", None)

    script = """
import api.index as api_index
app = api_index.app
assert app.config["DEBUG"] is False
assert app.config["SESSION_COOKIE_SECURE"] is True
assert app.config["BEHIND_PROXY"] is True
assert "tax_saving_assistant_instance" in app.instance_path
c = app.test_client()
for path in ("/", "/health", "/login", "/register", "/static/css/style.css", "/static/js/firebase-init.js"):
    r = c.get(path)
    assert r.status_code == 200, f"{path} returned {r.status_code}"
# Confirm Firebase config & CSP loaded from .env cleanly when configured
if app.config.get("FIREBASE_API_KEY") and app.config.get("FIREBASE_PROJECT_ID"):
    home = c.get("/")
    assert "firebase-init.js" in home.get_data(as_text=True)
    assert "https://www.gstatic.com" in home.headers["Content-Security-Policy"]
print("VERCEL_SMOKE_OK")
"""
    result = subprocess.run(
        [sys.executable, "-c", script],
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )
    assert "VERCEL_SMOKE_OK" in result.stdout
