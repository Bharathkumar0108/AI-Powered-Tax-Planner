"""WTForms definitions for Phase 5 tax deduction management."""

from datetime import date
from decimal import Decimal

from flask_wtf import FlaskForm
from wtforms import BooleanField, DateField, DecimalField, SelectField, SubmitField
from wtforms.fields.choices import SelectChoice
from wtforms.validators import DataRequired, NumberRange, Optional, ValidationError

from app.models.income import DEFAULT_FINANCIAL_YEAR

MAX_MONEY = Decimal("999999999999.99")


def _money_field(label: str, description: str = "") -> DecimalField:
    return DecimalField(
        label,
        places=2,
        rounding=None,
        default=Decimal("0.00"),
        description=description,
        validators=[
            Optional(),
            NumberRange(min=Decimal("0"), max=MAX_MONEY, message="Amount must be 0 or greater."),
        ],
    )


class DeductionDetailsForm(FlaskForm):
    """Comprehensive deduction, HRA, and house-property input form."""

    financial_year = SelectField(
        "Financial Year",
        choices=[SelectChoice(DEFAULT_FINANCIAL_YEAR, "FY 2025–26")],
        default=DEFAULT_FINANCIAL_YEAR,
        validators=[DataRequired()],
    )

    # Section 80C
    ppf_80c = _money_field("Public Provident Fund (PPF) (₹)")
    epf_80c = _money_field("Employee Provident Fund (EPF) (₹)")
    elss_80c = _money_field("ELSS Mutual Funds (₹)")
    lic_80c = _money_field("Life Insurance Premiums (₹)")
    tuition_fees_80c = _money_field("Eligible Children Tuition Fees (₹)")
    home_loan_principal_80c = _money_field("Home Loan Principal Repayment (₹)")
    other_80c = _money_field("Other Qualifying 80C Investments (₹)")

    # Section 80D
    health_ins_self_spouse = _money_field("Self & Spouse Health Insurance (₹)")
    health_ins_children = _money_field("Dependent Children Health Insurance (₹)")
    self_or_spouse_senior = BooleanField("Self or spouse is a senior citizen (60+)")
    health_ins_parents = _money_field("Parents' Health Insurance (₹)")
    parents_senior = BooleanField("Parents are senior citizens (60+)")
    preventive_checkup_self_family = _money_field("Preventive Check-up: Self/Family (₹)")
    preventive_checkup_parents = _money_field("Preventive Check-up: Parents (₹)")
    health_ins_paid_non_cash = BooleanField("Insurance premiums paid via non-cash mode (UPI/bank/card)", default=True)

    # Section 80CCD (NPS)
    nps_employee_80ccd_1 = _money_field("Employee NPS Contribution – 80CCD(1) (₹)", "Included inside ₹1.5L 80CCE cap.")
    nps_voluntary_80ccd_1b = _money_field("Additional Voluntary NPS – 80CCD(1B) (₹)", "Up to ₹50,000 (Old Regime only).")
    nps_employer_80ccd_2 = _money_field("Employer NPS Contribution – 80CCD(2) (₹)", "Allowed under both regimes.")
    is_govt_employee = BooleanField("Central/State Government Employee")

    # Section 24(b) & House Property
    hp_property_type = SelectField(
        "Property Type",
        choices=[
            SelectChoice("none", "No House Property / Home Loan"),
            SelectChoice("self_occupied", "Self-Occupied Property"),
            SelectChoice("let_out", "Let-Out (Rented) Property"),
        ],
        default="none",
    )
    home_loan_interest = _money_field("Annual Home Loan Interest Paid (₹)")
    home_loan_purpose = SelectField(
        "Loan Purpose",
        choices=[
            SelectChoice("acquisition_construction", "Acquisition or Construction"),
            SelectChoice("repair_renewal", "Repair, Renewal, or Reconstruction"),
        ],
        default="acquisition_construction",
    )
    home_loan_sanction_date = DateField(
        "Loan Sanction Date",
        format="%Y-%m-%d",
        validators=[Optional()],
    )
    property_completed_within_5y = BooleanField("Construction completed within 5 years (if applicable)", default=True)
    hp_annual_rent_received = _money_field("Annual Rent Received (Let-Out) (₹)")
    hp_municipal_taxes_paid = _money_field("Municipal Taxes Paid (Let-Out) (₹)")

    # Other Deductions
    edu_loan_interest_80e = _money_field("Section 80E – Education Loan Interest (₹)")
    donation_80g_amount = _money_field("Section 80G – Donation Amount (₹)")
    donation_80g_category = SelectField(
        "Section 80G Category",
        choices=[
            SelectChoice("none", "Not Applicable / Unverified"),
            SelectChoice("100_no_limit", "100% deduction without qualifying limit"),
            SelectChoice("50_no_limit", "50% deduction without qualifying limit"),
            SelectChoice("100_with_limit", "100% subject to 10% AGI limit"),
            SelectChoice("50_with_limit", "50% subject to 10% AGI limit"),
        ],
        default="none",
    )
    donation_80g_non_cash = BooleanField("Donation paid via non-cash mode (required if > ₹2,000)", default=True)
    savings_interest_80tta = _money_field("Savings Account Interest Claim – 80TTA / 80TTB (₹)")
    senior_fd_interest_80ttb = _money_field("FD / Deposit Interest Claim – 80TTB (60+ only) (₹)")
    disability_80u_level = SelectField(
        "Section 80U – Self Disability",
        choices=[
            SelectChoice("none", "None"),
            SelectChoice("normal", "Disability 40%–79% (₹75,000)"),
            SelectChoice("severe", "Severe Disability 80%+ (₹1,25,000)"),
        ],
        default="none",
    )
    dependent_disability_80dd_level = SelectField(
        "Section 80DD – Dependent Disability",
        choices=[
            SelectChoice("none", "None"),
            SelectChoice("normal", "Disability 40%–79% (₹75,000)"),
            SelectChoice("severe", "Severe Disability 80%+ (₹1,25,000)"),
        ],
        default="none",
    )

    # Section 10(13A) HRA
    hra_basic_salary = _money_field("HRA Calc – Basic Salary (₹)")
    hra_dearness_allowance = _money_field("HRA Calc – Eligible DA (₹)")
    hra_received = _money_field("HRA Received (₹)")
    hra_rent_paid = _money_field("Actual Rent Paid (₹)")
    hra_city_type = SelectField(
        "City Type (HRA)",
        choices=[
            SelectChoice("non_metro", "Non-Metro City (40%)"),
            SelectChoice("metro", "Metro City – Delhi, Mumbai, Kolkata, Chennai (50%)"),
        ],
        default="non_metro",
    )

    submit = SubmitField("Save Deductions")

    def validate_home_loan_sanction_date(self, field) -> None:
        if field.data is not None and field.data > date.today():
            raise ValidationError("Loan sanction date cannot be in the future.")
