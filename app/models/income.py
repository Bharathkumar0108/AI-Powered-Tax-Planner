"""Income details and taxpayer profile database model."""

from datetime import datetime, timezone
from decimal import Decimal

from app.models import db

DEFAULT_FINANCIAL_YEAR = "FY 2025-26"

RESIDENTIAL_STATUS_OPTIONS = (
    "Resident",
    "Non-Resident",
    "Resident but Not Ordinarily Resident",
)

EMPLOYMENT_TYPE_OPTIONS = (
    "Salaried",
    "Self-employed",
    "Business",
    "Other",
)


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _as_money(value: Decimal | int | float | None) -> Decimal:
    if value is None:
        return Decimal("0.00")
    return Decimal(str(value)).quantize(Decimal("0.01"))


class IncomeDetails(db.Model):
    """Stores taxpayer profile and annual income components for a user and financial year."""

    __tablename__ = "income_details"
    __table_args__ = (
        db.UniqueConstraint("user_id", "financial_year", name="uq_income_user_fy"),
        db.CheckConstraint("basic_salary >= 0", name="ck_income_basic_salary_nonneg"),
        db.CheckConstraint("dearness_allowance >= 0", name="ck_income_da_nonneg"),
        db.CheckConstraint("hra >= 0", name="ck_income_hra_nonneg"),
        db.CheckConstraint("special_allowance >= 0", name="ck_income_special_allow_nonneg"),
        db.CheckConstraint("other_allowances >= 0", name="ck_income_other_allow_nonneg"),
        db.CheckConstraint("annual_bonus >= 0", name="ck_income_bonus_nonneg"),
        db.CheckConstraint("other_taxable_salary >= 0", name="ck_income_other_salary_nonneg"),
        db.CheckConstraint("savings_interest >= 0", name="ck_income_savings_int_nonneg"),
        db.CheckConstraint("fd_interest >= 0", name="ck_income_fd_int_nonneg"),
        db.CheckConstraint("rental_income >= 0", name="ck_income_rental_nonneg"),
        db.CheckConstraint("dividend_income >= 0", name="ck_income_dividend_nonneg"),
        db.CheckConstraint("capital_gains >= 0", name="ck_income_cap_gains_nonneg"),
        db.CheckConstraint("other_income >= 0", name="ck_income_other_income_nonneg"),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    financial_year = db.Column(
        db.String(20),
        nullable=False,
        default=DEFAULT_FINANCIAL_YEAR,
    )

    # Personal & employment information (no Aadhaar, PAN, or bank account numbers)
    full_name = db.Column(db.String(120), nullable=False)
    date_of_birth = db.Column(db.Date, nullable=False)
    residential_status = db.Column(db.String(60), nullable=False)
    employment_type = db.Column(db.String(40), nullable=False)

    # Salary income components preserved separately for future tax-rule processing
    basic_salary = db.Column(db.Numeric(14, 2, asdecimal=True), nullable=False, default=Decimal("0.00"))
    dearness_allowance = db.Column(db.Numeric(14, 2, asdecimal=True), nullable=False, default=Decimal("0.00"))
    hra = db.Column(db.Numeric(14, 2, asdecimal=True), nullable=False, default=Decimal("0.00"))
    special_allowance = db.Column(db.Numeric(14, 2, asdecimal=True), nullable=False, default=Decimal("0.00"))
    other_allowances = db.Column(db.Numeric(14, 2, asdecimal=True), nullable=False, default=Decimal("0.00"))
    annual_bonus = db.Column(db.Numeric(14, 2, asdecimal=True), nullable=False, default=Decimal("0.00"))
    other_taxable_salary = db.Column(db.Numeric(14, 2, asdecimal=True), nullable=False, default=Decimal("0.00"))

    # Other income details (capital gains kept separate due to special tax rates)
    savings_interest = db.Column(db.Numeric(14, 2, asdecimal=True), nullable=False, default=Decimal("0.00"))
    fd_interest = db.Column(db.Numeric(14, 2, asdecimal=True), nullable=False, default=Decimal("0.00"))
    rental_income = db.Column(db.Numeric(14, 2, asdecimal=True), nullable=False, default=Decimal("0.00"))
    dividend_income = db.Column(db.Numeric(14, 2, asdecimal=True), nullable=False, default=Decimal("0.00"))
    capital_gains = db.Column(db.Numeric(14, 2, asdecimal=True), nullable=False, default=Decimal("0.00"))
    other_income = db.Column(db.Numeric(14, 2, asdecimal=True), nullable=False, default=Decimal("0.00"))

    created_at = db.Column(db.DateTime(timezone=True), default=_utc_now, nullable=False)
    updated_at = db.Column(
        db.DateTime(timezone=True),
        default=_utc_now,
        onupdate=_utc_now,
        nullable=False,
    )

    user = db.relationship(
        "User",
        backref=db.backref("income_records", lazy="dynamic", cascade="all, delete-orphan"),
    )

    @property
    def total_salary_components(self) -> Decimal:
        """Sum of all entered salary components (not taxable income calculation)."""
        return (
            _as_money(self.basic_salary)
            + _as_money(self.dearness_allowance)
            + _as_money(self.hra)
            + _as_money(self.special_allowance)
            + _as_money(self.other_allowances)
            + _as_money(self.annual_bonus)
            + _as_money(self.other_taxable_salary)
        )

    @property
    def total_other_income_excl_capital_gains(self) -> Decimal:
        """Sum of non-salary income excluding capital gains."""
        return (
            _as_money(self.savings_interest)
            + _as_money(self.fd_interest)
            + _as_money(self.rental_income)
            + _as_money(self.dividend_income)
            + _as_money(self.other_income)
        )

    @property
    def total_other_income(self) -> Decimal:
        """Sum of all entered non-salary income categories including capital gains."""
        return self.total_other_income_excl_capital_gains + _as_money(self.capital_gains)

    @property
    def completion_status(self) -> str:
        required_present = all(
            [
                bool(self.full_name and self.full_name.strip()),
                self.date_of_birth is not None,
                bool(self.residential_status),
                bool(self.employment_type),
                bool(self.financial_year),
            ]
        )
        return "Complete" if required_present else "Incomplete"

    def __repr__(self) -> str:
        return f"<IncomeDetails id={self.id} user_id={self.user_id} financial_year={self.financial_year!r}>"
