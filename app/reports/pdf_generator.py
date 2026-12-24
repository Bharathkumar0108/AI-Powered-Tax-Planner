"""Professional PDF report generator using ReportLab.

Security & reliability:
- Output files use UUID names inside `instance/reports/`.
- Path resolution is strictly verified against the controlled reports directory.
- Uses `Rs.` prefix with Indian digit grouping for universal font compatibility.
- Uses verified deterministic figures only — never AI-generated arithmetic.
"""

import uuid
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from xml.sax.saxutils import escape as xml_escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas
from reportlab.platypus import (
    HRFlowable,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from app.reports.analytics import AnalyticsData
from app.tax import tax_rules

MAX_PDF_BYTES = 10 * 1024 * 1024  # 10 MB safety ceiling

NAVY = colors.HexColor("#0b1f3a")
NAVY_LIGHT = colors.HexColor("#1b3f73")
SKY = colors.HexColor("#0ea5e9")
SKY_SOFT = colors.HexColor("#e0f2fe")
BG_LIGHT = colors.HexColor("#f3f6fa")
BORDER = colors.HexColor("#cbd5e1")
TEXT_DARK = colors.HexColor("#10233d")
TEXT_MUTED = colors.HexColor("#51647d")
WARN_BG = colors.HexColor("#fffbeb")
WARN_BORDER = colors.HexColor("#f59e0b")


def format_inr_pdf(value: Decimal | int | float | None) -> str:
    """Format numeric value with Indian grouping and ASCII 'Rs.' prefix for Helvetica."""
    amount = Decimal(str(value if value is not None else "0")).quantize(Decimal("0.01"))
    sign = "-" if amount < 0 else ""
    int_part, dec_part = f"{abs(amount):.2f}".split(".")
    if len(int_part) > 3:
        last_three = int_part[-3:]
        rest = int_part[:-3]
        groups = []
        while len(rest) > 2:
            groups.insert(0, rest[-2:])
            rest = rest[:-2]
        if rest:
            groups.insert(0, rest)
        int_part = ",".join(groups) + "," + last_three
    return f"{sign}Rs. {int_part}.{dec_part}"


def get_reports_dir(instance_path: str) -> Path:
    """Ensure and return the controlled `instance/reports` directory."""
    reports_dir = (Path(instance_path) / "reports").resolve()
    reports_dir.mkdir(parents=True, exist_ok=True)
    return reports_dir


def resolve_safe_report_path(instance_path: str, filename: str) -> Path:
    """Resolve a report filename safely, blocking any directory traversal."""
    if not filename or "/" in filename or "\\" in filename or ".." in filename:
        raise ValueError("Invalid report filename.")
    reports_dir = get_reports_dir(instance_path)
    target = (reports_dir / filename).resolve()
    if not target.is_relative_to(reports_dir):
        raise ValueError("Attempted access outside reports directory.")
    return target


class _NumberedCanvas(canvas.Canvas):
    """Adds running header (page 2+) and 'Page X of Y' footer with timestamp."""

    def __init__(self, *args, generated_label: str = "", **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states: list[dict] = []
        self._generated_label = generated_label

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        page_count = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self._draw_chrome(page_count)
            super().showPage()
        super().save()

    def _draw_chrome(self, page_count: int):
        width, height = A4
        page_num = self._pageNumber
        self.saveState()

        if page_num > 1:
            self.setStrokeColor(SKY)
            self.setLineWidth(1)
            self.line(16 * mm, height - 13 * mm, width - 16 * mm, height - 13 * mm)
            self.setFont("Helvetica-Bold", 8)
            self.setFillColor(NAVY)
            self.drawString(16 * mm, height - 11 * mm, "Tax Saving Assistant  |  FY 2025-26 (AY 2026-27) Report")

        # Footer
        self.setStrokeColor(BORDER)
        self.setLineWidth(0.6)
        self.line(16 * mm, 13 * mm, width - 16 * mm, 13 * mm)
        self.setFont("Helvetica", 7.5)
        self.setFillColor(TEXT_MUTED)
        self.drawString(16 * mm, 8.5 * mm, f"Generated on {self._generated_label}  |  Educational Estimate Only")
        self.drawRightString(width - 16 * mm, 8.5 * mm, f"Page {page_num} of {page_count}")
        self.restoreState()


def _styled_table(data: list[list], col_widths: list[float], header: bool = True, align_right_cols: tuple[int, ...] = ()) -> Table:
    tbl = Table(data, colWidths=col_widths, repeatRows=1 if header else 0)
    cmds = [
        ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
        ("FONTSIZE", (0, 0), (-1, -1), 8.5),
        ("TEXTCOLOR", (0, 0), (-1, -1), TEXT_DARK),
        ("GRID", (0, 0), (-1, -1), 0.4, BORDER),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]
    if header:
        cmds.extend(
            [
                ("BACKGROUND", (0, 0), (-1, 0), NAVY),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, BG_LIGHT]),
            ]
        )
    else:
        cmds.append(("ROWBACKGROUNDS", (0, 0), (-1, -1), [colors.white, BG_LIGHT]))
    for col in align_right_cols:
        cmds.append(("ALIGN", (col, 0), (col, -1), "RIGHT"))
    tbl.setStyle(TableStyle(cmds))
    return tbl


def generate_tax_pdf(analytics: AnalyticsData, instance_path: str) -> tuple[str, int]:
    """Build a professional multi-section PDF report and return (filename, size_bytes)."""
    filename = f"tax_report_{uuid.uuid4().hex}.pdf"
    output_path = resolve_safe_report_path(instance_path, filename)
    generated_at = datetime.now(timezone.utc)
    generated_label = generated_at.strftime("%d %B %Y, %H:%M UTC")

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "BrandTitle",
        parent=styles["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=19,
        textColor=colors.white,
        spaceAfter=4,
    )
    subtitle_style = ParagraphStyle(
        "BrandSub",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=9.5,
        textColor=colors.HexColor("#dbeafe"),
    )
    h2_style = ParagraphStyle(
        "SectionH2",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=11.5,
        textColor=NAVY,
        spaceBefore=12,
        spaceAfter=5,
    )
    body_style = ParagraphStyle(
        "BodyDark",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=8.8,
        leading=13,
        textColor=TEXT_DARK,
        spaceAfter=4,
    )
    small_style = ParagraphStyle(
        "SmallMuted",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=7.8,
        leading=11,
        textColor=TEXT_MUTED,
        spaceAfter=3,
    )

    doc = SimpleDocTemplate(
        str(output_path),
        pagesize=A4,
        leftMargin=16 * mm,
        rightMargin=16 * mm,
        topMargin=16 * mm,
        bottomMargin=18 * mm,
        title=f"Tax Saving Assistant Report - {analytics.comparison.financial_year}",
        author="Tax Saving Assistant",
    )
    usable_width = A4[0] - 32 * mm
    story = []

    comp = analytics.comparison
    inc = analytics.income_record
    old_r = comp.old_regime
    new_r = comp.new_regime

    # 1-3. Branded Header Banner, Report Title, FY/AY
    banner_table = Table(
        [
            [
                Paragraph("TAX SAVING ASSISTANT", title_style),
            ],
            [
                Paragraph(
                    f"AI-Powered Tax Planning &amp; Optimisation System  |  "
                    f"Income Tax Summary Report  |  {comp.financial_year} ({comp.assessment_year})",
                    subtitle_style,
                ),
            ],
        ],
        colWidths=[usable_width],
    )
    banner_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), NAVY),
                ("LINEBELOW", (0, -1), (-1, -1), 3, SKY),
                ("TOPPADDING", (0, 0), (-1, 0), 14),
                ("BOTTOMPADDING", (0, -1), (-1, -1), 12),
                ("LEFTPADDING", (0, 0), (-1, -1), 14),
                ("RIGHTPADDING", (0, 0), (-1, -1), 14),
            ]
        )
    )
    story.append(banner_table)
    story.append(Spacer(1, 6 * mm))
    story.append(Paragraph(f"<b>Generated on:</b> {generated_label}  |  <b>Completeness:</b> {'Complete' if comp.is_complete else 'Preliminary (Unsupported Categories Present)'}", small_style))

    # 4. Taxpayer Summary
    story.append(Paragraph("1. Taxpayer Summary", h2_style))
    taxpayer_rows = [
        ["Taxpayer Name", inc.full_name, "Financial Year", comp.financial_year],
        ["Date of Birth", inc.date_of_birth.strftime("%d %B %Y"), "Assessment Year", comp.assessment_year],
        ["Age Category", comp.age_category, "Residential Status", comp.residential_status],
        ["Employment Type", comp.employment_type, "Taxpayer Type", "Individual"],
    ]
    tp_tbl = _styled_table(
        taxpayer_rows,
        [usable_width * 0.21, usable_width * 0.29, usable_width * 0.21, usable_width * 0.29],
        header=False,
    )
    tp_tbl.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
                ("TEXTCOLOR", (0, 0), (0, -1), NAVY),
                ("TEXTCOLOR", (2, 0), (2, -1), NAVY),
            ]
        )
    )
    story.append(tp_tbl)

    # 5. Income Breakdown
    story.append(Paragraph("2. Income Breakdown (Entered Components)", h2_style))
    inc_rows = [
        ["Income Component", "Category / Treatment", "Amount"],
        ["Annual Basic Salary", "Salary (Ordinary)", format_inr_pdf(inc.basic_salary)],
        ["Dearness Allowance (DA)", "Salary (Ordinary)", format_inr_pdf(inc.dearness_allowance)],
        ["House Rent Allowance (HRA)", "Salary (10(13A) in Old Regime)", format_inr_pdf(inc.hra)],
        ["Special Allowance", "Salary (Ordinary)", format_inr_pdf(inc.special_allowance)],
        ["Other Allowances", "Salary (Ordinary)", format_inr_pdf(inc.other_allowances)],
        ["Annual Bonus", "Salary (Ordinary)", format_inr_pdf(inc.annual_bonus)],
        ["Other Taxable Salary", "Salary (Ordinary)", format_inr_pdf(inc.other_taxable_salary)],
        ["Savings Account Interest", "Other Income (Ordinary)", format_inr_pdf(inc.savings_interest)],
        ["Fixed Deposit Interest", "Other Income (Ordinary)", format_inr_pdf(inc.fd_interest)],
        ["Dividend Income", "Other Income (Ordinary)", format_inr_pdf(inc.dividend_income)],
        ["Other Miscellaneous Income", "Other Income (Ordinary)", format_inr_pdf(inc.other_income)],
        ["Rental Income", "House Property (24(a)/24(b))", format_inr_pdf(inc.rental_income)],
        ["Capital Gains", "Separate Special-Rate Category", format_inr_pdf(inc.capital_gains)],
    ]
    story.append(_styled_table(inc_rows, [usable_width * 0.42, usable_width * 0.34, usable_width * 0.24], align_right_cols=(2,)))

    # 6-12. Old vs New Tax Comparison (covering Standard Ded, Deductions, Taxable Income, Rebate, MR, Surcharge, Cess, Final)
    story.append(Paragraph("3. Old Regime vs New Regime Tax Calculation", h2_style))
    comp_rows = [
        ["Calculation Line Item", "Old Tax Regime", "New Tax Regime (115BAC)"],
        ["Supported Gross Income", format_inr_pdf(old_r.gross_income), format_inr_pdf(new_r.gross_income)],
        ["HRA Exemption (Sec. 10(13A))", format_inr_pdf(old_r.hra_exemption), format_inr_pdf(new_r.hra_exemption)],
        ["Standard Deduction (Sec. 16(ia))", format_inr_pdf(old_r.standard_deduction), format_inr_pdf(new_r.standard_deduction)],
        ["Other Eligible Deductions & HP Loss", format_inr_pdf(old_r.other_deductions), format_inr_pdf(new_r.other_deductions)],
        ["Taxable Income (Sec. 288A Rounded)", format_inr_pdf(old_r.taxable_income), format_inr_pdf(new_r.taxable_income)],
        ["Tax Before Rebate (Slab Tax)", format_inr_pdf(old_r.tax_before_rebate), format_inr_pdf(new_r.tax_before_rebate)],
        ["Section 87A Rebate", format_inr_pdf(old_r.rebate_87a), format_inr_pdf(new_r.rebate_87a)],
        ["Marginal Relief (87A / Surcharge)", format_inr_pdf(old_r.total_marginal_relief), format_inr_pdf(new_r.total_marginal_relief)],
        ["Surcharge (Before Relief)", format_inr_pdf(old_r.surcharge_before_relief), format_inr_pdf(new_r.surcharge_before_relief)],
        ["Health & Education Cess (4%)", format_inr_pdf(old_r.health_education_cess), format_inr_pdf(new_r.health_education_cess)],
        ["Final Estimated Tax (Sec. 288B)", format_inr_pdf(old_r.final_tax), format_inr_pdf(new_r.final_tax)],
    ]
    comp_tbl = _styled_table(
        comp_rows,
        [usable_width * 0.46, usable_width * 0.27, usable_width * 0.27],
        align_right_cols=(1, 2),
    )
    comp_tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, -1), (-1, -1), SKY_SOFT),
                ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
                ("TEXTCOLOR", (0, -1), (-1, -1), NAVY),
            ]
        )
    )
    story.append(comp_tbl)
    story.append(Spacer(1, 3 * mm))
    story.append(
        Paragraph(
            f"<b>Comparison Summary:</b> {xml_escape(analytics.regime_explanation.replace('₹', 'Rs. '))}",
            body_style,
        )
    )

    # Eligible Deductions Detail
    story.append(Paragraph("4. Eligible Deduction Breakdown", h2_style))
    if analytics.deduction_rows:
        ded_rows = [["Section / Exemption", "Entered", "Eligible (Old)", "Eligible (New)", "Remaining (Old)"]]
        for r in analytics.deduction_rows:
            rem_str = format_inr_pdf(r.remaining_old) if r.remaining_old is not None else "-"
            ded_rows.append(
                [
                    r.section,
                    format_inr_pdf(r.entered),
                    format_inr_pdf(r.eligible_old),
                    format_inr_pdf(r.eligible_new),
                    rem_str,
                ]
            )
        story.append(
            _styled_table(
                ded_rows,
                [usable_width * 0.36, usable_width * 0.16, usable_width * 0.16, usable_width * 0.16, usable_width * 0.16],
                align_right_cols=(1, 2, 3, 4),
            )
        )
    else:
        story.append(Paragraph("No Chapter VI-A deduction entries saved yet; only standard deduction applied where eligible.", body_style))

    # 13. Tax-Saving Opportunities
    story.append(Paragraph("5. Tax-Saving Opportunities (Deterministic Scenarios)", h2_style))
    if analytics.optimisation.scenarios:
        opt_rows = [["Section", "Regime", "Additional Amount", "Projected Tax", "Est. Reduction"]]
        for s in analytics.optimisation.scenarios:
            opt_rows.append(
                [
                    s.section,
                    s.regime.upper(),
                    format_inr_pdf(s.additional_amount),
                    format_inr_pdf(s.projected_tax),
                    format_inr_pdf(s.estimated_tax_reduction),
                ]
            )
        story.append(
            _styled_table(
                opt_rows,
                [usable_width * 0.28, usable_width * 0.14, usable_width * 0.20, usable_width * 0.19, usable_width * 0.19],
                align_right_cols=(2, 3, 4),
            )
        )
        story.append(Spacer(1, 2 * mm))
        story.append(Paragraph("<i>Note: Potential reductions above are simulated scenarios only — evaluate liquidity, lock-in period, and risk before making any new investment.</i>", small_style))
    else:
        story.append(Paragraph("No additional unused simulated deduction capacity identified based on current entries.", body_style))

    # 14 & 15. Assumptions, Unsupported Categories & Limitations
    story.append(Paragraph("6. Assumptions, Unsupported Categories &amp; Limitations", h2_style))
    assumptions = [
        f"Tax rules applied: Union Budget 2025-26 / Finance Act, 2025 for {comp.financial_year} ({comp.assessment_year}).",
        "Rounding follows Sections 288A (total income) and 288B (final tax payable) to the nearest multiple of Rs. 10.",
        "All figures are computed deterministically in Python using Decimal precision (no AI arithmetic).",
        "Section 80G donations assume verified eligible institutions; employer PF/superannuation pooling is not subtracted from the Rs. 7,50,000 cap.",
    ]
    for item in assumptions:
        story.append(Paragraph(f"&bull; {item}", body_style))

    if comp.warnings:
        warn_text = "<br/>".join(f"&bull; {xml_escape(w.replace('₹', 'Rs. '))}" for w in comp.warnings)
        warn_box = Table([[Paragraph(f"<b>Warnings / Unsupported Items:</b><br/>{warn_text}", body_style)]], colWidths=[usable_width])
        warn_box.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), WARN_BG),
                    ("BOX", (0, 0), (-1, -1), 1, WARN_BORDER),
                    ("TOPPADDING", (0, 0), (-1, -1), 7),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
                    ("LEFTPADDING", (0, 0), (-1, -1), 9),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 9),
                ]
            )
        )
        story.append(Spacer(1, 2 * mm))
        story.append(warn_box)

    # 16. Important Disclaimer & Official Sources
    story.append(Spacer(1, 5 * mm))
    story.append(HRFlowable(width="100%", thickness=0.6, color=BORDER))
    story.append(Spacer(1, 2 * mm))
    story.append(
        Paragraph(
            "<b>Disclaimer:</b> This report is generated strictly for educational and personal tax-planning purposes. "
            "It does not constitute formal tax, legal, or financial advice, nor is it a filed Income Tax Return. "
            "Please verify all figures and eligibility conditions with a qualified Chartered Accountant or tax professional before filing. "
            f"Official sources: {tax_rules.OFFICIAL_SOURCES['Income Tax Department']} | {tax_rules.OFFICIAL_SOURCES['Union Budget 2025-26']}",
            small_style,
        )
    )

    doc.build(
        story,
        canvasmaker=lambda *args, **kwargs: _NumberedCanvas(*args, generated_label=generated_label, **kwargs),
    )

    size_bytes = output_path.stat().st_size
    if size_bytes > MAX_PDF_BYTES:
        output_path.unlink(missing_ok=True)
        raise ValueError("Generated PDF exceeded maximum permitted file size.")

    return filename, size_bytes
