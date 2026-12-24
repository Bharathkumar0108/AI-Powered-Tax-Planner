"""Phase 1 foundation verification tests."""

import pytest
from sqlalchemy import text

from app import create_app
from app.models import db


@pytest.fixture
def app():
    application = create_app("testing")
    yield application


@pytest.fixture
def client(app):
    return app.test_client()


def test_app_creates_with_sqlite_uri(app):
    assert app.config["SQLALCHEMY_DATABASE_URI"].startswith("sqlite:///")
    assert app.config["DEBUG"] is False
    assert app.config["TESTING"] is True


def test_development_config_enables_debug():
    dev_app = create_app("development")
    assert dev_app.config["DEBUG"] is True
    assert dev_app.config["SQLALCHEMY_DATABASE_URI"].startswith("sqlite:///")


def test_production_requires_secret_key(monkeypatch):
    monkeypatch.delenv("SECRET_KEY", raising=False)
    from app.config import ProductionConfig

    monkeypatch.setattr(ProductionConfig, "SECRET_KEY", None)
    with pytest.raises(ValueError, match="SECRET_KEY"):
        create_app("production")


def test_sqlite_query_works(app):
    with app.app_context():
        result = db.session.execute(text("SELECT 1")).scalar()
        assert result == 1


def test_base_template_loads(client):
    response = client.get("/")
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert "Tax Saving Assistant" in html
    assert "/static/css/style.css" in html
    assert "/static/js/main.js" in html


def test_static_assets_load(client):
    css_resp = client.get("/static/css/style.css")
    assert css_resp.status_code == 200
    assert "--navy-900" in css_resp.get_data(as_text=True)

    js_resp = client.get("/static/js/main.js")
    assert js_resp.status_code == 200
    assert "initHealthCheck" in js_resp.get_data(as_text=True)


def test_health_endpoint(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.get_json() == {"status": "ok", "database": "connected"}
