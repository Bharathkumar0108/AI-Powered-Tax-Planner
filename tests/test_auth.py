"""Phase 2 authentication and security verification tests."""

import re

import pytest

from app import create_app
from app.models import User, db


def _extract_csrf_token(html: str) -> str:
    match = re.search(r'name="csrf_token"[^>]*value="([^"]+)"', html)
    assert match, "CSRF token not found in form HTML"
    return match.group(1)


@pytest.fixture
def app():
    application = create_app("testing")
    yield application


@pytest.fixture
def client(app):
    return app.test_client()


def _register_user(
    client,
    full_name="Aarav Sharma",
    email="aarav@example.com",
    password="Strong@Password1",
    confirm_password="Strong@Password1",
    follow_redirects=False,
):
    page = client.get("/register")
    assert page.status_code == 200
    token = _extract_csrf_token(page.get_data(as_text=True))
    return client.post(
        "/register",
        data={
            "csrf_token": token,
            "full_name": full_name,
            "email": email,
            "password": password,
            "confirm_password": confirm_password,
        },
        follow_redirects=follow_redirects,
    )


def _login_user(
    client,
    email="aarav@example.com",
    password="Strong@Password1",
    remember_me=False,
    follow_redirects=False,
):
    page = client.get("/login")
    assert page.status_code == 200
    token = _extract_csrf_token(page.get_data(as_text=True))
    data = {
        "csrf_token": token,
        "email": email,
        "password": password,
    }
    if remember_me:
        data["remember_me"] = "y"
    return client.post("/login", data=data, follow_redirects=follow_redirects)


def test_successful_registration_hashes_password(app, client):
    resp = _register_user(client, follow_redirects=True)
    assert resp.status_code == 200
    assert "Account created successfully" in resp.get_data(as_text=True)

    with app.app_context():
        user = User.query.filter_by(email="aarav@example.com").first()
        assert user is not None
        assert user.full_name == "Aarav Sharma"
        assert user.password_hash != "Strong@Password1"
        assert user.check_password("Strong@Password1") is True
        assert user.created_at is not None
        assert user.updated_at is not None
        assert user.password_hash not in repr(user)


def test_duplicate_email_registration_prevented(client):
    _register_user(client)
    resp = _register_user(client, email="AARAV@EXAMPLE.COM")
    assert resp.status_code == 400
    assert "already exists" in resp.get_data(as_text=True)


def test_invalid_email_rejected(client):
    resp = _register_user(client, email="not-an-email")
    assert resp.status_code == 400
    assert "valid email address" in resp.get_data(as_text=True)


def test_password_mismatch_rejected(client):
    resp = _register_user(client, confirm_password="Other@Password1")
    assert resp.status_code == 400
    assert "Passwords must match" in resp.get_data(as_text=True)


def test_weak_password_rejected(client):
    resp = _register_user(client, password="weak", confirm_password="weak")
    assert resp.status_code == 400
    assert "Password must include" in resp.get_data(as_text=True)


def test_successful_login_and_dashboard_access(client):
    _register_user(client)
    resp = _login_user(client, remember_me=True, follow_redirects=True)
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)
    assert "Welcome, Aarav Sharma" in html
    assert "password_hash" not in html
    assert "Strong@Password1" not in html


def test_incorrect_password_rejected(client):
    _register_user(client)
    resp = _login_user(client, password="Wrong@Password1")
    assert resp.status_code == 401
    assert "Invalid email address or password" in resp.get_data(as_text=True)


def test_logout_terminates_session(client):
    _register_user(client)
    _login_user(client, follow_redirects=True)

    dash = client.get("/dashboard")
    assert dash.status_code == 200
    token = _extract_csrf_token(dash.get_data(as_text=True))

    logout_resp = client.post("/logout", data={"csrf_token": token}, follow_redirects=True)
    assert logout_resp.status_code == 200
    assert "logged out securely" in logout_resp.get_data(as_text=True)

    protected = client.get("/dashboard")
    assert protected.status_code == 302
    assert "/login" in protected.headers["Location"]


def test_protected_routes_require_login(client):
    for route in ("/dashboard", "/profile"):
        resp = client.get(route)
        assert resp.status_code == 302
        assert "/login" in resp.headers["Location"]


def test_profile_update(app, client):
    _register_user(client)
    _login_user(client)

    profile_page = client.get("/profile")
    assert profile_page.status_code == 200
    html = profile_page.get_data(as_text=True)
    assert "Aarav Sharma" in html
    assert "aarav@example.com" in html
    token = _extract_csrf_token(html)

    update_resp = client.post(
        "/profile",
        data={"csrf_token": token, "full_name": "Aarav K. Sharma"},
        follow_redirects=True,
    )
    assert update_resp.status_code == 200
    updated_html = update_resp.get_data(as_text=True)
    assert "Your profile has been updated" in updated_html
    assert "Aarav K. Sharma" in updated_html

    with app.app_context():
        user = User.query.filter_by(email="aarav@example.com").first()
        assert user.full_name == "Aarav K. Sharma"


def test_csrf_protection_enforced(client):
    resp = client.post(
        "/register",
        data={
            "full_name": "No Token",
            "email": "notoken@example.com",
            "password": "Strong@Password1",
            "confirm_password": "Strong@Password1",
        },
    )
    assert resp.status_code == 400
    assert "Invalid or Expired Form Session" in resp.get_data(as_text=True)
