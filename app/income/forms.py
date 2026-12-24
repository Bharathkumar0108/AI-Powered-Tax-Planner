"""WTForms definitions for taxpayer information and income details."""

from datetime import date
from decimal import Decimal

from flask_wtf import FlaskForm
from wtforms import DateField, DecimalField, SelectField, StringField, SubmitField
from wtforms.fields.choices import SelectChoice
from wtforms.validators import DataRequired, Length, NumberRange, Optional, ValidationError

from app.models.income import (
    DEFAULT_FINANCIAL_YEAR,
    EMPLOYMENT_TYPE_OPTIONS,
    RESIDENTIAL_STATUS_OPTIONS,
)
from app.tax.tax_rules import FY_END_DATE

MAX_MONETARY_AMOUNT = Decimal("999999999999.99")
MIN_BIRTH_DATE = date(1900, 1, 1)

RESIDENTIAL_STATUS_CHOICES = [SelectChoice(opt, opt) for opt in RESIDENTIAL_STATUS_OPTIONS]
EMPLOYMENT_TYPE_CHOICES = [SelectChoice(opt, opt) for opt in EMPLOYMENT_TYPE_OPTIONS]
FINANCIAL_YEAR_CHOICES = [SelectChoice(DEFAULT_FINANCIAL_YEAR, "FY 2025–26")]


def _strip(value: str | None) -> str | None:
    return value.strip() if isinstance(value, str) else value


def _money_field(label: str, description: str = "") -> DecimalField:
    return DecimalField(
        label,
        places=2,
        rounding=None,
        default=Decimal("0.00"),
        description=description,
        validators=[
            Optional(),
            NumberRange(
                min=Decimal("0"),
                max=MAX_MONETARY_AMOUNT,
                message="Amount must be 0 or greater.",
            ),
        ],
    )


class IncomeDetailsForm(FlaskForm):
    """Multi-section taxpayer profile and annual income entry form."""

    # Section 1: Personal Information
    full_name = StringField(
        "Full Name",
        filters=[_strip],
        description="Prefilled from your registered account.",
        validators=[
            DataRequired(message="Full name is required."),
            Length(min=2, max=120, message="Full name must be between 2 and 120 characters."),
        ],
    )
    date_of_birth = DateField(
        "Date of Birth",
        format="%Y-%m-%d",
        description="Used in later phases for age-based slab rules.",
        validators=[DataRequired(message="Date of birth is required.")],
    )
    residential_status = SelectField(
        "Residential Status",
        choices=RESIDENTIAL_STATUS_CHOICES,
        validators=[DataRequired(message="Please select your residential status.")],
    )

    # Section 2: Employment Information
    employment_type = SelectField(
        "Employment Type",
        choices=EMPLOYMENT_TYPE_CHOICES,
        validators=[DataRequired(message="Please select your employment type.")],
    )
    financial_year = SelectField(
        "Financial Year",
        choices=FINANCIAL_YEAR_CHOICES,
        default=DEFAULT_FINANCIAL_YEAR,
        validators=[DataRequired(message="Financial year is required.")],
    )

    # Section 3: Salary Details (preserved separately for future tax rules)
    basic_salary = _money_field(
        "Annual Basic Salary (₹)",
        "Fixed annual basic pay before allowances.",
    )
    dearness_allowance = _money_field(
        "Dearness Allowance (₹)",
        "Cost-of-living adjustment allowance, if applicable.",
    )
    hra = _money_field(
        "House Rent Allowance / HRA (₹)",
        "Total annual HRA received. Exemption rules will be applied later.",
    )
    special_allowance = _money_field(
        "Special Allowance (₹)",
        "Fixed special or flexible benefit allowance.",
    )
    other_allowances = _money_field(
        "Other Allowances (₹)",
        "Conveyance, medical, education, or other employer allowances.",
    )
    annual_bonus = _money_field(
        "Annual Bonus (₹)",
        "Performance bonus, variable pay, or ex-gratia payout.",
    )
    other_taxable_salary = _money_field(
        "Other Taxable Salary Components (₹)",
        "Any remaining taxable salary items such as arrears or perquisites.",
    )

    # Section 4: Other Income Details
    savings_interest = _money_field(
        "Interest from Savings Accounts (₹)",
        "Total interest earned across savings bank accounts.",
    )
    fd_interest = _money_field(
        "Fixed Deposit Interest (₹)",
        "Annual interest earned or accrued on fixed deposits.",
    )
    rental_income = _money_field(
        "Rental Income (₹)",
        "Annual gross rent received from house property.",
    )
    dividend_income = _money_field(
        "Dividend Income (₹)",
        "Dividends received from shares or mutual funds.",
    )
    capital_gains = _money_field(
        "Capital Gains (₹)",
        "Kept separate because special tax rates may apply.",
    )
    other_income = _money_field(
        "Other Income (₹)",
        "Any other miscellaneous income earned during the year.",
    )

    submit = SubmitField("Save Income Details")

    def validate_date_of_birth(self, field) -> None:
        if field.data is None:
            return
        today = date.today()
        if field.data > today:
            raise ValidationError("Date of birth cannot be in the future.")
        if field.data > FY_END_DATE:
            raise ValidationError(
                f"Date of birth cannot be after {FY_END_DATE.strftime('%d-%m-%Y')} for {DEFAULT_FINANCIAL_YEAR}."
            )
        if field.data < MIN_BIRTH_DATE:
            raise ValidationError("Please enter a valid date of birth on or after 01-01-1900.")
