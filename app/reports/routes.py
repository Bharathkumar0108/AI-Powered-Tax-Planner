"""Routes for Tax Summary, Regime/Income/Deduction/Savings Analytics, PDF Generation & History."""

from flask import Blueprint, abort, current_app, flash, redirect, render_template, send_file, url_for
from flask_login import current_user, login_required
from sqlalchemy.exc import SQLAlchemyError

from app.models import DeductionDetails, IncomeDetails, TaxReport, db
from app.models.income import DEFAULT_FINANCIAL_YEAR
from app.reports.analytics import build_analytics_data
from app.reports.pdf_generator import generate_tax_pdf, resolve_safe_report_path
from app.tax import tax_rules

reports_bp = Blueprint("reports", __name__, url_prefix="/reports")


def _load_user_analytics():
    income_record = IncomeDetails.query.filter_by(
        user_id=current_user.id,
        financial_year=DEFAULT_FINANCIAL_YEAR,
    ).first()
    if income_record is None:
        return None
    deduction_record = DeductionDetails.query.filter_by(
        user_id=current_user.id,
        financial_year=DEFAULT_FINANCIAL_YEAR,
    ).first()
    return build_analytics_data(income_record, deduction_record)


def _get_owned_report_or_error(report_id: int) -> TaxReport:
    report = db.session.get(TaxReport, report_id)
    if report is None:
        abort(404)
    if report.user_id != current_user.id:
        abort(403)
    return report


@reports_bp.route("")
@login_required
def summary():
    analytics = _load_user_analytics()
    return render_template(
        "reports/summary.html",
        analytics=analytics,
        active_tab="summary",
        default_fy=DEFAULT_FINANCIAL_YEAR,
        official_sources=tax_rules.OFFICIAL_SOURCES,
    )


@reports_bp.route("/comparison")
@login_required
def comparison():
    analytics = _load_user_analytics()
    return render_template(
        "reports/comparison.html",
        analytics=analytics,
        active_tab="comparison",
        default_fy=DEFAULT_FINANCIAL_YEAR,
        official_sources=tax_rules.OFFICIAL_SOURCES,
    )


@reports_bp.route("/income")
@login_required
def income_analytics():
    analytics = _load_user_analytics()
    return render_template(
        "reports/income.html",
        analytics=analytics,
        active_tab="income",
        default_fy=DEFAULT_FINANCIAL_YEAR,
        official_sources=tax_rules.OFFICIAL_SOURCES,
    )


@reports_bp.route("/deductions")
@login_required
def deduction_analytics():
    analytics = _load_user_analytics()
    return render_template(
        "reports/deductions.html",
        analytics=analytics,
        active_tab="deductions",
        default_fy=DEFAULT_FINANCIAL_YEAR,
        official_sources=tax_rules.OFFICIAL_SOURCES,
    )


@reports_bp.route("/savings")
@login_required
def savings_analytics():
    analytics = _load_user_analytics()
    return render_template(
        "reports/savings.html",
        analytics=analytics,
        active_tab="savings",
        default_fy=DEFAULT_FINANCIAL_YEAR,
        official_sources=tax_rules.OFFICIAL_SOURCES,
    )


@reports_bp.route("/generate", methods=["POST"])
@login_required
def generate_pdf():
    analytics = _load_user_analytics()
    if analytics is None:
        flash("Please enter your income details before generating a PDF report.", "warning")
        return redirect(url_for("income.manage"))

    try:
        filename, size_bytes = generate_tax_pdf(analytics, current_app.instance_path)
    except Exception:
        current_app.logger.exception("Failed to generate PDF report for user_id=%s", current_user.id)
        flash("Unable to generate PDF report right now. Please try again.", "error")
        return redirect(url_for("reports.summary"))

    comp = analytics.comparison
    report = TaxReport(
        user_id=current_user.id,
        financial_year=comp.financial_year,
        assessment_year=comp.assessment_year,
        title=f"Tax Summary Report – {comp.financial_year} ({comp.assessment_year})",
        filename=filename,
        file_size_bytes=size_bytes,
        old_regime_tax=comp.old_regime.final_tax,
        new_regime_tax=comp.new_regime.final_tax,
        lower_tax_regime=comp.lower_tax_regime,
        is_complete=comp.is_complete,
    )

    try:
        db.session.add(report)
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        try:
            resolve_safe_report_path(current_app.instance_path, filename).unlink(missing_ok=True)
        except ValueError:
            pass
        current_app.logger.error("Failed to save report metadata for user_id=%s", current_user.id)
        flash("Unable to save report metadata right now. Please try again.", "error")
        return redirect(url_for("reports.summary"))

    flash("PDF report generated successfully and saved to Report History.", "success")
    return redirect(url_for("reports.history"))


@reports_bp.route("/history")
@login_required
def history():
    from flask import request

    page = max(1, request.args.get("page", 1, type=int))
    pagination = (
        TaxReport.query.filter_by(user_id=current_user.id)
        .order_by(TaxReport.created_at.desc(), TaxReport.id.desc())
        .paginate(page=page, per_page=10, error_out=False)
    )
    return render_template(
        "reports/history.html",
        reports=pagination.items,
        pagination=pagination,
        active_tab="history",
        default_fy=DEFAULT_FINANCIAL_YEAR,
        official_sources=tax_rules.OFFICIAL_SOURCES,
    )


@reports_bp.route("/<int:report_id>/download")
@login_required
def download(report_id: int):
    import io

    report = _get_owned_report_or_error(report_id)
    try:
        path = resolve_safe_report_path(current_app.instance_path, report.filename)
    except ValueError:
        abort(403)
    if not path.is_file():
        abort(404)

    pdf_bytes = path.read_bytes()
    download_name = f"Tax_Saving_Assistant_{report.financial_year.replace(' ', '_')}_{report.id}.pdf"
    return send_file(
        io.BytesIO(pdf_bytes),
        mimetype="application/pdf",
        as_attachment=True,
        download_name=download_name,
    )


@reports_bp.route("/<int:report_id>/delete", methods=["POST"])
@login_required
def delete(report_id: int):
    report = _get_owned_report_or_error(report_id)
    filename = report.filename
    try:
        db.session.delete(report)
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        current_app.logger.error("Failed to delete report_id=%s", report_id)
        flash("Unable to delete the report right now.", "error")
        return redirect(url_for("reports.history"))

    try:
        resolve_safe_report_path(current_app.instance_path, filename).unlink(missing_ok=True)
    except (ValueError, OSError):
        current_app.logger.warning("Could not remove PDF file for deleted report_id=%s", report_id)

    flash("Report deleted from your history.", "info")
    return redirect(url_for("reports.history"))
