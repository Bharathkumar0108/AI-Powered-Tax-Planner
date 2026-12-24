"""Analytics data builder reusing Phases 3–5 engines with zero duplicated tax math."""

from dataclasses import dataclass, field
from decimal import Decimal

from app.models import DeductionDetails, IncomeDetails
from app.tax import tax_rules
from app.tax.calculator import TaxComparison, build_tax_input_from_record, compare_regimes
from app.tax.deductions import (
    SectionSummaryRow,
    build_deduction_input_from_record,
    summarize_deductions_for_dashboard,
)
from app.tax.optimizer import OptimisationReport, generate_optimisation_report
from app.tax.tax_utils import ZERO, calculate_age_for_fy, to_decimal


@dataclass(frozen=True)
class AnalyticsData:
    """Complete deterministic analytics snapshot for dashboards, charts, and PDF export."""

    income_record: IncomeDetails
    deduction_record: DeductionDetails | None
    comparison: TaxComparison
    optimisation: OptimisationReport
    deduction_rows: list[SectionSummaryRow]
    regime_explanation: str
    income_chart_data: dict
    regime_chart_data: dict
    deduction_chart_data: dict
    savings_chart_data: dict
    unsupported_income_notes: list[dict] = field(default_factory=list)


def _inr_plain(val: Decimal) -> str:
    return f"₹{val:,.2f}"


def _build_regime_explanation(comp: TaxComparison) -> str:
    old_r = comp.old_regime
    new_r = comp.new_regime

    if comp.lower_tax_regime == "equal":
        return (
            f"Both Old and New Tax Regimes result in the same estimated tax of {_inr_plain(new_r.final_tax)} "
            f"for {comp.financial_year} based on your currently supported inputs."
        )

    if comp.lower_tax_regime == "new":
        parts = [
            f"The New Tax Regime results in {_inr_plain(comp.tax_difference)} lower estimated tax "
            f"({_inr_plain(new_r.final_tax)} vs {_inr_plain(old_r.final_tax)} under the Old Regime)."
        ]
        if new_r.rebate_87a > old_r.rebate_87a:
            parts.append(
                f"A larger Section 87A rebate ({_inr_plain(new_r.rebate_87a)} vs {_inr_plain(old_r.rebate_87a)}) "
                "reduces tax under the New Regime."
            )
        if new_r.marginal_relief_87a > ZERO:
            parts.append(
                f"Section 87A marginal relief of {_inr_plain(new_r.marginal_relief_87a)} caps tax just above ₹12,00,000."
            )
        if old_r.other_deductions + old_r.hra_exemption < Decimal("300000"):
            parts.append(
                "Your current Old Regime deductions and HRA exemption are not large enough to offset the New Regime's lower slab rates and ₹75,000 standard deduction."
            )
    else:
        parts = [
            f"The Old Tax Regime results in {_inr_plain(comp.tax_difference)} lower estimated tax "
            f"({_inr_plain(old_r.final_tax)} vs {_inr_plain(new_r.final_tax)} under the New Regime)."
        ]
        total_old_shield = old_r.hra_exemption + old_r.other_deductions
        if total_old_shield > new_r.other_deductions:
            parts.append(
                f"Your eligible Old Regime exemptions and deductions ({_inr_plain(total_old_shield)}) "
                "outweigh the New Regime's lower slab rates and higher standard deduction."
            )

    if not comp.is_complete:
        parts.append(
            "Important: Unsupported income categories are present, so this comparison is preliminary and not a definitive recommendation."
        )
    return " ".join(parts)


def build_analytics_data(
    income_record: IncomeDetails,
    deduction_record: DeductionDetails | None,
) -> AnalyticsData:
    """Assemble verified chart datasets, tables, and narrative from Phases 3–5."""
    ded_input = build_deduction_input_from_record(deduction_record)
    tax_input = build_tax_input_from_record(income_record, ded_input)
    comp = compare_regimes(tax_input)
    opt = generate_optimisation_report(tax_input)

    is_resident = income_record.residential_status in tax_rules.RESIDENT_STATUSES_FOR_87A
    age = calculate_age_for_fy(income_record.date_of_birth)
    basic_da = to_decimal(income_record.basic_salary) + to_decimal(income_record.dearness_allowance)

    deduction_rows: list[SectionSummaryRow] = []
    if ded_input is not None:
        deduction_rows = summarize_deductions_for_dashboard(
            ded_input,
            age=age,
            is_resident=is_resident,
            employment_type=income_record.employment_type,
            salary_basic_plus_da=basic_da,
            savings_interest_income=to_decimal(income_record.savings_interest),
            fd_interest_income=to_decimal(income_record.fd_interest),
            gross_total_income=comp.old_regime.gross_total_income,
        )

    # Income chart dataset (supported ordinary categories vs clearly labeled unsupported ones)
    salary_total = income_record.total_salary_components
    interest_total = to_decimal(income_record.savings_interest) + to_decimal(income_record.fd_interest)
    dividend_total = to_decimal(income_record.dividend_income)
    other_total = to_decimal(income_record.other_income)
    rental_raw = to_decimal(income_record.rental_income)
    cap_gains_raw = to_decimal(income_record.capital_gains)

    let_out_configured = (
        ded_input is not None
        and ded_input.hp_property_type == "let_out"
        and to_decimal(ded_input.hp_annual_rent_received) > ZERO
    )

    income_labels = ["Salary", "Interest Income", "Dividend Income", "Other Income"]
    income_values = [
        float(salary_total),
        float(interest_total),
        float(dividend_total),
        float(other_total),
    ]
    income_colors = ["#0b1f3a", "#0ea5e9", "#10b981", "#64748b"]

    unsupported_notes: list[dict] = []
    if rental_raw > ZERO:
        if let_out_configured:
            income_labels.append("Net Let-Out HP")
            income_values.append(float(comp.old_regime.house_property_income_added))
            income_colors.append("#0284c7")
        else:
            unsupported_notes.append(
                {
                    "category": "Rental Income",
                    "amount": rental_raw,
                    "reason": "Excluded until configured as Let-Out property in Deductions (Section 24(a)/24(b)).",
                }
            )
    if cap_gains_raw > ZERO:
        unsupported_notes.append(
            {
                "category": "Capital Gains",
                "amount": cap_gains_raw,
                "reason": "Kept separate because STCG/LTCG special tax rates apply.",
            }
        )
    if income_record.employment_type in ("Self-employed", "Business"):
        unsupported_notes.append(
            {
                "category": f"{income_record.employment_type} Income (PGBP)",
                "amount": ZERO,
                "reason": "Business/profession expense and presumptive tax schedules are not yet supported.",
            }
        )

    supported_total = salary_total + interest_total + dividend_total + other_total
    if let_out_configured:
        supported_total += comp.old_regime.house_property_income_added

    income_chart_data = {
        "labels": income_labels,
        "values": income_values,
        "colors": income_colors,
        "supported_total": float(supported_total),
        "has_data": supported_total > ZERO,
    }

    # Regime comparison chart dataset
    regime_chart_data = {
        "labels": ["Taxable Income", "Total Deductions", "Tax Before Rebate", "Final Tax Payable"],
        "old": [
            float(comp.old_regime.taxable_income),
            float(comp.old_regime.standard_deduction + comp.old_regime.other_deductions + comp.old_regime.hra_exemption),
            float(comp.old_regime.tax_before_rebate),
            float(comp.old_regime.final_tax),
        ],
        "new": [
            float(comp.new_regime.taxable_income),
            float(comp.new_regime.standard_deduction + comp.new_regime.other_deductions),
            float(comp.new_regime.tax_before_rebate),
            float(comp.new_regime.final_tax),
        ],
    }

    # Deduction chart dataset (strictly no double-counting)
    deduction_chart_data = {
        "labels": [r.section.replace("Section ", "") for r in deduction_rows],
        "entered": [float(r.entered) for r in deduction_rows],
        "eligible_old": [float(r.eligible_old) for r in deduction_rows],
        "eligible_new": [float(r.eligible_new) for r in deduction_rows],
        "has_data": any(r.entered > ZERO or r.eligible_old > ZERO or r.eligible_new > ZERO for r in deduction_rows),
    }

    # Tax-saving scenarios chart dataset
    savings_chart_data = {
        "labels": [s.section for s in opt.scenarios],
        "current_tax": [float(s.current_tax) for s in opt.scenarios],
        "projected_tax": [float(s.projected_tax) for s in opt.scenarios],
        "estimated_reduction": [float(s.estimated_tax_reduction) for s in opt.scenarios],
        "has_data": len(opt.scenarios) > 0,
    }

    return AnalyticsData(
        income_record=income_record,
        deduction_record=deduction_record,
        comparison=comp,
        optimisation=opt,
        deduction_rows=deduction_rows,
        regime_explanation=_build_regime_explanation(comp),
        income_chart_data=income_chart_data,
        regime_chart_data=regime_chart_data,
        deduction_chart_data=deduction_chart_data,
        savings_chart_data=savings_chart_data,
        unsupported_income_notes=unsupported_notes,
    )
