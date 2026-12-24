"""Database model for taxpayer deductions, HRA details, and home loan interest."""

from datetime import datetime, timezone
from decimal import Decimal

from app.models import db
from app.models.income import DEFAULT_FINANCIAL_YEAR


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _money(value: Decimal | int | float | None) -> Decimal:
    if value is None:
        return Decimal("0.00")
    return Decimal(str(value)).quantize(Decimal("0.01"))


class DeductionDetails(db.Model):
    """Stores annual deduction claims, HRA inputs, and home-loan details per user and FY."""

    __tablename__ = "deduction_details"
    __table_args__ = (
        db.UniqueConstraint("user_id", "financial_year", name="uq_deduction_user_fy"),
        db.CheckConstraint("ppf_80c >= 0", name="ck_ded_ppf_nonneg"),
        db.CheckConstraint("epf_80c >= 0", name="ck_ded_epf_nonneg"),
        db.CheckConstraint("elss_80c >= 0", name="ck_ded_elss_nonneg"),
        db.CheckConstraint("lic_80c >= 0", name="ck_ded_lic_nonneg"),
        db.CheckConstraint("tuition_fees_80c >= 0", name="ck_ded_tuition_nonneg"),
        db.CheckConstraint("home_loan_principal_80c >= 0", name="ck_ded_hl_principal_nonneg"),
        db.CheckConstraint("other_80c >= 0", name="ck_ded_other_80c_nonneg"),
        db.CheckConstraint("health_ins_self_spouse >= 0", name="ck_ded_80d_self_nonneg"),
        db.CheckConstraint("health_ins_children >= 0", name="ck_ded_80d_children_nonneg"),
        db.CheckConstraint("health_ins_parents >= 0", name="ck_ded_80d_parents_nonneg"),
        db.CheckConstraint("preventive_checkup_self_family >= 0", name="ck_ded_80d_prev_self_nonneg"),
        db.CheckConstraint("preventive_checkup_parents >= 0", name="ck_ded_80d_prev_parents_nonneg"),
        db.CheckConstraint("nps_employee_80ccd_1 >= 0", name="ck_ded_nps_emp_nonneg"),
        db.CheckConstraint("nps_voluntary_80ccd_1b >= 0", name="ck_ded_nps_vol_nonneg"),
        db.CheckConstraint("nps_employer_80ccd_2 >= 0", name="ck_ded_nps_empr_nonneg"),
        db.CheckConstraint("home_loan_interest >= 0", name="ck_ded_hl_int_nonneg"),
        db.CheckConstraint("hp_annual_rent_received >= 0", name="ck_ded_hp_rent_nonneg"),
        db.CheckConstraint("hp_municipal_taxes_paid >= 0", name="ck_ded_hp_tax_nonneg"),
        db.CheckConstraint("edu_loan_interest_80e >= 0", name="ck_ded_80e_nonneg"),
        db.CheckConstraint("donation_80g_amount >= 0", name="ck_ded_80g_nonneg"),
        db.CheckConstraint("savings_interest_80tta >= 0", name="ck_ded_80tta_nonneg"),
        db.CheckConstraint("senior_fd_interest_80ttb >= 0", name="ck_ded_80ttb_nonneg"),
        db.CheckConstraint("hra_basic_salary >= 0", name="ck_ded_hra_basic_nonneg"),
        db.CheckConstraint("hra_dearness_allowance >= 0", name="ck_ded_hra_da_nonneg"),
        db.CheckConstraint("hra_received >= 0", name="ck_ded_hra_rec_nonneg"),
        db.CheckConstraint("hra_rent_paid >= 0", name="ck_ded_hra_rent_nonneg"),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    financial_year = db.Column(db.String(20), nullable=False, default=DEFAULT_FINANCIAL_YEAR)

    # Section 80C investments
    ppf_80c = db.Column(db.Numeric(14, 2, asdecimal=True), nullable=False, default=Decimal("0.00"))
    epf_80c = db.Column(db.Numeric(14, 2, asdecimal=True), nullable=False, default=Decimal("0.00"))
    elss_80c = db.Column(db.Numeric(14, 2, asdecimal=True), nullable=False, default=Decimal("0.00"))
    lic_80c = db.Column(db.Numeric(14, 2, asdecimal=True), nullable=False, default=Decimal("0.00"))
    tuition_fees_80c = db.Column(db.Numeric(14, 2, asdecimal=True), nullable=False, default=Decimal("0.00"))
    home_loan_principal_80c = db.Column(db.Numeric(14, 2, asdecimal=True), nullable=False, default=Decimal("0.00"))
    other_80c = db.Column(db.Numeric(14, 2, asdecimal=True), nullable=False, default=Decimal("0.00"))

    # Section 80D health insurance
    health_ins_self_spouse = db.Column(db.Numeric(14, 2, asdecimal=True), nullable=False, default=Decimal("0.00"))
    health_ins_children = db.Column(db.Numeric(14, 2, asdecimal=True), nullable=False, default=Decimal("0.00"))
    health_ins_parents = db.Column(db.Numeric(14, 2, asdecimal=True), nullable=False, default=Decimal("0.00"))
    self_or_spouse_senior = db.Column(db.Boolean, nullable=False, default=False)
    parents_senior = db.Column(db.Boolean, nullable=False, default=False)
    preventive_checkup_self_family = db.Column(db.Numeric(14, 2, asdecimal=True), nullable=False, default=Decimal("0.00"))
    preventive_checkup_parents = db.Column(db.Numeric(14, 2, asdecimal=True), nullable=False, default=Decimal("0.00"))
    health_ins_paid_non_cash = db.Column(db.Boolean, nullable=False, default=True)

    # Section 80CCD (NPS)
    nps_employee_80ccd_1 = db.Column(db.Numeric(14, 2, asdecimal=True), nullable=False, default=Decimal("0.00"))
    nps_voluntary_80ccd_1b = db.Column(db.Numeric(14, 2, asdecimal=True), nullable=False, default=Decimal("0.00"))
    nps_employer_80ccd_2 = db.Column(db.Numeric(14, 2, asdecimal=True), nullable=False, default=Decimal("0.00"))
    is_govt_employee = db.Column(db.Boolean, nullable=False, default=False)

    # Section 24(b) & House Property
    hp_property_type = db.Column(db.String(20), nullable=False, default="none")  # none | self_occupied | let_out
    home_loan_interest = db.Column(db.Numeric(14, 2, asdecimal=True), nullable=False, default=Decimal("0.00"))
    home_loan_purpose = db.Column(db.String(30), nullable=False, default="acquisition_construction")
    home_loan_sanction_date = db.Column(db.Date, nullable=True)
    property_completed_within_5y = db.Column(db.Boolean, nullable=False, default=True)
    hp_annual_rent_received = db.Column(db.Numeric(14, 2, asdecimal=True), nullable=False, default=Decimal("0.00"))
    hp_municipal_taxes_paid = db.Column(db.Numeric(14, 2, asdecimal=True), nullable=False, default=Decimal("0.00"))

    # Other Chapter VI-A deductions
    edu_loan_interest_80e = db.Column(db.Numeric(14, 2, asdecimal=True), nullable=False, default=Decimal("0.00"))
    donation_80g_amount = db.Column(db.Numeric(14, 2, asdecimal=True), nullable=False, default=Decimal("0.00"))
    donation_80g_category = db.Column(db.String(30), nullable=False, default="none")
    donation_80g_non_cash = db.Column(db.Boolean, nullable=False, default=True)
    savings_interest_80tta = db.Column(db.Numeric(14, 2, asdecimal=True), nullable=False, default=Decimal("0.00"))
    senior_fd_interest_80ttb = db.Column(db.Numeric(14, 2, asdecimal=True), nullable=False, default=Decimal("0.00"))
    disability_80u_level = db.Column(db.String(20), nullable=False, default="none")  # none | normal | severe
    dependent_disability_80dd_level = db.Column(db.String(20), nullable=False, default="none")

    # Section 10(13A) HRA exemption inputs
    hra_basic_salary = db.Column(db.Numeric(14, 2, asdecimal=True), nullable=False, default=Decimal("0.00"))
    hra_dearness_allowance = db.Column(db.Numeric(14, 2, asdecimal=True), nullable=False, default=Decimal("0.00"))
    hra_received = db.Column(db.Numeric(14, 2, asdecimal=True), nullable=False, default=Decimal("0.00"))
    hra_rent_paid = db.Column(db.Numeric(14, 2, asdecimal=True), nullable=False, default=Decimal("0.00"))
    hra_city_type = db.Column(db.String(20), nullable=False, default="non_metro")  # metro | non_metro

    created_at = db.Column(db.DateTime(timezone=True), default=_utc_now, nullable=False)
    updated_at = db.Column(
        db.DateTime(timezone=True),
        default=_utc_now,
        onupdate=_utc_now,
        nullable=False,
    )

    user = db.relationship(
        "User",
        backref=db.backref("deduction_records", lazy="dynamic", cascade="all, delete-orphan"),
    )

    @property
    def total_80c_entered(self) -> Decimal:
        return (
            _money(self.ppf_80c)
            + _money(self.epf_80c)
            + _money(self.elss_80c)
            + _money(self.lic_80c)
            + _money(self.tuition_fees_80c)
            + _money(self.home_loan_principal_80c)
            + _money(self.other_80c)
        )

    @property
    def total_80d_entered(self) -> Decimal:
        return (
            _money(self.health_ins_self_spouse)
            + _money(self.health_ins_children)
            + _money(self.health_ins_parents)
            + _money(self.preventive_checkup_self_family)
            + _money(self.preventive_checkup_parents)
        )

    @property
    def total_investments_entered(self) -> Decimal:
        """Total entered across investment/expense deduction fields (not capped)."""
        return (
            self.total_80c_entered
            + self.total_80d_entered
            + _money(self.nps_employee_80ccd_1)
            + _money(self.nps_voluntary_80ccd_1b)
            + _money(self.nps_employer_80ccd_2)
            + _money(self.home_loan_interest)
            + _money(self.edu_loan_interest_80e)
            + _money(self.donation_80g_amount)
        )

    def __repr__(self) -> str:
        return f"<DeductionDetails id={self.id} user_id={self.user_id} financial_year={self.financial_year!r}>"
