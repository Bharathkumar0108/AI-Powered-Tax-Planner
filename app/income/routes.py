"""Routes for entering, viewing, and updating taxpayer income details."""

from decimal import Decimal

from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from app.income.forms import IncomeDetailsForm
from app.models import db
from app.models.income import DEFAULT_FINANCIAL_YEAR, IncomeDetails

income_bp = Blueprint("income", __name__, url_prefix="/income")

SALARY_FIELDS = (
    "basic_salary",
    "dearness_allowance",
    "hra",
    "special_allowance",
    "other_allowances",
    "annual_bonus",
    "other_taxable_salary",
)

OTHER_INCOME_FIELDS = (
    "savings_interest",
    "fd_interest",
    "rental_income",
    "dividend_income",
    "capital_gains",
    "other_income",
)


def _to_money(value: Decimal | None) -> Decimal:
    if value is None:
        return Decimal("0.00")
    return Decimal(value).quantize(Decimal("0.01"))


def _populate_record_from_form(record: IncomeDetails, form: IncomeDetailsForm) -> None:
    record.full_name = form.full_name.data
    record.date_of_birth = form.date_of_birth.data
    record.residential_status = form.residential_status.data
    record.employment_type = form.employment_type.data
    record.financial_year = form.financial_year.data

    for field_name in SALARY_FIELDS + OTHER_INCOME_FIELDS:
        setattr(record, field_name, _to_money(getattr(form, field_name).data))


def _get_owned_record_or_error(record_id: int) -> IncomeDetails:
    record = db.session.get(IncomeDetails, record_id)
    if record is None:
        abort(404)
    if record.user_id != current_user.id:
        abort(403)
    return record


@income_bp.route("", methods=["GET", "POST"])
@login_required
def manage():
    """Create or update the authenticated user's income details for the financial year."""
    selected_fy = request.args.get("fy", DEFAULT_FINANCIAL_YEAR).strip()
    record = IncomeDetails.query.filter_by(
        user_id=current_user.id,
        financial_year=selected_fy,
    ).first()

    if request.method == "GET":
        if record is not None:
            form = IncomeDetailsForm(obj=record)
        else:
            form = IncomeDetailsForm(
                full_name=current_user.full_name,
                financial_year=DEFAULT_FINANCIAL_YEAR,
            )
        return render_template("income/form.html", form=form, record=record, is_edit=record is not None), 200

    form = IncomeDetailsForm()
    if form.validate_on_submit():
        target_fy = form.financial_year.data
        existing = IncomeDetails.query.filter_by(
            user_id=current_user.id,
            financial_year=target_fy,
        ).first()

        is_update = existing is not None
        target = existing if is_update else IncomeDetails(user_id=current_user.id)
        _populate_record_from_form(target, form)

        if not is_update:
            db.session.add(target)

        try:
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            flash(f"An income record already exists for {target_fy}. Please update the existing record.", "error")
            return render_template("income/form.html", form=form, record=existing, is_edit=True), 400
        except SQLAlchemyError:
            db.session.rollback()
            current_app.logger.error("Failed to save income details for user_id=%s", current_user.id)
            flash("Unable to save your income details right now. Please try again.", "error")
            return render_template("income/form.html", form=form, record=record, is_edit=record is not None), 500

        action_word = "updated" if is_update else "saved"
        flash(f"Income details for {target.financial_year} {action_word} successfully.", "success")
        return redirect(url_for("income.detail", record_id=target.id))

    return render_template("income/form.html", form=form, record=record, is_edit=record is not None), 400


@income_bp.route("/view")
@login_required
def view():
    """Convenience route to view the current user's FY 2025-26 income summary."""
    record = IncomeDetails.query.filter_by(
        user_id=current_user.id,
        financial_year=DEFAULT_FINANCIAL_YEAR,
    ).first()
    if record is None:
        flash("You have not entered income details for FY 2025–26 yet.", "info")
        return redirect(url_for("income.manage"))
    return redirect(url_for("income.detail", record_id=record.id))


@income_bp.route("/<int:record_id>")
@login_required
def detail(record_id: int):
    """Display saved income details belonging strictly to the authenticated user."""
    record = _get_owned_record_or_error(record_id)
    return render_template("income/view.html", record=record)


@income_bp.route("/<int:record_id>/edit", methods=["GET", "POST"])
@login_required
def edit(record_id: int):
    """Edit a specific saved income record owned by the authenticated user."""
    record = _get_owned_record_or_error(record_id)

    if request.method == "GET":
        form = IncomeDetailsForm(obj=record)
        return render_template("income/form.html", form=form, record=record, is_edit=True), 200

    form = IncomeDetailsForm()
    if form.validate_on_submit():
        new_fy = form.financial_year.data
        conflict = IncomeDetails.query.filter(
            IncomeDetails.user_id == current_user.id,
            IncomeDetails.financial_year == new_fy,
            IncomeDetails.id != record.id,
        ).first()
        if conflict is not None:
            form.financial_year.errors.append(
                f"Another record already exists for {new_fy}. Please edit that record instead."
            )
            return render_template("income/form.html", form=form, record=record, is_edit=True), 400

        _populate_record_from_form(record, form)
        try:
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            flash(f"A record for {new_fy} already exists.", "error")
            return render_template("income/form.html", form=form, record=record, is_edit=True), 400
        except SQLAlchemyError:
            db.session.rollback()
            current_app.logger.error("Failed to update income details record_id=%s", record.id)
            flash("Unable to update your income details right now. Please try again.", "error")
            return render_template("income/form.html", form=form, record=record, is_edit=True), 500

        flash(f"Income details for {record.financial_year} updated successfully.", "success")
        return redirect(url_for("income.detail", record_id=record.id))

    return render_template("income/form.html", form=form, record=record, is_edit=True), 400


@income_bp.route("/<int:record_id>/delete", methods=["POST"])
@login_required
def delete(record_id: int):
    """Delete a saved income record strictly owned by the authenticated user."""
    record = _get_owned_record_or_error(record_id)
    fy = record.financial_year
    try:
        db.session.delete(record)
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        current_app.logger.error("Failed to delete income details record_id=%s", record_id)
        flash("Unable to delete your income details right now. Please try again.", "error")
        return redirect(url_for("income.detail", record_id=record_id))

    flash(f"Income details for {fy} deleted successfully.", "info")
    return redirect(url_for("auth.dashboard"))
