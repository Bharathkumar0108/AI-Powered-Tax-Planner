"""Routes for the deterministic Indian Income Tax Calculator (FY 2025-26)."""

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from app.models.deduction import DeductionDetails
from app.models.income import DEFAULT_FINANCIAL_YEAR, IncomeDetails
from app.tax import tax_rules
from app.tax.calculator import build_tax_input_from_record, compare_regimes
from app.tax.deductions import build_deduction_input_from_record
from app.tax.optimizer import generate_optimisation_report

tax_bp = Blueprint("tax", __name__, url_prefix="/tax")


@tax_bp.route("", methods=["GET", "POST"])
@login_required
def calculator():
    """Display saved income & deduction summary and run Old vs New regime comparison on demand."""
    selected_fy = (
        request.form.get("financial_year")
        or request.args.get("fy")
        or DEFAULT_FINANCIAL_YEAR
    ).strip()

    if selected_fy != tax_rules.FINANCIAL_YEAR:
        selected_fy = tax_rules.FINANCIAL_YEAR

    record = IncomeDetails.query.filter_by(
        user_id=current_user.id,
        financial_year=selected_fy,
    ).first()
    ded_record = DeductionDetails.query.filter_by(
        user_id=current_user.id,
        financial_year=selected_fy,
    ).first()

    comparison = None
    opt_report = None
    if record is not None and request.method == "POST":
        ded_input = build_deduction_input_from_record(ded_record)
        tax_input = build_tax_input_from_record(record, ded_input)
        comparison = compare_regimes(tax_input)
        opt_report = generate_optimisation_report(tax_input)
        flash("Tax comparison calculated using statutory FY 2025–26 rules and saved deductions.", "success")
    elif record is None and request.method == "POST":
        flash("Please enter your income details before calculating tax.", "warning")
        return redirect(url_for("income.manage"))

    return render_template(
        "tax/calculator.html",
        record=record,
        ded_record=ded_record,
        selected_fy=selected_fy,
        assessment_year=tax_rules.ASSESSMENT_YEAR,
        comparison=comparison,
        opt_report=opt_report,
        official_sources=tax_rules.OFFICIAL_SOURCES,
    )
