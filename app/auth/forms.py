"""WTForms definitions for registration, login, and profile management."""

import re

from flask_wtf import FlaskForm
from wtforms import BooleanField, PasswordField, StringField, SubmitField
from wtforms.validators import DataRequired, Email, EqualTo, Length, ValidationError

from app.models.user import User


def _strip(value: str | None) -> str | None:
    return value.strip() if isinstance(value, str) else value


def _normalize_email(value: str | None) -> str | None:
    return value.strip().lower() if isinstance(value, str) else value


def validate_password_strength(form, field) -> None:
    """Enforce a reasonable password policy without overly restrictive rules."""
    password = field.data or ""
    missing = []
    if len(password) < 8:
        missing.append("at least 8 characters")
    if not re.search(r"[A-Z]", password):
        missing.append("an uppercase letter")
    if not re.search(r"[a-z]", password):
        missing.append("a lowercase letter")
    if not re.search(r"\d", password):
        missing.append("a number")
    if not re.search(r"[^A-Za-z0-9]", password):
        missing.append("a special character")

    if missing:
        raise ValidationError(f"Password must include {', '.join(missing)}.")


class RegistrationForm(FlaskForm):
    """User account registration form."""

    full_name = StringField(
        "Full Name",
        filters=[_strip],
        validators=[
            DataRequired(message="Full name is required."),
            Length(min=2, max=120, message="Full name must be between 2 and 120 characters."),
        ],
    )
    email = StringField(
        "Email Address",
        filters=[_normalize_email],
        validators=[
            DataRequired(message="Email address is required."),
            Email(message="Please enter a valid email address."),
            Length(max=255, message="Email address must be 255 characters or fewer."),
        ],
    )
    password = PasswordField(
        "Password",
        validators=[
            DataRequired(message="Password is required."),
            Length(max=128, message="Password must be 128 characters or fewer."),
            validate_password_strength,
        ],
    )
    confirm_password = PasswordField(
        "Confirm Password",
        validators=[
            DataRequired(message="Please confirm your password."),
            EqualTo("password", message="Passwords must match."),
        ],
    )
    submit = SubmitField("Create Account")

    def validate_email(self, field) -> None:
        if field.data:
            existing = User.query.filter_by(email=field.data).first()
            if existing is not None:
                raise ValidationError("An account with this email address already exists.")


class LoginForm(FlaskForm):
    """User login form."""

    email = StringField(
        "Email Address",
        filters=[_normalize_email],
        validators=[
            DataRequired(message="Email address is required."),
            Email(message="Please enter a valid email address."),
            Length(max=255),
        ],
    )
    password = PasswordField(
        "Password",
        validators=[DataRequired(message="Password is required.")],
    )
    remember_me = BooleanField("Remember Me")
    submit = SubmitField("Login")


class ProfileForm(FlaskForm):
    """User profile update form."""

    full_name = StringField(
        "Full Name",
        filters=[_strip],
        validators=[
            DataRequired(message="Full name is required."),
            Length(min=2, max=120, message="Full name must be between 2 and 120 characters."),
        ],
    )
    submit = SubmitField("Save Changes")
