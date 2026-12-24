"""Database model for generated PDF tax report metadata and history."""

from datetime import datetime, timezone
from decimal import Decimal

from app.models import db


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class TaxReport(db.Model):
    """Metadata record pointing to a private generated PDF in instance/reports/."""

    __tablename__ = "tax_reports"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    financial_year = db.Column(db.String(20), nullable=False)
    assessment_year = db.Column(db.String(20), nullable=False)
    title = db.Column(db.String(160), nullable=False)
    filename = db.Column(db.String(120), unique=True, nullable=False)
    file_size_bytes = db.Column(db.Integer, nullable=False, default=0)

    old_regime_tax = db.Column(db.Numeric(14, 2, asdecimal=True), nullable=False, default=Decimal("0.00"))
    new_regime_tax = db.Column(db.Numeric(14, 2, asdecimal=True), nullable=False, default=Decimal("0.00"))
    lower_tax_regime = db.Column(db.String(20), nullable=False, default="equal")
    is_complete = db.Column(db.Boolean, nullable=False, default=True)

    created_at = db.Column(db.DateTime(timezone=True), default=_utc_now, nullable=False)

    user = db.relationship(
        "User",
        backref=db.backref("tax_reports", lazy="dynamic", cascade="all, delete-orphan"),
    )

    @property
    def file_size_kb(self) -> float:
        return round(self.file_size_bytes / 1024, 1)

    def __repr__(self) -> str:
        return f"<TaxReport id={self.id} user_id={self.user_id} fy={self.financial_year!r}>"
