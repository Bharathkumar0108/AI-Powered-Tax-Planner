"""Authentication, dashboard placeholder, and user profile routes."""

from urllib.parse import urljoin, urlparse

from flask import Blueprint, current_app, flash, redirect, render_template, request, session, url_for
from flask_login import current_user, login_required, login_user, logout_user
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from app.ai.service import SlidingWindowRateLimiter
from app.auth.forms import LoginForm, ProfileForm, RegistrationForm
from app.models import db
from app.models.user import User

auth_bp = Blueprint("auth", __name__)
auth_rate_limiter = SlidingWindowRateLimiter()


def _client_key() -> str:
    return request.remote_addr or "unknown"


def _is_safe_redirect(target: str | None) -> bool:
    """Allow redirects only to relative paths on the same host."""
    if not target or "\\" in target:
        return False
    parsed_target = urlparse(target)
    if parsed_target.scheme or parsed_target.netloc:
        return False
    host_url = urlparse(request.host_url)
    redirect_url = urlparse(urljoin(request.host_url, target))
    return (
        redirect_url.scheme in ("http", "https")
        and host_url.netloc == redirect_url.netloc
        and target.startswith("/")
        and not target.startswith("//")
    )


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("auth.dashboard"))

    form = RegistrationForm()
    if request.method == "POST":
        if not auth_rate_limiter.allow(
            _client_key(),
            int(current_app.config.get("AUTH_RATE_LIMIT_REQUESTS", 20)),
            int(current_app.config.get("AUTH_RATE_LIMIT_WINDOW_SECONDS", 60)),
        ):
            flash("Too many attempts. Please wait a minute and try again.", "error")
            return render_template("auth/register.html", form=form), 429

    if form.validate_on_submit():
        user = User(
            full_name=form.full_name.data,
            email=form.email.data,
        )
        user.set_password(form.password.data)

        try:
            db.session.add(user)
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            form.email.errors.append("An account with this email address already exists.")
            return render_template("auth/register.html", form=form), 400
        except SQLAlchemyError:
            db.session.rollback()
            current_app.logger.exception("Failed to register user")
            flash("Unable to create your account right now. Please try again.", "error")
            return render_template("auth/register.html", form=form), 500

        flash("Account created successfully. Please log in to continue.", "success")
        return redirect(url_for("auth.login"))

    status = 400 if request.method == "POST" else 200
    return render_template("auth/register.html", form=form), status


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("auth.dashboard"))

    form = LoginForm()
    if request.method == "POST":
        if not auth_rate_limiter.allow(
            _client_key(),
            int(current_app.config.get("AUTH_RATE_LIMIT_REQUESTS", 20)),
            int(current_app.config.get("AUTH_RATE_LIMIT_WINDOW_SECONDS", 60)),
        ):
            flash("Too many login attempts. Please wait a minute and try again.", "error")
            return render_template("auth/login.html", form=form), 429

    if form.validate_on_submit():
        user = User.query.filter_by(email=form.email.data).first()
        if user is None or not user.check_password(form.password.data):
            flash("Invalid email address or password.", "error")
            return render_template("auth/login.html", form=form), 401

        login_user(user, remember=form.remember_me.data)
        session.permanent = True
        flash(f"Welcome back, {user.full_name}.", "success")

        next_page = request.args.get("next")
        if _is_safe_redirect(next_page):
            return redirect(next_page)
        return redirect(url_for("auth.dashboard"))

    status = 400 if request.method == "POST" else 200
    return render_template("auth/login.html", form=form), status


@auth_bp.route("/logout", methods=["POST"])
@login_required
def logout():
    logout_user()
    session.clear()
    flash("You have been logged out securely.", "info")
    return redirect(url_for("auth.login"))


@auth_bp.route("/dashboard")
@login_required
def dashboard():
    from app.models.income import DEFAULT_FINANCIAL_YEAR, IncomeDetails

    income_record = IncomeDetails.query.filter_by(
        user_id=current_user.id,
        financial_year=DEFAULT_FINANCIAL_YEAR,
    ).first()
    return render_template(
        "auth/dashboard.html",
        income_record=income_record,
        default_fy=DEFAULT_FINANCIAL_YEAR,
    )


@auth_bp.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    form = ProfileForm(obj=current_user)
    if form.validate_on_submit():
        current_user.full_name = form.full_name.data
        try:
            db.session.commit()
        except SQLAlchemyError:
            db.session.rollback()
            current_app.logger.exception("Failed to update user profile for id=%s", current_user.id)
            flash("Unable to update your profile right now. Please try again.", "error")
            return render_template("auth/profile.html", form=form), 500

        flash("Your profile has been updated.", "success")
        return redirect(url_for("auth.profile"))

    status = 400 if request.method == "POST" else 200
    return render_template("auth/profile.html", form=form), status
