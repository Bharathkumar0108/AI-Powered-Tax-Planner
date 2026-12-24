"""Minimal, anonymized personal tax context builder for AI explanations.

Privacy guarantees:
- NEVER includes name, email, password, password_hash, session tokens, DOB,
  PAN, Aadhaar, or bank details.
- Reads exact deterministic figures directly from Phase 4/5 engines.
"""

from dataclasses import dataclass, field

from app.models import DeductionDetails, IncomeDetails
from app.models.income import DEFAULT_FINANCIAL_YEAR
from app.tax.calculator import build_tax_input_from_record, compare_regimes
from app.tax.deductions import build_deduction_input_from_record
from app.tax.optimizer import generate_optimisation_report


@dataclass(frozen=True)
class PersonalTaxContext:
    """Anonymized deterministic summary supplied to the LLM when user consents."""

    has_income_data: bool
    has_deduction_data: bool
    context_text: str
    recommendations: list[dict] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def _inr(value) -> str:
    return f"₹{value:,.2f}"


def build_personal_tax_context(user_id: int, financial_year: str = DEFAULT_FINANCIAL_YEAR) -> PersonalTaxContext:
    """Build sanitized deterministic context for the authenticated user only."""
    income_record = IncomeDetails.query.filter_by(
        user_id=user_id,
        financial_year=financial_year,
    ).first()
    if income_record is None:
        return PersonalTaxContext(
            has_income_data=False,
            has_deduction_data=False,
            context_text=(
                f"No saved income details found for {financial_year}. "
                "Do not invent any user financial amounts; explain generally and invite the user "
                "to enter their income details."
            ),
        )

    ded_record = DeductionDetails.query.filter_by(
        user_id=user_id,
        financial_year=financial_year,
    ).first()
    ded_input = build_deduction_input_from_record(ded_record)
    tax_input = build_tax_input_from_record(income_record, ded_input)
    comp = compare_regimes(tax_input)
    opt = generate_optimisation_report(tax_input)

    old_r = comp.old_regime
    new_r = comp.new_regime

    lines = [
        f"Financial Year: {comp.financial_year} ({comp.assessment_year})",
        f"Employment Type: {comp.employment_type}",
        f"Residential Status: {comp.residential_status}",
        f"Age Category: {comp.age_category}",
        f"Supported Ordinary Gross Income (Old): {_inr(old_r.gross_income)}",
        f"Supported Ordinary Gross Income (New): {_inr(new_r.gross_income)}",
        f"Old Regime HRA Exemption: {_inr(old_r.hra_exemption)}",
        f"Old Regime Standard Deduction: {_inr(old_r.standard_deduction)}",
        f"Old Regime Other Eligible Deductions & HP Loss: {_inr(old_r.other_deductions)}",
        f"Old Regime Taxable Income: {_inr(old_r.taxable_income)}",
        f"Old Regime Final Tax: {_inr(old_r.final_tax)}",
        f"New Regime Standard Deduction: {_inr(new_r.standard_deduction)}",
        f"New Regime Eligible Deductions (e.g., 80CCD(2)): {_inr(new_r.other_deductions)}",
        f"New Regime Taxable Income: {_inr(new_r.taxable_income)}",
        f"New Regime Final Tax: {_inr(new_r.final_tax)}",
        f"Lower Tax Regime (based on supported inputs): {comp.lower_tax_regime.upper()}",
        f"Exact Difference Between Regimes: {_inr(comp.tax_difference)}",
        f"Calculation Completeness: {'Complete' if comp.is_complete else 'INCOMPLETE (unsupported categories present)'}",
    ]

    if old_r.deduction_breakdown:
        applied_old = "; ".join(f"{k}: {_inr(v)}" for k, v in old_r.deduction_breakdown.items())
        lines.append(f"Old Regime Applied Deductions: {applied_old}")
    if new_r.deduction_breakdown:
        applied_new = "; ".join(f"{k}: {_inr(v)}" for k, v in new_r.deduction_breakdown.items())
        lines.append(f"New Regime Applied Deductions: {applied_new}")
    if comp.unsupported_categories:
        lines.append(f"Unsupported / Excluded Income Categories: {', '.join(comp.unsupported_categories)}")
    if ded_record is None:
        lines.append("Deduction Details: Not entered yet (only standard deduction applied).")

    recommendations_payload: list[dict] = []
    if opt.scenarios:
        lines.append("Deterministic Optimisation Opportunities (do NOT alter these figures):")
        for s in opt.scenarios:
            lines.append(
                f"- {s.section} ({s.regime.upper()} Regime): additional capacity {_inr(s.additional_amount)}, "
                f"current tax {_inr(s.current_tax)}, projected tax {_inr(s.projected_tax)}, "
                f"estimated tax reduction {_inr(s.estimated_tax_reduction)}."
            )
            recommendations_payload.append(
                {
                    "title": s.title,
                    "section": s.section,
                    "regime": s.regime,
                    "additional_amount": _inr(s.additional_amount),
                    "current_tax": _inr(s.current_tax),
                    "projected_tax": _inr(s.projected_tax),
                    "estimated_tax_reduction": _inr(s.estimated_tax_reduction),
                    "eligibility": s.eligibility_conditions,
                    "suitability": s.suitability_note,
                }
            )

    return PersonalTaxContext(
        has_income_data=True,
        has_deduction_data=ded_record is not None,
        context_text="\n".join(lines),
        recommendations=recommendations_payload,
        warnings=list(comp.warnings),
    )
