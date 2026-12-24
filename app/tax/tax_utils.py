"""Precision rounding, validation, and taxpayer age utilities."""

from datetime import date
from decimal import Decimal, InvalidOperation, ROUND_DOWN, ROUND_HALF_UP

from app.tax.tax_rules import FY_END_DATE

ZERO = Decimal("0.00")
TEN = Decimal("10")


def to_decimal(value: Decimal | int | float | str | None, field_name: str = "amount") -> Decimal:
    """Convert numeric input cleanly into a quantized non-negative Decimal."""
    if value is None or value == "":
        return ZERO
    try:
        dec = Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError) as exc:
        raise ValueError(f"Invalid numeric value for {field_name}.") from exc

    if not dec.is_finite():
        raise ValueError(f"Value for {field_name} must be finite.")
    if dec < Decimal("0"):
        raise ValueError(f"{field_name} cannot be negative.")
    return dec.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def round_money(value: Decimal) -> Decimal:
    """Round intermediate monetary figures to 2 decimal places."""
    return Decimal(value).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def round_to_nearest_10(value: Decimal) -> Decimal:
    """Apply statutory rounding under Sections 288A and 288B.

    Paise are ignored first; then the whole-rupee amount is rounded to the
    nearest multiple of ₹10 (remainder 5 or more rounds up, below 5 rounds down).
    """
    dec = Decimal(value)
    if dec <= Decimal("0"):
        return ZERO

    whole_rupees = dec.to_integral_value(rounding=ROUND_DOWN)
    remainder = whole_rupees % TEN
    if remainder >= Decimal("5"):
        rounded = whole_rupees + (TEN - remainder)
    else:
        rounded = whole_rupees - remainder
    return rounded.quantize(Decimal("0.01"))


def calculate_age_for_fy(date_of_birth: date, fy_end_date: date = FY_END_DATE) -> int:
    """Calculate taxpayer age for tax-slab purposes.

    Follows CBDT Circular No. 28/2016: an individual born on 1 April attains
    their next age on 31 March of the preceding financial year.
    """
    if date_of_birth > fy_end_date:
        raise ValueError("Date of birth cannot be after the end of the financial year.")

    age = fy_end_date.year - date_of_birth.year
    # Adjust if birthday falls strictly after 1 April (i.e., April 2 - Dec 31)
    if (date_of_birth.month, date_of_birth.day) > (fy_end_date.month, fy_end_date.day):
        # Born on 1 April turns age on 31 March per CBDT Circular No. 28/2016
        if not (date_of_birth.month == 4 and date_of_birth.day == 1):
            age -= 1
    return age


def age_category_label(age: int, is_resident: bool) -> str:
    """Return taxpayer slab category label based on age and residency."""
    if not is_resident:
        return "Non-Resident (Below 60 slab applies)"
    if age >= 80:
        return "Super Senior Citizen (80+ years)"
    if age >= 60:
        return "Senior Citizen (60–79 years)"
    return "Individual (Below 60 years)"
