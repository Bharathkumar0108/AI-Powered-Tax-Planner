"""Deterministic tax optimisation engine for FY 2025-26 (AY 2026-27).

Simulates eligible unused deduction capacities using the Phase 4 calculator.
Never fabricates tax savings — every projected difference is calculated by
re-running `compare_regimes()` with `Decimal` arithmetic.
"""

from dataclasses import dataclass, field, replace
from decimal import Decimal

from app.tax import tax_rules
from app.tax.calculator import TaxInput, compare_regimes
from app.tax.deductions import DeductionInput, process_deductions
from app.tax.tax_utils import ZERO, calculate_age_for_fy, round_money, to_decimal


@dataclass(frozen=True)
class OptimisationScenario:
    """Simulated additional qualifying deduction scenario with exact tax impact."""

    title: str
    section: str
    regime: str  # "old", "new", or "both"
    additional_amount: Decimal
    current_tax: Decimal
    projected_tax: Decimal
    estimated_tax_reduction: Decimal
    explanation: str
    eligibility_conditions: str
    assumptions: str
    suitability_note: str


@dataclass(frozen=True)
class OptimisationReport:
    """Collection of simulated tax-saving opportunities for the taxpayer."""

    baseline_old_tax: Decimal
    baseline_new_tax: Decimal
    current_lower_regime: str
    is_complete_baseline: bool
    scenarios: list[OptimisationScenario] = field(default_factory=list)
    general_disclaimer: str = (
        "Tax saving alone should not drive financial decisions. Evaluate liquidity, "
        "lock-in period, risk profile, return expectations, and personal goals before "
        "making any new investment or restructuring salary."
    )


def generate_optimisation_report(tax_input: TaxInput) -> OptimisationReport:
    """Identify unused eligible deduction capacity and simulate exact tax impacts."""
    baseline = compare_regimes(tax_input)
    current_claims = tax_input.deduction_claims or DeductionInput()

    is_resident = tax_input.residential_status in tax_rules.RESIDENT_STATUSES_FOR_87A
    age = calculate_age_for_fy(tax_input.date_of_birth)
    basic_da = to_decimal(tax_input.salary_basic_plus_da)
    sav_int = to_decimal(tax_input.savings_interest)
    fd_int = to_decimal(tax_input.fd_interest)

    old_ded = process_deductions(
        "old",
        current_claims,
        age=age,
        is_resident=is_resident,
        employment_type=tax_input.employment_type,
        salary_basic_plus_da=basic_da,
        savings_interest_income=sav_int,
        fd_interest_income=fd_int,
        gross_total_income=baseline.old_regime.gross_total_income,
    )
    new_ded = process_deductions(
        "new",
        current_claims,
        age=age,
        is_resident=is_resident,
        employment_type=tax_input.employment_type,
        salary_basic_plus_da=basic_da,
        savings_interest_income=sav_int,
        fd_interest_income=fd_int,
        gross_total_income=baseline.new_regime.gross_total_income,
    )

    scenarios: list[OptimisationScenario] = []

    # 1. Unused Section 80C capacity (Old Regime only)
    used_80c = old_ded.breakdown.get("Section 80C / 80CCC / 80CCD(1) (Combined)", ZERO)
    rem_80c = max(ZERO, tax_rules.LIMIT_80C_COMBINED - used_80c)
    if rem_80c > ZERO and baseline.old_regime.taxable_income > ZERO:
        sim_claims = replace(current_claims, section_80c=to_decimal(current_claims.section_80c) + rem_80c)
        sim_comp = compare_regimes(replace(tax_input, deduction_claims=sim_claims))
        reduction = max(ZERO, baseline.old_regime.final_tax - sim_comp.old_regime.final_tax)
        scenarios.append(
            OptimisationScenario(
                title="Utilise Remaining Section 80C Limit",
                section="Section 80C",
                regime="old",
                additional_amount=rem_80c,
                current_tax=baseline.old_regime.final_tax,
                projected_tax=sim_comp.old_regime.final_tax,
                estimated_tax_reduction=reduction,
                explanation=(
                    f"If you have unused eligible Section 80C capacity of ₹{rem_80c:,.2f}, "
                    "an additional qualifying investment may reduce your taxable income under the Old Tax Regime."
                ),
                eligibility_conditions="Applicable only under the Old Tax Regime; combined cap of ₹1,50,000 covers 80C, 80CCC, and 80CCD(1).",
                assumptions="Assumes the full additional amount is placed in qualifying Section 80C instruments during FY 2025–26.",
                suitability_note="Check lock-in periods (e.g., ELSS: 3 years, tax-saver FD: 5 years, PPF: 15 years) and market risk before investing.",
            )
        )

    # 2. Unused Section 80CCD(1B) NPS capacity (Old Regime only)
    used_1b = old_ded.breakdown.get("Section 80CCD(1B) (Additional NPS)", ZERO)
    rem_1b = max(ZERO, tax_rules.LIMIT_80CCD_1B - used_1b)
    if rem_1b > ZERO and baseline.old_regime.taxable_income > ZERO:
        sim_claims = replace(
            current_claims,
            section_80ccd_1b=to_decimal(current_claims.section_80ccd_1b) + rem_1b,
        )
        sim_comp = compare_regimes(replace(tax_input, deduction_claims=sim_claims))
        reduction = max(ZERO, baseline.old_regime.final_tax - sim_comp.old_regime.final_tax)
        scenarios.append(
            OptimisationScenario(
                title="Additional Voluntary NPS Contribution",
                section="Section 80CCD(1B)",
                regime="old",
                additional_amount=rem_1b,
                current_tax=baseline.old_regime.final_tax,
                projected_tax=sim_comp.old_regime.final_tax,
                estimated_tax_reduction=reduction,
                explanation=(
                    f"You have ₹{rem_1b:,.2f} unused capacity under Section 80CCD(1B) over and above the ₹1,50,000 Section 80C limit."
                ),
                eligibility_conditions="Old Tax Regime only; Tier-I NPS account contribution by an individual.",
                assumptions="Assumes full ₹50,000 cap is not already claimed through another Tier-I NPS contribution.",
                suitability_note="NPS Tier-I generally locks funds until age 60 with partial withdrawal/annuity rules and market-linked returns.",
            )
        )

    # 3. Unused Section 80CCD(2) Employer NPS (Both Regimes — 14% parity under New Regime!)
    if tax_input.employment_type == "Salaried" and basic_da > ZERO:
        new_cap_2 = min(
            round_money(basic_da * tax_rules.RATE_80CCD_2_PRIVATE_NEW),
            tax_rules.LIMIT_EMPLOYER_RETIRAL_POOL,
        )
        used_2_new = new_ded.breakdown.get("Section 80CCD(2) (Employer NPS)", ZERO)
        rem_2_new = max(ZERO, new_cap_2 - used_2_new)
        if rem_2_new > ZERO and baseline.new_regime.taxable_income > ZERO:
            sim_claims = replace(
                current_claims,
                section_80ccd_2=to_decimal(current_claims.section_80ccd_2) + rem_2_new,
            )
            sim_comp = compare_regimes(replace(tax_input, deduction_claims=sim_claims))
            reduction_new = max(ZERO, baseline.new_regime.final_tax - sim_comp.new_regime.final_tax)
            scenarios.append(
                OptimisationScenario(
                    title="Employer NPS Contribution (Both Regimes)",
                    section="Section 80CCD(2)",
                    regime="new",
                    additional_amount=rem_2_new,
                    current_tax=baseline.new_regime.final_tax,
                    projected_tax=sim_comp.new_regime.final_tax,
                    estimated_tax_reduction=reduction_new,
                    explanation=(
                        f"Eligible employer NPS contributions up to ₹{rem_2_new:,.2f} more may reduce taxable income even under the New Tax Regime (up to 14% of Basic + DA)."
                    ),
                    eligibility_conditions="Salaried employee whose employer offers corporate NPS; combined employer PF + NPS + superannuation cannot exceed ₹7,50,000.",
                    assumptions="Assumes ₹0 existing employer PF/superannuation pooling overflow and employer participation.",
                    suitability_note="Requires employer CTC restructuring and reduces monthly take-home cash flow; funds remain locked until retirement.",
                )
            )

    # 4. Unused Section 80D health insurance capacity (Old Regime only)
    self_cap = (
        tax_rules.LIMIT_80D_SELF_SENIOR
        if current_claims.self_or_spouse_senior or age >= 60
        else tax_rules.LIMIT_80D_SELF_BELOW_60
    )
    parents_cap = (
        tax_rules.LIMIT_80D_PARENTS_SENIOR
        if current_claims.parents_senior
        else tax_rules.LIMIT_80D_PARENTS_BELOW_60
    )
    used_80d = old_ded.breakdown.get("Section 80D (Health Insurance)", ZERO)
    max_80d = self_cap + parents_cap
    rem_80d = max(ZERO, max_80d - used_80d)
    if rem_80d > ZERO and baseline.old_regime.taxable_income > ZERO:
        # Compute existing allowed preventive check-up share so additions stay within caps
        prev_self_used = min(
            to_decimal(current_claims.preventive_checkup_self_family),
            tax_rules.LIMIT_80D_PREVENTIVE_OVERALL,
        )
        prev_parents_used = min(
            to_decimal(current_claims.preventive_checkup_parents),
            max(ZERO, tax_rules.LIMIT_80D_PREVENTIVE_OVERALL - prev_self_used),
        )
        if current_claims.health_ins_paid_non_cash:
            existing_self = to_decimal(current_claims.section_80d_self_family)
            existing_parents = to_decimal(current_claims.section_80d_parents)
            add_self = max(ZERO, self_cap - (existing_self + prev_self_used))
            add_parents = max(ZERO, parents_cap - (existing_parents + prev_parents_used))
            sim_claims = replace(
                current_claims,
                section_80d_self_family=existing_self + add_self,
                section_80d_parents=existing_parents + add_parents,
            )
            extra_cash_note = ""
        else:
            # Never retroactively turn disallowed cash-paid premiums into eligible non-cash ones
            add_self = max(ZERO, self_cap - prev_self_used)
            add_parents = max(ZERO, parents_cap - prev_parents_used)
            sim_claims = replace(
                current_claims,
                section_80d_self_family=add_self,
                section_80d_parents=add_parents,
                health_ins_paid_non_cash=True,
            )
            extra_cash_note = " Existing cash-paid insurance premiums are excluded; simulation assumes new non-cash policies only."

        sim_amount = add_self + add_parents
        if sim_amount > ZERO:
            sim_comp = compare_regimes(replace(tax_input, deduction_claims=sim_claims))
            reduction = max(ZERO, baseline.old_regime.final_tax - sim_comp.old_regime.final_tax)
            scenarios.append(
                OptimisationScenario(
                    title="Eligible Health Insurance Premium Capacity",
                    section="Section 80D",
                    regime="old",
                    additional_amount=sim_amount,
                    current_tax=baseline.old_regime.final_tax,
                    projected_tax=sim_comp.old_regime.final_tax,
                    estimated_tax_reduction=reduction,
                    explanation=(
                        f"Unused Section 80D capacity of ₹{sim_amount:,.2f} exists across self/family and parents' age-based limits under the Old Tax Regime.{extra_cash_note}"
                    ),
                    eligibility_conditions="Old Tax Regime only; insurance premiums must be paid via non-cash modes (preventive check-ups up to ₹5,000 may be paid in cash).",
                    assumptions="Assumes you genuinely need health cover for eligible family members and/or parents.",
                    suitability_note="Purchase health insurance primarily for medical risk protection — not solely to claim a tax deduction.",
                )
            )

    # Sort highest deterministic tax reduction first
    scenarios.sort(key=lambda s: s.estimated_tax_reduction, reverse=True)

    return OptimisationReport(
        baseline_old_tax=baseline.old_regime.final_tax,
        baseline_new_tax=baseline.new_regime.final_tax,
        current_lower_regime=baseline.lower_tax_regime,
        is_complete_baseline=baseline.is_complete,
        scenarios=scenarios,
    )
