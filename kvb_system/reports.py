"""
reports.py
----------
Generates PDF and Excel reports for:
  - a single application (decision letter style PDF)
  - the full/filtered applications list (Excel export, PDF summary)
"""
import io
from datetime import datetime
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.units import cm
from reportlab.platypus import (
    SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle


def applications_to_excel(applications) -> io.BytesIO:
    wb = Workbook()
    ws = wb.active
    ws.title = "Applications"

    headers = [
        "Reference No", "Full Name", "ID/Passport", "Gender", "Phone", "Email",
        "KCSE Year", "Category", "Qualification Level", "Institution",
        "Institution Approved", "Rule Eligible", "ML Prediction",
        "ML Confidence", "Status", "Submitted At",
    ]
    ws.append(headers)
    header_fill = PatternFill(start_color="1F4E5F", end_color="1F4E5F", fill_type="solid")
    for cell in ws[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = header_fill
        cell.alignment = Alignment(horizontal="center")

    for a in applications:
        ws.append([
            a.reference_no, a.full_name, a.id_passport_number, a.gender,
            a.phone_no, a.email, a.kcse_year, a.category, a.qualification_level,
            a.institution_name, "Yes" if a.institution_approved else "No",
            "Eligible" if a.rule_eligible else "Not Eligible",
            a.ml_prediction or "N/A",
            a.ml_confidence if a.ml_confidence is not None else "",
            a.status,
            a.submitted_at.strftime("%Y-%m-%d %H:%M") if a.submitted_at else "",
        ])

    for col_cells in ws.columns:
        length = max(len(str(c.value)) if c.value else 0 for c in col_cells)
        ws.column_dimensions[col_cells[0].column_letter].width = min(max(length + 2, 10), 40)

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf


def application_decision_pdf(application) -> io.BytesIO:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, topMargin=2 * cm, bottomMargin=2 * cm)
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("Title2", parent=styles["Heading1"], textColor=colors.HexColor("#1F4E5F"))
    elements = []

    elements.append(Paragraph("Kenya Veterinary Board (KVB)", title_style))
    elements.append(Paragraph("Indexing &amp; Eligibility Application Report", styles["Heading2"]))
    elements.append(Spacer(1, 12))
    elements.append(Paragraph(f"Generated: {datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')}", styles["Normal"]))
    elements.append(Spacer(1, 16))

    data = [
        ["Reference No", application.reference_no],
        ["Full Name", application.full_name],
        ["ID/Passport No", application.id_passport_number],
        ["Gender", application.gender or "-"],
        ["Phone", application.phone_no or "-"],
        ["Email", application.email or "-"],
        ["KCSE Year", str(application.kcse_year or "-")],
        ["Category", application.category or "-"],
        ["Qualification Level", application.qualification_level or "-"],
        ["Institution", application.institution_name or "-"],
        ["Institution Approved", "Yes" if application.institution_approved else "No"],
        ["Rule-Based Verdict", "Eligible" if application.rule_eligible else "Not Eligible"],
        ["FFNN Prediction", application.ml_prediction or "N/A"],
        ["FFNN Confidence", f"{application.ml_confidence:.1%}" if application.ml_confidence else "N/A"],
        ["Final Status", application.status],
    ]
    table = Table(data, colWidths=[6 * cm, 9 * cm])
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#EAF1F4")),
        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    elements.append(table)
    elements.append(Spacer(1, 16))

    if application.rule_reasons:
        elements.append(Paragraph("Notes / Reasons:", styles["Heading3"]))
        import json
        try:
            reasons = json.loads(application.rule_reasons)
        except Exception:
            reasons = [application.rule_reasons]
        for r in reasons:
            elements.append(Paragraph(f"&bull; {r}", styles["Normal"]))

    doc.build(elements)
    buf.seek(0)
    return buf
