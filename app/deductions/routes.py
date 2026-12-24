"""Routes for managing deductions, viewing dashboard limits, and running optimisation."""

from decimal import Decimal

from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from app.deductions.forms import DeductionDetailsForm
from app.models import DeductionDetails, IncomeDetails, db
from app.models.income import DEFAULT_FINANCIAL_YEAR
from app.tax import tax_rules
from app.tax.calculator import build_tax_input_from_record, compare_regimes
from app.tax.deductions import (
    build_deduction_input_from_record,
    calculate_house_property_24b,
    calculate_hra_exemption,
    summarize_deductions_for_dashboard,
)
from app.tax.optimizer import generate_optimisation_report
from app.tax.tax_utils import ZERO, calculate_age_for_fy

deductions_bp = Blueprint("deductions", __name__, url_prefix="/deductions")

MONEY_FIELDS = (
    "ppf_80c",
    "epf_80c",
    "elss_80c",
    "lic_80c",
    "tuition_fees_80c",
    "home_loan_principal_80c",
    "other_80c",
    "health_ins_self_spouse",
    "health_ins_children",
    "health_ins_parents",
    "preventive_checkup_self_family",
    "preventive_checkup_parents",
    "nps_employee_80ccd_1",
    "nps_voluntary_80ccd_1b",
    "nps_employer_80ccd_2",
    "home_loan_interest",
    "hp_annual_rent_received",
    "hp_municipal_taxes_paid",
    "edu_loan_interest_80e",
    "donation_80g_amount",
    "savings_interest_80tta",
    "senior_fd_interest_80ttb",
    "hra_basic_salary",
    "hra_dearness_allowance",
    "hra_received",
    "hra_rent_paid",
)

BOOL_FIELDS = (
    "self_or_spouse_senior",
    "parents_senior",
    "health_ins_paid_non_cash",
    "is_govt_employee",
    "property_completed_within_5y",
    "donation_80g_non_cash",
)

SELECT_FIELDS = (
    "financial_year",
    "hp_property_type",
    "home_loan_purpose",
    "donation_80g_category",
    "disability_80u_level",
    "dependent_disability_80dd_level",
    "hra_city_type",
)


def _to_money(val: Decimal | None) -> Decimal:
    if val is None:
        return ZERO
    return Decimal(val).quantize(Decimal("0.01"))


def _populate_deduction_record(record: DeductionDetails, form: DeductionDetailsForm) -> None:
    for name in MONEY_FIELDS:
        setattr(record, name, _to_money(getattr(form, name).data))
    for name in BOOL_FIELDS:
        setattr(record, name, bool(getattr(form, name).data))
    for name in SELECT_FIELDS:
        setattr(record, name, getattr(form, name).data)
    record.home_loan_sanction_date = form.home_loan_sanction_date.data


@deductions_bp.route("", methods=["GET", "POST"])
@login_required
def manage():
    """Create or update FY 2025-26 deductions for the authenticated user."""
    income_record = IncomeDetails.query.filter_by(
        user_id=current_user.id,
        financial_year=DEFAULT_FINANCIAL_YEAR,
    ).first()
    record = DeductionDetails.query.filter_by(
        user_id=current_user.id,
        financial_year=DEFAULT_FINANCIAL_YEAR,
    ).first()

    if request.method == "GET":
        if record is not None:
            form = DeductionDetailsForm(obj=record)
        else:
            prefill = {"financial_year": DEFAULT_FINANCIAL_YEAR}
            if income_record is not None:
                prefill.update(
                    hra_basic_salary=income_record.basic_salary,
                    hra_dearness_allowance=income_record.dearness_allowance,
                    hra_received=income_record.hra,
                    savings_interest_80tta=income_record.savings_interest,
                    hp_annual_rent_received=income_record.rental_income,
                )
            form = DeductionDetailsForm(**prefill)
        return (
            render_template(
                "deductions/form.html",
                form=form,
                record=record,
                income_record=income_record,
                is_edit=record is not None,
            ),
            200,
        )

    form = DeductionDetailsForm()
    if form.validate_on_submit():
        target_fy = form.financial_year.data
        existing = DeductionDetails.query.filter_by(
            user_id=current_user.id,
            financial_year=target_fy,
        ).first()
        is_update = existing is not None
        target = existing if is_update else DeductionDetails(user_id=current_user.id)
        _populate_deduction_record(target, form)

        if not is_update:
            db.session.add(target)

        try:
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            flash(f"A deduction record already exists for {target_fy}.", "error")
            return (
                render_template(
                    "deductions/form.html",
                    form=form,
                    record=existing,
                    income_record=income_record,
                    is_edit=True,
                ),
                400,
            )
        except SQLAlchemyError:
            db.session.rollback()
            current_app.logger.error("Failed to save deductions for user_id=%s", current_user.id)
            flash("Unable to save your deductions right now. Please try again.", "error")
            return (
                render_template(
                    "deductions/form.html",
                    form=form,
                    record=record,
                    income_record=income_record,
                    is_edit=record is not None,
                ),
                500,
            )

        action = "updated" if is_update else "saved"
        flash(f"Deduction details for {target.financial_year} {action} successfully.", "success")
        return redirect(url_for("deductions.dashboard"))

    return (
        render_template(
            "deductions/form.html",
            form=form,
            record=record,
            income_record=income_record,
            is_edit=record is not None,
        ),
        400,
    )


@deductions_bp.route("/dashboard")
@login_required
def dashboard():
    """Display deduction summary, progress bars, regime eligibility, and optimisation engine."""
    income_record = IncomeDetails.query.filter_by(
        user_id=current_user.id,
        financial_year=DEFAULT_FINANCIAL_YEAR,
    ).first()
    ded_record = DeductionDetails.query.filter_by(
        user_id=current_user.id,
        financial_year=DEFAULT_FINANCIAL_YEAR,
    ).first()

    summary_rows = []
    comparison = None
    opt_report = None
    hra_old = None
    hp_old = None
    total_eligible_old = ZERO
    total_eligible_new = ZERO
    total_max_known = ZERO
    sync_warnings: list[str] = []

    if income_record is not None:
        ded_input = build_deduction_input_from_record(ded_record)
        tax_input = build_tax_input_from_record(income_record, ded_input)
        comparison = compare_regimes(tax_input)
        opt_report = generate_optimisation_report(tax_input)

        if ded_record is not None:
            if ded_record.hra_rent_paid > ZERO and (
                ded_record.hra_basic_salary != income_record.basic_salary
                or ded_record.hra_dearness_allowance != income_record.dearness_allowance
                or ded_record.hra_received != income_record.hra
            ):
                sync_warnings.append(
                    "HRA calculation inputs in Deductions differ from your saved Income Details. Update Deductions if your salary changed."
                )
            if (
                ded_record.hp_property_type == "let_out"
                and income_record.rental_income > ZERO
                and ded_record.hp_annual_rent_received != income_record.rental_income
            ):
                sync_warnings.append(
                    "Let-out annual rent in Deductions differs from Rental Income in Income Details. Verify both figures match."
                )

        if ded_input is not None:
            is_resident = income_record.residential_status in tax_rules.RESIDENT_STATUSES_FOR_87A
            age = calculate_age_for_fy(income_record.date_of_birth)
            summary_rows = summarize_deductions_for_dashboard(
                ded_input,
                age=age,
                is_resident=is_resident,
                employment_type=income_record.employment_type,
                salary_basic_plus_da=income_record.basic_salary + income_record.dearness_allowance,
                savings_interest_income=income_record.savings_interest,
                fd_interest_income=income_record.fd_interest,
                gross_total_income=comparison.old_regime.gross_total_income,
            )
            hra_old = calculate_hra_exemption(
                regime="old",
                employment_type=income_record.employment_type,
                basic_salary=ded_input.hra_basic_salary,
                dearness_allowance=ded_input.hra_dearness_allowance,
                hra_received=ded_input.hra_received,
                rent_paid=ded_input.hra_rent_paid,
                city_type=ded_input.hra_city_type,
            )
            hp_old = calculate_house_property_24b(regime="old", claims=ded_input)
            total_eligible_old = sum((r.eligible_old for r in summary_rows), ZERO)
            total_eligible_new = sum((r.eligible_new for r in summary_rows), ZERO)
            total_max_known = sum((r.max_limit for r in summary_rows if r.max_limit is not None), ZERO)

    return render_template(
        "deductions/dashboard.html",
        income_record=income_record,
        ded_record=ded_record,
        summary_rows=summary_rows,
        comparison=comparison,
        opt_report=opt_report,
        hra_old=hra_old,
        hp_old=hp_old,
        total_eligible_old=total_eligible_old,
        total_eligible_new=total_eligible_new,
        total_max_known=total_max_known,
        sync_warnings=sync_warnings,
        default_fy=DEFAULT_FINANCIAL_YEAR,
        official_sources=tax_rules.OFFICIAL_SOURCES,
    )


@deductions_bp.route("/<int:record_id>/delete", methods=["POST"])
@login_required
def delete(record_id: int):
    """Delete a saved deduction record strictly owned by the authenticated user."""
    record = db.session.get(DeductionDetails, record_id)
    if record is None:
        abort(404)
    if record.user_id != current_user.id:
        abort(403)

    try:
        db.session.delete(record)
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        current_app.logger.error("Failed to delete deduction record_id=%s", record_id)
        flash("Unable to delete deduction record right now. Please try again.", "error")
        return redirect(url_for("deductions.dashboard"))

    flash("Deduction details deleted successfully.", "info")
    return redirect(url_for("deductions.dashboard"))
