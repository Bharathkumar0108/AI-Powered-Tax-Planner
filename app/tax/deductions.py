"""Structured, regime-aware Indian income tax deduction & exemption processor.

Handles FY 2025-26 (AY 2026-27) rules deterministically:
- Section 80C / 80CCC / 80CCD(1) (combined ₹1,50,000 under Section 80CCE)
- Section 80CCD(1B) (additional NPS up to ₹50,000, Old Regime)
- Section 80CCD(2) (employer NPS, both regimes with regime-specific % caps)
- Section 80D (health insurance + ₹5,000 preventive check-up + non-cash rules)
- Section 24(b) & 24(a) (self-occupied vs let-out house property rules)
- Section 80E, 80G (category & ₹2,000 cash / 10% AGI rules), 80TTA, 80TTB, 80U, 80DD
- Section 10(13A) HRA exemption (least-of-three formula, Old Regime only)
"""

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from app.models.deduction import DeductionDetails
from app.tax import tax_rules
from app.tax.tax_utils import ZERO, round_money, to_decimal


@dataclass(frozen=True)
class DeductionInput:
    """Structured deduction claims submitted for deterministic validation."""

    section_80c: Decimal = ZERO
    section_80ccc: Decimal = ZERO
    section_80ccd_1: Decimal = ZERO
    section_80ccd_1b: Decimal = ZERO
    section_80ccd_2: Decimal = ZERO
    is_govt_employee: bool = False

    # Section 80D (Phase 4 callers may supply only self_family/parents totals)
    section_80d_self_family: Decimal = ZERO
    self_or_spouse_senior: bool = False
    section_80d_parents: Decimal = ZERO
    parents_senior: bool = False
    preventive_checkup_self_family: Decimal = ZERO
    preventive_checkup_parents: Decimal = ZERO
    health_ins_paid_non_cash: bool = True

    # Section 80E
    section_80e_education_loan: Decimal = ZERO

    # Section 80G
    section_80g_eligible_donation: Decimal = ZERO
    section_80g_category: str = "none"  # none | 100_no_limit | 50_no_limit | 100_with_limit | 50_with_limit
    section_80g_non_cash: bool = True
    # Legacy Phase 4 flag preserved for backwards compatibility
    section_80g_verified_100_percent: bool = False

    # Section 24(b) & House Property
    section_24b_self_occupied_interest: Decimal = ZERO
    hp_property_type: str = "none"  # none | self_occupied | let_out
    home_loan_purpose: str = "acquisition_construction"  # acquisition_construction | repair_renewal
    home_loan_sanction_date: date | None = None
    property_completed_within_5y: bool = True
    hp_annual_rent_received: Decimal = ZERO
    hp_municipal_taxes_paid: Decimal = ZERO

    # Section 80TTA / 80TTB
    section_80tta_or_80ttb_savings_interest: Decimal = ZERO
    section_80ttb_fd_interest: Decimal = ZERO

    # Section 80U / 80DD
    disability_80u_level: str = "none"  # none | normal | severe
    dependent_disability_80dd_level: str = "none"

    # Section 10(13A) HRA
    hra_basic_salary: Decimal = ZERO
    hra_dearness_allowance: Decimal = ZERO
    hra_received: Decimal = ZERO
    hra_rent_paid: Decimal = ZERO
    hra_city_type: str = "non_metro"  # metro | non_metro


@dataclass(frozen=True)
class HRAResult:
    """Breakdown of Section 10(13A) HRA exemption calculation."""

    exempt_amount: Decimal
    actual_hra: Decimal
    rent_minus_10_pct: Decimal
    city_percent_salary: Decimal
    eligible_salary: Decimal
    city_rate_percent: int
    notes: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class HousePropertyResult:
    """Treatment of house property income or Section 24(b) loss for a regime."""

    net_taxable_addition: Decimal  # positive amount added to ordinary income
    loss_deduction_against_other_heads: Decimal  # positive magnitude subtracted from ordinary income
    loss_carried_forward: Decimal
    gross_nav: Decimal
    standard_deduction_24a: Decimal
    eligible_interest_24b: Decimal
    max_limit_note: str
    notes: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class DeductionResult:
    """Validated Chapter VI-A deduction breakdown for a specific tax regime."""

    total: Decimal
    breakdown: dict[str, Decimal] = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class SectionSummaryRow:
    """Dashboard row summarizing a single deduction/exemption section."""

    section: str
    entered: Decimal
    eligible_old: Decimal
    eligible_new: Decimal
    max_limit: Decimal | None
    disallowed_old: Decimal
    remaining_old: Decimal | None
    regime_note: str
    notes: list[str] = field(default_factory=list)


def calculate_hra_exemption(
    *,
    regime: str,
    employment_type: str,
    basic_salary: Decimal,
    dearness_allowance: Decimal,
    hra_received: Decimal,
    rent_paid: Decimal,
    city_type: str,
) -> HRAResult:
    """Calculate Section 10(13A) HRA exemption using the least-of-three formula."""
    actual_hra = to_decimal(hra_received, "hra_received")
    rent = to_decimal(rent_paid, "hra_rent_paid")
    eligible_salary = to_decimal(basic_salary, "hra_basic_salary") + to_decimal(
        dearness_allowance, "hra_dearness_allowance"
    )
    city_rate = (
        tax_rules.HRA_METRO_RATE
        if city_type == "metro"
        else tax_rules.HRA_NON_METRO_RATE
    )
    city_rate_pct = int(city_rate * Decimal("100"))

    if actual_hra <= ZERO and rent <= ZERO:
        return HRAResult(ZERO, ZERO, ZERO, ZERO, eligible_salary, city_rate_pct)

    notes: list[str] = []
    if regime == "new":
        notes.append("HRA exemption under Section 10(13A) is not available under the New Tax Regime.")
        return HRAResult(ZERO, actual_hra, ZERO, ZERO, eligible_salary, city_rate_pct, notes)

    if employment_type != "Salaried":
        notes.append("HRA exemption applies only to salaried employees receiving HRA.")
        return HRAResult(ZERO, actual_hra, ZERO, ZERO, eligible_salary, city_rate_pct, notes)

    if actual_hra <= ZERO:
        notes.append("No HRA received; Section 10(13A) exemption is ₹0.")
        return HRAResult(ZERO, ZERO, ZERO, ZERO, eligible_salary, city_rate_pct, notes)

    if rent <= ZERO or eligible_salary <= ZERO:
        notes.append("Actual rent paid and eligible salary (Basic + DA) are required to claim HRA exemption.")
        return HRAResult(ZERO, actual_hra, ZERO, ZERO, eligible_salary, city_rate_pct, notes)

    rent_minus_10 = max(ZERO, round_money(rent - eligible_salary * tax_rules.HRA_RENT_EXCESS_RATE))
    city_pct_salary = round_money(eligible_salary * city_rate)
    exempt = min(actual_hra, rent_minus_10, city_pct_salary)

    return HRAResult(
        exempt_amount=exempt,
        actual_hra=actual_hra,
        rent_minus_10_pct=rent_minus_10,
        city_percent_salary=city_pct_salary,
        eligible_salary=eligible_salary,
        city_rate_percent=city_rate_pct,
        notes=notes,
    )


def calculate_house_property_24b(
    *,
    regime: str,
    claims: DeductionInput | None,
) -> HousePropertyResult:
    """Calculate Section 24(a)/24(b) house property income/loss treatment."""
    if claims is None:
        return HousePropertyResult(ZERO, ZERO, ZERO, ZERO, ZERO, ZERO, "No property declared")

    prop_type = claims.hp_property_type
    interest = to_decimal(claims.section_24b_self_occupied_interest, "section_24b_self_occupied_interest")

    if prop_type == "none":
        if interest > ZERO:
            prop_type = "self_occupied"
        else:
            return HousePropertyResult(ZERO, ZERO, ZERO, ZERO, ZERO, ZERO, "No property declared")

    notes: list[str] = []

    if prop_type == "self_occupied":
        if regime == "new":
            if interest > ZERO:
                notes.append(
                    "Self-occupied home loan interest under Section 24(b) is not deductible under the New Tax Regime."
                )
            return HousePropertyResult(
                ZERO, ZERO, ZERO, ZERO, ZERO, ZERO, "Not allowed under New Regime", notes
            )

        # Determine ₹2,00,000 vs ₹30,000 limit based on purpose, sanction date, and completion
        eligible_for_2l = (
            claims.home_loan_purpose == "acquisition_construction"
            and claims.property_completed_within_5y
            and (
                claims.home_loan_sanction_date is None
                or claims.home_loan_sanction_date >= tax_rules.SECTION_24B_CUTOFF_DATE
            )
        )
        cap = (
            tax_rules.LIMIT_24B_SELF_OCCUPIED
            if eligible_for_2l
            else tax_rules.LIMIT_24B_SELF_OCCUPIED_REDUCED
        )
        limit_note = (
            "₹2,00,000 (acquisition/construction loan on/after 1 Apr 1999, completed within 5 years)"
            if eligible_for_2l
            else "₹30,000 (repair/renewal, pre-1999 sanction, or construction exceeding 5 years)"
        )
        allowed = min(interest, cap)
        if interest > cap:
            notes.append(f"Self-occupied Section 24(b) interest capped at {limit_note}.")
        return HousePropertyResult(
            net_taxable_addition=ZERO,
            loss_deduction_against_other_heads=allowed,
            loss_carried_forward=ZERO,
            gross_nav=ZERO,
            standard_deduction_24a=ZERO,
            eligible_interest_24b=allowed,
            max_limit_note=limit_note,
            notes=notes,
        )

    # Let-out property: NAV = max(0, Gross Rent - Municipal Taxes Paid)
    rent = to_decimal(claims.hp_annual_rent_received, "hp_annual_rent_received")
    mun_tax = to_decimal(claims.hp_municipal_taxes_paid, "hp_municipal_taxes_paid")
    nav = max(ZERO, round_money(rent - mun_tax))
    std_24a = round_money(nav * tax_rules.SECTION_24A_STANDARD_DEDUCTION_RATE)
    hp_income = round_money(nav - std_24a - interest)

    if hp_income >= ZERO:
        return HousePropertyResult(
            net_taxable_addition=hp_income,
            loss_deduction_against_other_heads=ZERO,
            loss_carried_forward=ZERO,
            gross_nav=nav,
            standard_deduction_24a=std_24a,
            eligible_interest_24b=interest,
            max_limit_note="No ₹2L interest cap for let-out property",
            notes=notes,
        )

    hp_loss = abs(hp_income)
    if regime == "new":
        notes.append(
            f"Let-out property shows a loss of ₹{hp_loss:,.2f}, which cannot be set off against other heads under the New Tax Regime."
        )
        return HousePropertyResult(
            net_taxable_addition=ZERO,
            loss_deduction_against_other_heads=ZERO,
            loss_carried_forward=hp_loss,
            gross_nav=nav,
            standard_deduction_24a=std_24a,
            eligible_interest_24b=interest,
            max_limit_note="Loss set-off disallowed under New Regime",
            notes=notes,
        )

    allowed_loss = min(hp_loss, tax_rules.LIMIT_HP_LOSS_SETOFF_OLD)
    carry_forward = hp_loss - allowed_loss
    if carry_forward > ZERO:
        notes.append(
            f"House property loss set-off against other heads is capped at ₹2,00,000; remaining ₹{carry_forward:,.2f} may be carried forward (up to 8 AYs)."
        )
    return HousePropertyResult(
        net_taxable_addition=ZERO,
        loss_deduction_against_other_heads=allowed_loss,
        loss_carried_forward=carry_forward,
        gross_nav=nav,
        standard_deduction_24a=std_24a,
        eligible_interest_24b=interest,
        max_limit_note="Let-out loss set-off capped at ₹2,00,000 (Old Regime)",
        notes=notes,
    )


def _compute_80d(
    claims: DeductionInput,
    age: int,
) -> tuple[Decimal, Decimal, Decimal, list[str]]:
    """Return (allowed_total, max_cap_total, disallowed, notes) for Section 80D."""
    notes: list[str] = []

    self_ins = to_decimal(claims.section_80d_self_family, "section_80d_self_family")
    parents_ins = to_decimal(claims.section_80d_parents, "section_80d_parents")
    prev_self = to_decimal(claims.preventive_checkup_self_family, "preventive_checkup_self_family")
    prev_parents = to_decimal(claims.preventive_checkup_parents, "preventive_checkup_parents")

    self_cap = (
        tax_rules.LIMIT_80D_SELF_SENIOR
        if claims.self_or_spouse_senior or age >= 60
        else tax_rules.LIMIT_80D_SELF_BELOW_60
    )
    parents_cap = (
        tax_rules.LIMIT_80D_PARENTS_SENIOR
        if claims.parents_senior
        else tax_rules.LIMIT_80D_PARENTS_BELOW_60
    )
    entered_total = self_ins + parents_ins + prev_self + prev_parents
    max_total = self_cap + parents_cap

    if entered_total <= ZERO:
        return ZERO, max_total, ZERO, notes

    # Insurance premiums MUST be paid via non-cash banking/digital mode
    eligible_self_ins = self_ins if claims.health_ins_paid_non_cash else ZERO
    eligible_parents_ins = parents_ins if claims.health_ins_paid_non_cash else ZERO
    if not claims.health_ins_paid_non_cash and (self_ins + parents_ins) > ZERO:
        notes.append(
            "Section 80D health insurance premiums paid in cash are disallowed (only preventive check-ups up to ₹5,000 permit cash)."
        )

    # Preventive health check-up capped at ₹5,000 OVERALL across self/family + parents
    allowed_prev_self = min(prev_self, tax_rules.LIMIT_80D_PREVENTIVE_OVERALL)
    remaining_prev = tax_rules.LIMIT_80D_PREVENTIVE_OVERALL - allowed_prev_self
    allowed_prev_parents = min(prev_parents, remaining_prev)
    if (prev_self + prev_parents) > tax_rules.LIMIT_80D_PREVENTIVE_OVERALL:
        notes.append("Preventive health check-up deduction is capped at ₹5,000 overall within Section 80D limits.")

    allowed_self = min(eligible_self_ins + allowed_prev_self, self_cap)
    allowed_parents = min(eligible_parents_ins + allowed_prev_parents, parents_cap)
    allowed_total = allowed_self + allowed_parents
    disallowed = max(ZERO, entered_total - allowed_total)

    if (eligible_self_ins + allowed_prev_self) > self_cap or (
        eligible_parents_ins + allowed_prev_parents
    ) > parents_cap:
        notes.append("Section 80D capped according to taxpayer and parents' age limits.")

    return round_money(allowed_total), max_total, round_money(disallowed), notes


def _compute_80g(
    claims: DeductionInput,
    adjusted_gti: Decimal,
) -> tuple[Decimal, list[str]]:
    notes: list[str] = []
    amount = to_decimal(claims.section_80g_eligible_donation, "section_80g_eligible_donation")
    if amount <= ZERO:
        return ZERO, notes

    if not claims.section_80g_non_cash and amount > tax_rules.LIMIT_80G_CASH:
        notes.append(
            "Cash donations exceeding ₹2,000 are disallowed under Section 80G."
        )
        return ZERO, notes

    cat = claims.section_80g_category
    if cat == "none":
        if claims.section_80g_verified_100_percent:
            return round_money(amount), notes
        notes.append(
            "Section 80G claim requires selecting a qualifying category (50%/100%, with/without 10% AGI limit) before inclusion."
        )
        return ZERO, notes

    qualifying_10pct = round_money(max(ZERO, adjusted_gti) * tax_rules.RATE_80G_QUALIFYING_LIMIT)
    if cat == "100_no_limit":
        return round_money(amount), notes
    if cat == "50_no_limit":
        return round_money(amount * Decimal("0.50")), notes
    if cat == "100_with_limit":
        allowed = min(amount, qualifying_10pct)
        if amount > qualifying_10pct:
            notes.append("Section 80G donation capped at 10% of Adjusted Gross Total Income.")
        return round_money(allowed), notes
    if cat == "50_with_limit":
        qualifying = min(amount, qualifying_10pct)
        allowed = round_money(qualifying * Decimal("0.50"))
        if amount > qualifying_10pct:
            notes.append("Section 80G donation capped at 50% of (10% of Adjusted Gross Total Income).")
        return allowed, notes

    return ZERO, notes


def process_deductions(
    regime: str,
    claims: DeductionInput | None,
    *,
    age: int,
    is_resident: bool,
    employment_type: str,
    salary_basic_plus_da: Decimal,
    savings_interest_income: Decimal,
    fd_interest_income: Decimal,
    gross_total_income: Decimal | None = None,
) -> DeductionResult:
    """Validate and cap eligible Chapter VI-A deductions for the given regime."""
    if claims is None:
        return DeductionResult(total=ZERO)

    notes: list[str] = []
    breakdown: dict[str, Decimal] = {}

    basic_da = to_decimal(salary_basic_plus_da, "salary_basic_plus_da")
    sav_int = to_decimal(savings_interest_income, "savings_interest_income")
    fd_int = to_decimal(fd_interest_income, "fd_interest_income")
    gti = to_decimal(gross_total_income, "gross_total_income") if gross_total_income is not None else ZERO

    # Section 80CCD(2) — employer NPS contribution (allowed under BOTH regimes for salaried)
    emp_nps_claim = to_decimal(claims.section_80ccd_2, "section_80ccd_2")
    if emp_nps_claim > ZERO:
        if employment_type != "Salaried" or basic_da <= ZERO:
            notes.append(
                "Section 80CCD(2) requires salaried employment with non-zero Basic + DA salary."
            )
        else:
            if regime == "new":
                rate = tax_rules.RATE_80CCD_2_PRIVATE_NEW
            else:
                rate = (
                    tax_rules.RATE_80CCD_2_GOVT
                    if claims.is_govt_employee
                    else tax_rules.RATE_80CCD_2_PRIVATE_OLD
                )
            cap = min(round_money(basic_da * rate), tax_rules.LIMIT_EMPLOYER_RETIRAL_POOL)
            allowed = min(emp_nps_claim, cap)
            if allowed > ZERO:
                breakdown["Section 80CCD(2) (Employer NPS)"] = allowed
            if emp_nps_claim > cap:
                notes.append(
                    f"Section 80CCD(2) capped at ₹{cap:,.2f} (regime rate limit / ₹7.5L employer pool)."
                )

    if regime == "new":
        disallowed_old_only = (
            to_decimal(claims.section_80c)
            + to_decimal(claims.section_80ccc)
            + to_decimal(claims.section_80ccd_1)
            + to_decimal(claims.section_80ccd_1b)
            + to_decimal(claims.section_80d_self_family)
            + to_decimal(claims.section_80d_parents)
            + to_decimal(claims.preventive_checkup_self_family)
            + to_decimal(claims.preventive_checkup_parents)
            + to_decimal(claims.section_80e_education_loan)
            + to_decimal(claims.section_80g_eligible_donation)
            + to_decimal(claims.section_80tta_or_80ttb_savings_interest)
            + to_decimal(claims.section_80ttb_fd_interest)
            + (Decimal("1") if claims.disability_80u_level != "none" else ZERO)
            + (Decimal("1") if claims.dependent_disability_80dd_level != "none" else ZERO)
        )
        if disallowed_old_only > ZERO:
            notes.append(
                "Old-regime-only Chapter VI-A deductions (80C/80CCD(1)/80CCD(1B)/80D/80E/80G/80TTA/80TTB/80U/80DD) are not permitted under the New Tax Regime."
            )
        total = sum(breakdown.values(), ZERO)
        return DeductionResult(total=round_money(total), breakdown=breakdown, notes=notes)

    # ------------------------------------------------------------------
    # Old Tax Regime Deductions
    # ------------------------------------------------------------------

    # 1. Section 80CCD(1) individual salary/GTI percentage cap before 80CCE pooling
    raw_80ccd_1 = to_decimal(claims.section_80ccd_1, "section_80ccd_1")
    eligible_80ccd_1 = raw_80ccd_1
    if raw_80ccd_1 > ZERO:
        if employment_type == "Salaried" and basic_da > ZERO:
            ccd1_cap = round_money(basic_da * tax_rules.RATE_80CCD_1_SALARIED)
            if raw_80ccd_1 > ccd1_cap:
                eligible_80ccd_1 = ccd1_cap
                notes.append("Section 80CCD(1) capped at 10% of Basic + DA salary.")
        elif gti > ZERO:
            ccd1_cap = round_money(gti * tax_rules.RATE_80CCD_1_NON_SALARIED)
            if raw_80ccd_1 > ccd1_cap:
                eligible_80ccd_1 = ccd1_cap
                notes.append("Section 80CCD(1) capped at 20% of Gross Total Income.")

    # Section 80CCE combined cap (80C + 80CCC + eligible 80CCD(1) <= ₹1,50,000)
    combined_80c_claim = (
        to_decimal(claims.section_80c, "section_80c")
        + to_decimal(claims.section_80ccc, "section_80ccc")
        + eligible_80ccd_1
    )
    if combined_80c_claim > ZERO:
        allowed_80c = min(combined_80c_claim, tax_rules.LIMIT_80C_COMBINED)
        breakdown["Section 80C / 80CCC / 80CCD(1) (Combined)"] = allowed_80c
        if combined_80c_claim > tax_rules.LIMIT_80C_COMBINED:
            notes.append("Combined 80C/80CCC/80CCD(1) deduction capped at ₹1,50,000 (Section 80CCE).")

    # 2. Section 80CCD(1B) additional NPS up to ₹50,000
    nps_1b_claim = to_decimal(claims.section_80ccd_1b, "section_80ccd_1b")
    if nps_1b_claim > ZERO:
        allowed_1b = min(nps_1b_claim, tax_rules.LIMIT_80CCD_1B)
        breakdown["Section 80CCD(1B) (Additional NPS)"] = allowed_1b
        if nps_1b_claim > tax_rules.LIMIT_80CCD_1B:
            notes.append("Section 80CCD(1B) capped at ₹50,000.")

    # 3. Section 80D health insurance & preventive check-up
    allowed_80d, _, _, notes_80d = _compute_80d(claims, age)
    notes.extend(notes_80d)
    if allowed_80d > ZERO:
        breakdown["Section 80D (Health Insurance)"] = allowed_80d

    # 4. Section 80E education loan interest
    edu_claim = to_decimal(claims.section_80e_education_loan, "section_80e_education_loan")
    if edu_claim > ZERO:
        breakdown["Section 80E (Education Loan Interest)"] = edu_claim

    # 5. Section 24(b) self-occupied interest ONLY when process_deductions is called directly
    # without house-property routing (preserves exact Phase 4 compatibility).
    # When called from calculator.py, 24(b) is handled via calculate_house_property_24b()
    # and skipped here to guarantee zero double-counting.
    if claims.hp_property_type == "none":
        home_int_claim = to_decimal(
            claims.section_24b_self_occupied_interest,
            "section_24b_self_occupied_interest",
        )
        if home_int_claim > ZERO:
            allowed_24b = min(home_int_claim, tax_rules.LIMIT_24B_SELF_OCCUPIED)
            breakdown["Section 24(b) (Self-Occupied Home Loan Interest)"] = allowed_24b
            if home_int_claim > tax_rules.LIMIT_24B_SELF_OCCUPIED:
                notes.append("Section 24(b) self-occupied housing loan interest capped at ₹2,00,000.")

    # 6. Section 80TTA / 80TTB (mutually exclusive)
    tta_claim = to_decimal(claims.section_80tta_or_80ttb_savings_interest)
    ttb_fd_claim = to_decimal(claims.section_80ttb_fd_interest)
    if is_resident and age >= 60:
        eligible_interest = min(tta_claim, sav_int) + min(ttb_fd_claim, fd_int)
        if eligible_interest > ZERO:
            allowed_ttb = min(eligible_interest, tax_rules.LIMIT_80TTB)
            breakdown["Section 80TTB (Senior Deposit Interest)"] = allowed_ttb
            if eligible_interest > tax_rules.LIMIT_80TTB:
                notes.append("Section 80TTB capped at ₹50,000 (80TTA cannot be claimed additionally).")
    else:
        if ttb_fd_claim > ZERO:
            notes.append("Section 80TTB FD interest deduction applies only to resident senior citizens (60+).")
        if tta_claim > ZERO:
            eligible_sav = min(tta_claim, sav_int)
            if eligible_sav > ZERO:
                allowed_tta = min(eligible_sav, tax_rules.LIMIT_80TTA)
                breakdown["Section 80TTA (Savings Account Interest)"] = allowed_tta
                if eligible_sav > tax_rules.LIMIT_80TTA:
                    notes.append("Section 80TTA capped at ₹10,000.")

    # 7. Section 80U (self disability, resident individuals only)
    if claims.disability_80u_level != "none":
        if not is_resident:
            notes.append("Section 80U disability deduction is available only to resident individuals.")
        elif claims.disability_80u_level == "severe":
            breakdown["Section 80U (Severe Disability)"] = tax_rules.LIMIT_80U_SEVERE
        elif claims.disability_80u_level == "normal":
            breakdown["Section 80U (Disability)"] = tax_rules.LIMIT_80U_NORMAL

    # 8. Section 80DD (dependent disability, resident individuals only)
    if claims.dependent_disability_80dd_level != "none":
        if not is_resident:
            notes.append("Section 80DD dependent disability deduction is available only to resident individuals.")
        elif claims.dependent_disability_80dd_level == "severe":
            breakdown["Section 80DD (Severe Dependent Disability)"] = tax_rules.LIMIT_80DD_SEVERE
        elif claims.dependent_disability_80dd_level == "normal":
            breakdown["Section 80DD (Dependent Disability)"] = tax_rules.LIMIT_80DD_NORMAL

    # 9. Section 80G (calculated last so Adjusted GTI excludes other Chapter VI-A deductions)
    other_via_total = sum(breakdown.values(), ZERO)
    adjusted_gti = max(ZERO, gti - other_via_total) if gti > ZERO else ZERO
    allowed_80g, notes_80g = _compute_80g(claims, adjusted_gti)
    notes.extend(notes_80g)
    if allowed_80g > ZERO:
        breakdown["Section 80G (Eligible Donations)"] = allowed_80g

    total = sum(breakdown.values(), ZERO)
    return DeductionResult(total=round_money(total), breakdown=breakdown, notes=notes)


def build_deduction_input_from_record(record: DeductionDetails | None) -> DeductionInput | None:
    """Convert a saved DeductionDetails ORM row into a structured DeductionInput."""
    if record is None:
        return None

    return DeductionInput(
        section_80c=record.total_80c_entered,
        section_80ccd_1=to_decimal(record.nps_employee_80ccd_1),
        section_80ccd_1b=to_decimal(record.nps_voluntary_80ccd_1b),
        section_80ccd_2=to_decimal(record.nps_employer_80ccd_2),
        is_govt_employee=bool(record.is_govt_employee),
        section_80d_self_family=(
            to_decimal(record.health_ins_self_spouse) + to_decimal(record.health_ins_children)
        ),
        self_or_spouse_senior=bool(record.self_or_spouse_senior),
        section_80d_parents=to_decimal(record.health_ins_parents),
        parents_senior=bool(record.parents_senior),
        preventive_checkup_self_family=to_decimal(record.preventive_checkup_self_family),
        preventive_checkup_parents=to_decimal(record.preventive_checkup_parents),
        health_ins_paid_non_cash=bool(record.health_ins_paid_non_cash),
        section_80e_education_loan=to_decimal(record.edu_loan_interest_80e),
        section_80g_eligible_donation=to_decimal(record.donation_80g_amount),
        section_80g_category=record.donation_80g_category,
        section_80g_non_cash=bool(record.donation_80g_non_cash),
        section_24b_self_occupied_interest=to_decimal(record.home_loan_interest),
        hp_property_type=record.hp_property_type,
        home_loan_purpose=record.home_loan_purpose,
        home_loan_sanction_date=record.home_loan_sanction_date,
        property_completed_within_5y=bool(record.property_completed_within_5y),
        hp_annual_rent_received=to_decimal(record.hp_annual_rent_received),
        hp_municipal_taxes_paid=to_decimal(record.hp_municipal_taxes_paid),
        section_80tta_or_80ttb_savings_interest=to_decimal(record.savings_interest_80tta),
        section_80ttb_fd_interest=to_decimal(record.senior_fd_interest_80ttb),
        disability_80u_level=record.disability_80u_level,
        dependent_disability_80dd_level=record.dependent_disability_80dd_level,
        hra_basic_salary=to_decimal(record.hra_basic_salary),
        hra_dearness_allowance=to_decimal(record.hra_dearness_allowance),
        hra_received=to_decimal(record.hra_received),
        hra_rent_paid=to_decimal(record.hra_rent_paid),
        hra_city_type=record.hra_city_type,
    )


def summarize_deductions_for_dashboard(
    claims: DeductionInput | None,
    *,
    age: int,
    is_resident: bool,
    employment_type: str,
    salary_basic_plus_da: Decimal,
    savings_interest_income: Decimal,
    fd_interest_income: Decimal,
    gross_total_income: Decimal,
) -> list[SectionSummaryRow]:
    """Generate clean section-by-section summary rows for the Deduction Dashboard."""
    if claims is None:
        return []

    old_res = process_deductions(
        "old",
        claims,
        age=age,
        is_resident=is_resident,
        employment_type=employment_type,
        salary_basic_plus_da=salary_basic_plus_da,
        savings_interest_income=savings_interest_income,
        fd_interest_income=fd_interest_income,
        gross_total_income=gross_total_income,
    )
    new_res = process_deductions(
        "new",
        claims,
        age=age,
        is_resident=is_resident,
        employment_type=employment_type,
        salary_basic_plus_da=salary_basic_plus_da,
        savings_interest_income=savings_interest_income,
        fd_interest_income=fd_interest_income,
        gross_total_income=gross_total_income,
    )

    rows: list[SectionSummaryRow] = []

    # 80C combined
    entered_80c = to_decimal(claims.section_80c) + to_decimal(claims.section_80ccc) + to_decimal(claims.section_80ccd_1)
    elig_80c = old_res.breakdown.get("Section 80C / 80CCC / 80CCD(1) (Combined)", ZERO)
    rows.append(
        SectionSummaryRow(
            section="Section 80C / 80CCD(1)",
            entered=entered_80c,
            eligible_old=elig_80c,
            eligible_new=ZERO,
            max_limit=tax_rules.LIMIT_80C_COMBINED,
            disallowed_old=max(ZERO, entered_80c - elig_80c),
            remaining_old=max(ZERO, tax_rules.LIMIT_80C_COMBINED - elig_80c),
            regime_note="Old Regime only",
        )
    )

    # 80CCD(1B)
    entered_1b = to_decimal(claims.section_80ccd_1b)
    elig_1b = old_res.breakdown.get("Section 80CCD(1B) (Additional NPS)", ZERO)
    rows.append(
        SectionSummaryRow(
            section="Section 80CCD(1B) (NPS)",
            entered=entered_1b,
            eligible_old=elig_1b,
            eligible_new=ZERO,
            max_limit=tax_rules.LIMIT_80CCD_1B,
            disallowed_old=max(ZERO, entered_1b - elig_1b),
            remaining_old=max(ZERO, tax_rules.LIMIT_80CCD_1B - elig_1b),
            regime_note="Old Regime only",
        )
    )

    # 80CCD(2)
    entered_2 = to_decimal(claims.section_80ccd_2)
    elig_2_old = old_res.breakdown.get("Section 80CCD(2) (Employer NPS)", ZERO)
    elig_2_new = new_res.breakdown.get("Section 80CCD(2) (Employer NPS)", ZERO)
    max_2_old = (
        min(
            round_money(
                salary_basic_plus_da
                * (tax_rules.RATE_80CCD_2_GOVT if claims.is_govt_employee else tax_rules.RATE_80CCD_2_PRIVATE_OLD)
            ),
            tax_rules.LIMIT_EMPLOYER_RETIRAL_POOL,
        )
        if employment_type == "Salaried" and salary_basic_plus_da > ZERO
        else ZERO
    )
    rows.append(
        SectionSummaryRow(
            section="Section 80CCD(2) (Employer NPS)",
            entered=entered_2,
            eligible_old=elig_2_old,
            eligible_new=elig_2_new,
            max_limit=max_2_old if max_2_old > ZERO else None,
            disallowed_old=max(ZERO, entered_2 - elig_2_old),
            remaining_old=max(ZERO, max_2_old - elig_2_old) if max_2_old > ZERO else None,
            regime_note="Both Regimes (14% New)",
        )
    )

    # 80D
    elig_80d, max_80d, dis_80d, notes_80d = _compute_80d(claims, age)
    ent_80d = (
        to_decimal(claims.section_80d_self_family)
        + to_decimal(claims.section_80d_parents)
        + to_decimal(claims.preventive_checkup_self_family)
        + to_decimal(claims.preventive_checkup_parents)
    )
    rows.append(
        SectionSummaryRow(
            section="Section 80D (Health Insurance)",
            entered=ent_80d,
            eligible_old=elig_80d,
            eligible_new=ZERO,
            max_limit=max_80d,
            disallowed_old=dis_80d,
            remaining_old=max(ZERO, max_80d - elig_80d),
            regime_note="Old Regime only",
            notes=notes_80d,
        )
    )

    # HRA
    hra_old = calculate_hra_exemption(
        regime="old",
        employment_type=employment_type,
        basic_salary=claims.hra_basic_salary,
        dearness_allowance=claims.hra_dearness_allowance,
        hra_received=claims.hra_received,
        rent_paid=claims.hra_rent_paid,
        city_type=claims.hra_city_type,
    )
    rows.append(
        SectionSummaryRow(
            section="Section 10(13A) (HRA)",
            entered=claims.hra_received,
            eligible_old=hra_old.exempt_amount,
            eligible_new=ZERO,
            max_limit=claims.hra_received if claims.hra_received > ZERO else None,
            disallowed_old=max(ZERO, claims.hra_received - hra_old.exempt_amount),
            remaining_old=None,
            regime_note="Old Regime only",
            notes=hra_old.notes,
        )
    )

    # 24(b)
    hp_old = calculate_house_property_24b(regime="old", claims=claims)
    entered_24b = to_decimal(claims.section_24b_self_occupied_interest)
    effective_hp_type = claims.hp_property_type
    if effective_hp_type == "none" and entered_24b > ZERO:
        effective_hp_type = "self_occupied"
    if effective_hp_type == "let_out":
        cap_24b: Decimal | None = None
        disallowed_24b = ZERO
        remaining_24b = None
    elif effective_hp_type == "self_occupied":
        eligible_for_2l = (
            claims.home_loan_purpose == "acquisition_construction"
            and claims.property_completed_within_5y
            and (
                claims.home_loan_sanction_date is None
                or claims.home_loan_sanction_date >= tax_rules.SECTION_24B_CUTOFF_DATE
            )
        )
        cap_24b = (
            tax_rules.LIMIT_24B_SELF_OCCUPIED
            if eligible_for_2l
            else tax_rules.LIMIT_24B_SELF_OCCUPIED_REDUCED
        )
        disallowed_24b = max(ZERO, entered_24b - hp_old.eligible_interest_24b)
        remaining_24b = max(ZERO, cap_24b - hp_old.eligible_interest_24b)
    else:
        cap_24b = None
        disallowed_24b = ZERO
        remaining_24b = None

    rows.append(
        SectionSummaryRow(
            section="Section 24(b) (Home Loan Interest)",
            entered=entered_24b,
            eligible_old=hp_old.loss_deduction_against_other_heads,
            eligible_new=ZERO,
            max_limit=cap_24b,
            disallowed_old=disallowed_24b,
            remaining_old=remaining_24b,
            regime_note=hp_old.max_limit_note,
            notes=hp_old.notes,
        )
    )

    # 80E, 80G, 80TTA/80TTB, 80U, 80DD
    for label, entered_val, key, cap, note in [
        (
            "Section 80E (Education Loan)",
            to_decimal(claims.section_80e_education_loan),
            "Section 80E (Education Loan Interest)",
            None,
            "Old Regime only (no statutory cap)",
        ),
        (
            "Section 80G (Donations)",
            to_decimal(claims.section_80g_eligible_donation),
            "Section 80G (Eligible Donations)",
            None,
            "Old Regime only (category & AGI rules)",
        ),
        (
            "Section 80TTA / 80TTB (Interest)",
            to_decimal(claims.section_80tta_or_80ttb_savings_interest) + to_decimal(claims.section_80ttb_fd_interest),
            "Section 80TTB (Senior Deposit Interest)" if is_resident and age >= 60 else "Section 80TTA (Savings Account Interest)",
            tax_rules.LIMIT_80TTB if is_resident and age >= 60 else tax_rules.LIMIT_80TTA,
            "Old Regime only (mutually exclusive)",
        ),
        (
            "Section 80U (Self Disability)",
            tax_rules.LIMIT_80U_SEVERE if claims.disability_80u_level == "severe" else (tax_rules.LIMIT_80U_NORMAL if claims.disability_80u_level == "normal" else ZERO),
            "Section 80U (Severe Disability)" if claims.disability_80u_level == "severe" else "Section 80U (Disability)",
            tax_rules.LIMIT_80U_SEVERE if claims.disability_80u_level == "severe" else tax_rules.LIMIT_80U_NORMAL,
            "Old Regime only (resident individual)",
        ),
        (
            "Section 80DD (Dependent Disability)",
            tax_rules.LIMIT_80DD_SEVERE if claims.dependent_disability_80dd_level == "severe" else (tax_rules.LIMIT_80DD_NORMAL if claims.dependent_disability_80dd_level == "normal" else ZERO),
            "Section 80DD (Severe Dependent Disability)" if claims.dependent_disability_80dd_level == "severe" else "Section 80DD (Dependent Disability)",
            tax_rules.LIMIT_80DD_SEVERE if claims.dependent_disability_80dd_level == "severe" else tax_rules.LIMIT_80DD_NORMAL,
            "Old Regime only (resident individual)",
        ),
    ]:
        elig = old_res.breakdown.get(key, ZERO)
        rows.append(
            SectionSummaryRow(
                section=label,
                entered=entered_val,
                eligible_old=elig,
                eligible_new=ZERO,
                max_limit=cap,
                disallowed_old=max(ZERO, entered_val - elig),
                remaining_old=max(ZERO, cap - elig) if cap is not None else None,
                regime_note=note,
            )
        )

    return rows
