"""Deterministic Indian Income Tax Calculation Engine (FY 2025-26 / AY 2026-27).

All arithmetic uses `decimal.Decimal` — floating-point math is never used for
currency calculations. Tax rules are imported from `app.tax.tax_rules`.
"""

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from app.models.income import IncomeDetails
from app.tax import tax_rules
from app.tax.deductions import (
    DeductionInput,
    calculate_house_property_24b,
    calculate_hra_exemption,
    process_deductions,
)
from app.tax.tax_utils import (
    ZERO,
    age_category_label,
    calculate_age_for_fy,
    round_money,
    round_to_nearest_10,
    to_decimal,
)


@dataclass(frozen=True)
class TaxInput:
    """Validated inputs required for deterministic tax computation."""

    date_of_birth: date
    residential_status: str
    employment_type: str
    gross_salary: Decimal = ZERO
    salary_basic_plus_da: Decimal = ZERO
    savings_interest: Decimal = ZERO
    fd_interest: Decimal = ZERO
    dividend_income: Decimal = ZERO
    other_income: Decimal = ZERO
    # Unsupported / special-rate categories tracked explicitly to flag incomplete estimates
    rental_income: Decimal = ZERO
    capital_gains: Decimal = ZERO
    hra_received: Decimal = ZERO
    deduction_claims: DeductionInput | None = None
    financial_year: str = tax_rules.FINANCIAL_YEAR


@dataclass(frozen=True)
class SlabLine:
    """Breakdown entry for one progressive tax slab."""

    label: str
    rate_percent: int
    taxable_amount: Decimal
    tax_amount: Decimal


@dataclass(frozen=True)
class RegimeResult:
    """Detailed calculation breakdown for a single tax regime."""

    regime: str  # "old" or "new"
    regime_label: str
    gross_income: Decimal
    standard_deduction: Decimal
    other_deductions: Decimal
    deduction_breakdown: dict[str, Decimal]
    raw_taxable_income: Decimal
    taxable_income: Decimal  # Section 288A rounded
    slab_breakdown: list[SlabLine]
    tax_before_rebate: Decimal
    rebate_87a: Decimal
    marginal_relief_87a: Decimal
    surcharge_rate: Decimal
    surcharge_before_relief: Decimal
    surcharge_marginal_relief: Decimal
    tax_before_cess: Decimal
    health_education_cess: Decimal
    tax_before_rounding: Decimal
    final_tax: Decimal  # Section 288B rounded
    hra_exemption: Decimal = ZERO
    house_property_income_added: Decimal = ZERO
    house_property_loss_setoff: Decimal = ZERO
    notes: list[str] = field(default_factory=list)

    @property
    def total_marginal_relief(self) -> Decimal:
        return self.marginal_relief_87a + self.surcharge_marginal_relief

    @property
    def net_surcharge(self) -> Decimal:
        return max(ZERO, self.surcharge_before_relief - self.surcharge_marginal_relief)

    @property
    def gross_total_income(self) -> Decimal:
        """Gross Total Income after HRA exemption, standard deduction, and HP loss set-off."""
        return max(
            ZERO,
            round_money(
                self.gross_income
                - self.hra_exemption
                - self.standard_deduction
                - self.house_property_loss_setoff
            ),
        )


@dataclass(frozen=True)
class TaxComparison:
    """Side-by-side comparison of Old and New Tax Regimes."""

    financial_year: str
    assessment_year: str
    taxpayer_age: int
    age_category: str
    residential_status: str
    employment_type: str
    old_regime: RegimeResult
    new_regime: RegimeResult
    tax_difference: Decimal  # absolute difference between regimes
    lower_tax_regime: str  # "old", "new", or "equal"
    is_complete: bool
    definitive_recommendation: bool
    unsupported_categories: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def _format_slab_label(slab: tax_rules.TaxSlab) -> str:
    if slab.lower == Decimal("0") and slab.upper is not None:
        return f"Up to ₹{slab.upper:,.0f}"
    if slab.upper is None:
        return f"Above ₹{slab.lower:,.0f}"
    return f"₹{slab.lower + Decimal('1'):,.0f} – ₹{slab.upper:,.0f}"


def compute_slab_tax(
    taxable_income: Decimal,
    slabs: tuple[tax_rules.TaxSlab, ...],
) -> tuple[Decimal, list[SlabLine]]:
    """Compute progressive slab tax and return total plus per-slab breakdown."""
    income = max(ZERO, to_decimal(taxable_income, "taxable_income"))
    total_tax = ZERO
    breakdown: list[SlabLine] = []

    for slab in slabs:
        if income <= slab.lower:
            taxable_in_slab = ZERO
        elif slab.upper is None:
            taxable_in_slab = income - slab.lower
        else:
            taxable_in_slab = min(income, slab.upper) - slab.lower

        slab_tax = round_money(taxable_in_slab * slab.rate)
        total_tax += slab_tax
        breakdown.append(
            SlabLine(
                label=_format_slab_label(slab),
                rate_percent=int(slab.rate * Decimal("100")),
                taxable_amount=round_money(taxable_in_slab),
                tax_amount=slab_tax,
            )
        )

    return round_money(total_tax), breakdown


def _select_old_regime_slabs(age: int, is_resident: bool) -> tuple[tax_rules.TaxSlab, ...]:
    if not is_resident:
        return tax_rules.OLD_REGIME_SLABS_BELOW_60
    if age >= 80:
        return tax_rules.OLD_REGIME_SLABS_SUPER_SENIOR_80_PLUS
    if age >= 60:
        return tax_rules.OLD_REGIME_SLABS_SENIOR_60_79
    return tax_rules.OLD_REGIME_SLABS_BELOW_60


def _compute_surcharge_with_relief(
    taxable_income: Decimal,
    base_tax: Decimal,
    slabs: tuple[tax_rules.TaxSlab, ...],
    tiers: tuple[tax_rules.SurchargeTier, ...],
) -> tuple[Decimal, Decimal, Decimal]:
    """Calculate surcharge rate, raw surcharge, and surcharge marginal relief.

    Returns (surcharge_rate, raw_surcharge, marginal_relief).
    """
    if base_tax <= ZERO:
        return ZERO, ZERO, ZERO

    active_tier = None
    for tier in tiers:
        if taxable_income > tier.lower and (tier.upper is None or taxable_income <= tier.upper):
            active_tier = tier
            break

    if active_tier is None:
        return ZERO, ZERO, ZERO

    raw_surcharge = round_money(base_tax * active_tier.rate)
    tax_with_surcharge = base_tax + raw_surcharge

    # Compute tax + lower-tier surcharge at exact threshold H = active_tier.lower
    threshold = active_tier.lower
    tax_at_threshold, _ = compute_slab_tax(threshold, slabs)
    prev_rate = ZERO
    for tier in tiers:
        if threshold > tier.lower and (tier.upper is None or threshold <= tier.upper):
            prev_rate = tier.rate
            break
    threshold_total = tax_at_threshold + round_money(tax_at_threshold * prev_rate)

    max_allowed = threshold_total + (taxable_income - threshold)
    marginal_relief = ZERO
    if tax_with_surcharge > max_allowed:
        marginal_relief = round_money(tax_with_surcharge - max_allowed)

    return active_tier.rate, raw_surcharge, marginal_relief


def calculate_regime_tax(tax_input: TaxInput, regime: str) -> RegimeResult:
    """Calculate tax liability for either 'old' or 'new' regime (FY 2025-26)."""
    if regime not in ("old", "new"):
        raise ValueError("regime must be either 'old' or 'new'.")

    gross_salary = to_decimal(tax_input.gross_salary, "gross_salary")
    savings_interest = to_decimal(tax_input.savings_interest, "savings_interest")
    fd_interest = to_decimal(tax_input.fd_interest, "fd_interest")
    dividend_income = to_decimal(tax_input.dividend_income, "dividend_income")
    other_income = to_decimal(tax_input.other_income, "other_income")
    salary_basic_da = to_decimal(tax_input.salary_basic_plus_da, "salary_basic_plus_da")

    # Validate non-negative on special-rate/unsupported amounts as well
    to_decimal(tax_input.rental_income, "rental_income")
    to_decimal(tax_input.capital_gains, "capital_gains")
    to_decimal(tax_input.hra_received, "hra_received")

    is_resident = tax_input.residential_status in tax_rules.RESIDENT_STATUSES_FOR_87A
    age = calculate_age_for_fy(tax_input.date_of_birth)

    # Supported ordinary-rate gross income (rental handled via House Property when configured; capital gains always excluded)
    base_gross_income = round_money(
        gross_salary + savings_interest + fd_interest + dividend_income + other_income
    )

    if regime == "new":
        regime_label = "New Tax Regime (Section 115BAC)"
        slabs = tax_rules.NEW_REGIME_SLABS
        std_ded_limit = tax_rules.NEW_REGIME_STANDARD_DEDUCTION
        rebate_limit = tax_rules.NEW_REGIME_87A_INCOME_LIMIT
        max_rebate = tax_rules.NEW_REGIME_87A_MAX_REBATE
        allow_87a_mr = tax_rules.NEW_REGIME_87A_MARGINAL_RELIEF
        surcharge_tiers = tax_rules.NEW_REGIME_SURCHARGE_TIERS
    else:
        regime_label = "Old Tax Regime"
        slabs = _select_old_regime_slabs(age, is_resident)
        std_ded_limit = tax_rules.OLD_REGIME_STANDARD_DEDUCTION
        rebate_limit = tax_rules.OLD_REGIME_87A_INCOME_LIMIT
        max_rebate = tax_rules.OLD_REGIME_87A_MAX_REBATE
        allow_87a_mr = tax_rules.OLD_REGIME_87A_MARGINAL_RELIEF
        surcharge_tiers = tax_rules.OLD_REGIME_SURCHARGE_TIERS

    extra_notes: list[str] = []

    # Section 10(13A) HRA exemption (Old Regime only, capped at actual gross salary)
    hra_exemption = ZERO
    claims = tax_input.deduction_claims
    if claims is not None and (to_decimal(claims.hra_received) > ZERO or to_decimal(claims.hra_rent_paid) > ZERO):
        hra_result = calculate_hra_exemption(
            regime=regime,
            employment_type=tax_input.employment_type,
            basic_salary=claims.hra_basic_salary,
            dearness_allowance=claims.hra_dearness_allowance,
            hra_received=claims.hra_received,
            rent_paid=claims.hra_rent_paid,
            city_type=claims.hra_city_type,
        )
        hra_exemption = min(hra_result.exempt_amount, gross_salary)
        extra_notes.extend(hra_result.notes)

    taxable_gross_salary = max(ZERO, gross_salary - hra_exemption)

    # Standard deduction applies only to eligible salary income
    standard_deduction = ZERO
    if tax_input.employment_type == "Salaried" and taxable_gross_salary > ZERO:
        standard_deduction = min(taxable_gross_salary, std_ded_limit)

    # Section 24(a)/24(b) House Property income or loss (when configured via hp_property_type)
    hp_income_added = ZERO
    hp_loss_setoff = ZERO
    if claims is not None and claims.hp_property_type != "none":
        hp_result = calculate_house_property_24b(regime=regime, claims=claims)
        hp_income_added = hp_result.net_taxable_addition
        hp_loss_setoff = hp_result.loss_deduction_against_other_heads
        extra_notes.extend(hp_result.notes)

    gross_income = round_money(base_gross_income + hp_income_added)
    gross_total_income = max(ZERO, round_money(gross_income - hra_exemption - standard_deduction - hp_loss_setoff))

    deduction_result = process_deductions(
        regime=regime,
        claims=claims,
        age=age,
        is_resident=is_resident,
        employment_type=tax_input.employment_type,
        salary_basic_plus_da=salary_basic_da,
        savings_interest_income=savings_interest,
        fd_interest_income=fd_interest,
        gross_total_income=gross_total_income,
    )

    combined_breakdown = dict(deduction_result.breakdown)
    if hp_loss_setoff > ZERO:
        combined_breakdown["Section 24(b) (House Property Loss Set-Off)"] = hp_loss_setoff

    raw_taxable = max(ZERO, gross_total_income - deduction_result.total)
    taxable_income = round_to_nearest_10(raw_taxable)

    tax_before_rebate, slab_breakdown = compute_slab_tax(taxable_income, slabs)

    rebate_87a = ZERO
    marginal_relief_87a = ZERO
    notes = extra_notes + list(deduction_result.notes)

    if is_resident and tax_before_rebate > ZERO:
        if taxable_income <= rebate_limit:
            rebate_87a = min(tax_before_rebate, max_rebate)
        elif allow_87a_mr:
            excess_income = taxable_income - rebate_limit
            if tax_before_rebate > excess_income:
                marginal_relief_87a = round_money(tax_before_rebate - excess_income)
                notes.append(
                    f"Section 87A marginal relief applied: tax capped at income above ₹{rebate_limit:,.0f}."
                )
    elif not is_resident and tax_before_rebate > ZERO and taxable_income <= rebate_limit:
        notes.append("Section 87A rebate is not available to Non-Resident individuals.")

    tax_after_rebate = max(ZERO, tax_before_rebate - rebate_87a - marginal_relief_87a)

    surcharge_rate, surcharge_raw, surcharge_mr = _compute_surcharge_with_relief(
        taxable_income=taxable_income,
        base_tax=tax_after_rebate,
        slabs=slabs,
        tiers=surcharge_tiers,
    )
    if surcharge_mr > ZERO:
        notes.append("Marginal relief on surcharge applied to cap incremental tax at excess income.")

    tax_before_cess = max(ZERO, tax_after_rebate + surcharge_raw - surcharge_mr)
    cess = round_money(tax_before_cess * tax_rules.HEALTH_EDUCATION_CESS_RATE)
    tax_before_rounding = round_money(tax_before_cess + cess)
    final_tax = round_to_nearest_10(tax_before_rounding)

    return RegimeResult(
        regime=regime,
        regime_label=regime_label,
        gross_income=gross_income,
        standard_deduction=standard_deduction,
        other_deductions=round_money(deduction_result.total + hp_loss_setoff),
        deduction_breakdown=combined_breakdown,
        raw_taxable_income=round_money(raw_taxable),
        taxable_income=taxable_income,
        slab_breakdown=slab_breakdown,
        tax_before_rebate=tax_before_rebate,
        rebate_87a=rebate_87a,
        marginal_relief_87a=marginal_relief_87a,
        surcharge_rate=surcharge_rate,
        surcharge_before_relief=surcharge_raw,
        surcharge_marginal_relief=surcharge_mr,
        tax_before_cess=round_money(tax_before_cess),
        health_education_cess=cess,
        tax_before_rounding=tax_before_rounding,
        final_tax=final_tax,
        hra_exemption=hra_exemption,
        house_property_income_added=hp_income_added,
        house_property_loss_setoff=hp_loss_setoff,
        notes=notes,
    )


def compare_regimes(tax_input: TaxInput) -> TaxComparison:
    """Calculate Old and New regime taxes independently and return a structured comparison."""
    is_resident = tax_input.residential_status in tax_rules.RESIDENT_STATUSES_FOR_87A
    age = calculate_age_for_fy(tax_input.date_of_birth)
    claims = tax_input.deduction_claims

    unsupported: list[str] = []
    warnings: list[str] = []

    let_out_configured = (
        claims is not None
        and claims.hp_property_type == "let_out"
        and to_decimal(claims.hp_annual_rent_received) > ZERO
    )
    if to_decimal(tax_input.rental_income, "rental_income") > ZERO and not let_out_configured:
        unsupported.append("Rental / House Property Income")
        warnings.append(
            "Rental income is excluded from ordinary-rate calculation because house-property deductions (Section 24(a) 30% standard deduction, municipal taxes, and let-out loan interest) are not yet configured in the Deductions module."
        )

    if to_decimal(tax_input.capital_gains, "capital_gains") > ZERO:
        unsupported.append("Capital Gains (Special Rates)")
        warnings.append(
            "Capital gains are kept separate and excluded here because special tax rates (e.g., STCG/LTCG under Sections 111A, 112, 112A) apply and Section 87A rebate does not offset special-rate taxes."
        )

    if tax_input.employment_type in ("Self-employed", "Business"):
        unsupported.append(f"{tax_input.employment_type} Income (PGBP)")
        warnings.append(
            f"{tax_input.employment_type} income schedules (allowable expenses, depreciation, presumptive taxation under 44AD/44ADA) are not yet supported. Standard deduction is not applied."
        )

    hra_configured = claims is not None and to_decimal(claims.hra_rent_paid) > ZERO
    if to_decimal(tax_input.hra_received, "hra_received") > ZERO and not hra_configured:
        warnings.append(
            "HRA exemption under the Old Regime (Section 10(13A)) has not been configured yet; enter rent paid and city type in the Deductions module to claim it."
        )

    if tax_input.residential_status == "Resident but Not Ordinarily Resident":
        warnings.append(
            "For RNOR individuals, taxability depends on Indian vs. foreign income source. All entered ordinary income is treated as taxable in this estimate."
        )

    old_result = calculate_regime_tax(tax_input, "old")
    new_result = calculate_regime_tax(tax_input, "new")

    diff = abs(old_result.final_tax - new_result.final_tax)
    if new_result.final_tax < old_result.final_tax:
        lower_regime = "new"
    elif old_result.final_tax < new_result.final_tax:
        lower_regime = "old"
    else:
        lower_regime = "equal"

    is_complete = len(unsupported) == 0
    if not is_complete:
        warnings.insert(
            0,
            "Incomplete estimate: unsupported income categories are present. Do not treat these amounts as final tax liability or a definitive regime recommendation.",
        )

    return TaxComparison(
        financial_year=tax_input.financial_year,
        assessment_year=tax_rules.ASSESSMENT_YEAR,
        taxpayer_age=age,
        age_category=age_category_label(age, is_resident),
        residential_status=tax_input.residential_status,
        employment_type=tax_input.employment_type,
        old_regime=old_result,
        new_regime=new_result,
        tax_difference=round_money(diff),
        lower_tax_regime=lower_regime,
        is_complete=is_complete,
        definitive_recommendation=is_complete,
        unsupported_categories=unsupported,
        warnings=warnings,
    )


def build_tax_input_from_record(
    record: IncomeDetails,
    deduction_claims: DeductionInput | None = None,
) -> TaxInput:
    """Convert a saved Phase 3 IncomeDetails ORM record into a validated TaxInput."""
    basic_plus_da = to_decimal(record.basic_salary) + to_decimal(record.dearness_allowance)
    return TaxInput(
        date_of_birth=record.date_of_birth,
        residential_status=record.residential_status,
        employment_type=record.employment_type,
        gross_salary=record.total_salary_components,
        salary_basic_plus_da=basic_plus_da,
        savings_interest=to_decimal(record.savings_interest),
        fd_interest=to_decimal(record.fd_interest),
        dividend_income=to_decimal(record.dividend_income),
        other_income=to_decimal(record.other_income),
        rental_income=to_decimal(record.rental_income),
        capital_gains=to_decimal(record.capital_gains),
        hra_received=to_decimal(record.hra),
        deduction_claims=deduction_claims,
        financial_year=record.financial_year,
    )
