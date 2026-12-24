"""Application factory for Tax Saving Assistant."""

import logging
import os
import sqlite3
import tempfile
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation

from flask import Flask, jsonify, render_template, request
from flask_login import LoginManager, current_user
from flask_wtf.csrf import CSRFError, CSRFProtect
from sqlalchemy import event, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError

from app.config import config_by_name
from app.models import ChatMessage, Conversation, DeductionDetails, IncomeDetails, TaxReport, User, db  # noqa: F401

login_manager = LoginManager()
csrf = CSRFProtect()


@event.listens_for(Engine, "connect")
def _set_sqlite_foreign_keys(dbapi_connection, connection_record) -> None:
    """Enforce SQLite foreign key constraints (ON DELETE CASCADE) per connection."""
    if isinstance(dbapi_connection, sqlite3.Connection):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


def create_app(config_name: str | None = None) -> Flask:
    """Create and configure a Flask application instance.

    Args:
        config_name: One of 'development', 'testing', or 'production'.
            Defaults to the FLASK_ENV environment variable, or 'development'.
    """
    instance_path = (
        os.path.join(tempfile.gettempdir(), "tax_saving_assistant_instance")
        if os.environ.get("VERCEL")
        else None
    )
    app = Flask(
        __name__,
        instance_relative_config=True,
        instance_path=instance_path,
    )

    env = (config_name or os.environ.get("FLASK_ENV") or "development").strip().lower()
    config_class = config_by_name.get(env)
    if config_class is None:
        valid = ", ".join(sorted(k for k in config_by_name if k != "default"))
        raise ValueError(f"Unknown configuration '{env}'. Choose from: {valid}.")

    app.config.from_object(config_class)

    if not app.config.get("SECRET_KEY"):
        env_secret = os.environ.get("SECRET_KEY")
        if env_secret:
            app.config["SECRET_KEY"] = env_secret
        else:
            raise ValueError("SECRET_KEY must be set in the environment for production.")

    if app.config.get("BEHIND_PROXY"):
        from werkzeug.middleware.proxy_fix import ProxyFix

        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_prefix=1)

    # Configure concise, privacy-safe application logging (never logs passwords or amounts).
    if not app.testing:
        log_level = logging.DEBUG if app.debug else logging.INFO
        logging.basicConfig(
            level=log_level,
            format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
        )
        app.logger.setLevel(log_level)

    # Ensure the instance directory exists for the SQLite database file.
    os.makedirs(app.instance_path, exist_ok=True)

    db.init_app(app)
    csrf.init_app(app)

    login_manager.init_app(app)
    login_manager.login_view = "auth.login"
    login_manager.login_message = "Please log in to access this page."
    login_manager.login_message_category = "warning"
    # On serverless edge platforms client IPs can vary per hop; "basic" avoids false logouts.
    login_manager.session_protection = "basic" if os.environ.get("VERCEL") else "strong"

    @login_manager.user_loader
    def load_user(user_id: str) -> User | None:
        try:
            return db.session.get(User, int(user_id))
        except (TypeError, ValueError):
            return None

    with app.app_context():
        db.create_all()

    from app.ai import ai_bp
    from app.auth import auth_bp
    from app.deductions import deductions_bp
    from app.income import income_bp
    from app.reports import reports_bp
    from app.tax import tax_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(income_bp)
    app.register_blueprint(deductions_bp)
    app.register_blueprint(tax_bp)
    app.register_blueprint(ai_bp)
    app.register_blueprint(reports_bp)

    @app.after_request
    def apply_security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault("Permissions-Policy", "geolocation=(), microphone=(), camera=()")
        script_src = "'self' https://cdn.jsdelivr.net"
        img_src = "'self' data:"
        connect_src = "'self'"
        if app.config.get("FIREBASE_API_KEY") and app.config.get("FIREBASE_PROJECT_ID"):
            script_src += " https://www.gstatic.com https://www.googletagmanager.com"
            img_src += " https://*.google-analytics.com https://*.googletagmanager.com"
            connect_src += (
                " https://*.googleapis.com"
                " https://*.google-analytics.com"
                " https://*.analytics.google.com"
                " https://www.googletagmanager.com"
            )
        response.headers.setdefault(
            "Content-Security-Policy",
            "default-src 'self'; "
            f"script-src {script_src}; "
            "style-src 'self' 'unsafe-inline'; "
            f"img-src {img_src}; "
            f"connect-src {connect_src}; "
            "font-src 'self'; "
            "frame-ancestors 'none'; "
            "base-uri 'self'; "
            "form-action 'self';",
        )
        if app.config.get("SESSION_COOKIE_SECURE"):
            response.headers.setdefault(
                "Strict-Transport-Security",
                "max-age=31536000; includeSubDomains",
            )
        if current_user.is_authenticated and not request.path.startswith("/static/"):
            response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
            response.headers["Pragma"] = "no-cache"
        return response

    @app.template_filter("format_inr")
    def format_inr(value) -> str:
        """Format a numeric value using Indian Rupee grouping (e.g., ₹12,34,567.00)."""
        try:
            amount = Decimal(str(value if value is not None else "0")).quantize(Decimal("0.01"))
        except (InvalidOperation, ValueError):
            amount = Decimal("0.00")

        sign = "-" if amount < 0 else ""
        abs_str = f"{abs(amount):.2f}"
        int_part, dec_part = abs_str.split(".")

        if len(int_part) > 3:
            last_three = int_part[-3:]
            rest = int_part[:-3]
            groups = []
            while len(rest) > 2:
                groups.insert(0, rest[-2:])
                rest = rest[:-2]
            if rest:
                groups.insert(0, rest)
            int_part = ",".join(groups) + "," + last_three

        return f"{sign}₹{int_part}.{dec_part}"

    @app.context_processor
    def inject_globals() -> dict:
        firebase_config = None
        if app.config.get("FIREBASE_API_KEY") and app.config.get("FIREBASE_PROJECT_ID"):
            firebase_config = {
                "apiKey": app.config["FIREBASE_API_KEY"],
                "authDomain": app.config.get("FIREBASE_AUTH_DOMAIN", ""),
                "projectId": app.config["FIREBASE_PROJECT_ID"],
                "storageBucket": app.config.get("FIREBASE_STORAGE_BUCKET", ""),
                "messagingSenderId": app.config.get("FIREBASE_MESSAGING_SENDER_ID", ""),
                "appId": app.config.get("FIREBASE_APP_ID", ""),
            }
            if app.config.get("FIREBASE_MEASUREMENT_ID"):
                firebase_config["measurementId"] = app.config["FIREBASE_MEASUREMENT_ID"]
        return {
            "current_year": datetime.now(timezone.utc).year,
            "firebase_config": firebase_config,
        }

    @app.route("/")
    def index():
        return render_template("base.html")

    @app.route("/health")
    def health():
        try:
            db.session.execute(text("SELECT 1"))
            return jsonify({"status": "ok", "database": "connected"}), 200
        except SQLAlchemyError:
            app.logger.exception("Database health check failed")
            return jsonify({"status": "error", "database": "unavailable"}), 500

    @app.errorhandler(CSRFError)
    def handle_csrf_error(error):
        return (
            render_template(
                "error.html",
                code=400,
                title="Invalid or Expired Form Session",
                message="Your form session expired or could not be verified. Please refresh the page and try again.",
            ),
            400,
        )

    @app.errorhandler(403)
    def handle_forbidden(error):
        return (
            render_template(
                "error.html",
                code=403,
                title="Access Denied",
                message="You do not have permission to view or modify this record.",
            ),
            403,
        )

    @app.errorhandler(404)
    def handle_not_found(error):
        return (
            render_template(
                "error.html",
                code=404,
                title="Page Not Found",
                message="The page you requested could not be found.",
            ),
            404,
        )

    @app.errorhandler(413)
    def handle_too_large(error):
        return (
            render_template(
                "error.html",
                code=413,
                title="Request Too Large",
                message="The submitted request exceeds the maximum allowed size.",
            ),
            413,
        )

    @app.errorhandler(500)
    def handle_server_error(error):
        db.session.rollback()
        return (
            render_template(
                "error.html",
                code=500,
                title="Something Went Wrong",
                message="An unexpected error occurred. Please try again shortly.",
            ),
            500,
        )

    return app
