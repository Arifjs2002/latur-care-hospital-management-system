"""
pdf_generator.py
----------------
Professional PDF output with ReportLab:
  * generate_invoice_pdf() - branded patient invoice (A4 portrait)
  * generate_report_pdf()  - any report from models/reports.py (A4 landscape)

Every page carries an "ACADEMIC DEMONSTRATION" watermark and footer, as
Latur Care is a fictional academic project. The bundled DejaVu Sans font is
used so the Indian Rupee symbol (₹) prints correctly on every computer.
"""

import os
from datetime import datetime
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    Image, KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle,
)

import config
from utils.formatters import calculate_age, format_date, format_inr

NAVY = colors.HexColor(config.NAVY)
TEAL = colors.HexColor(config.TEAL)
BLUE = colors.HexColor(config.BLUE)
LIGHT = colors.HexColor(config.LIGHT_BG)
BORDER = colors.HexColor(config.SLATE_200)
MUTED = colors.HexColor(config.SLATE_500)

FONT, FONT_BOLD = "Helvetica", "Helvetica-Bold"


def _register_fonts():
    global FONT, FONT_BOLD
    regular = os.path.join(config.FONTS_DIR, "DejaVuSans.ttf")
    bold = os.path.join(config.FONTS_DIR, "DejaVuSans-Bold.ttf")
    if os.path.exists(regular) and os.path.exists(bold):
        try:
            pdfmetrics.registerFont(TTFont("LCSans", regular))
            pdfmetrics.registerFont(TTFont("LCSans-Bold", bold))
            FONT, FONT_BOLD = "LCSans", "LCSans-Bold"
        except Exception:  # fall back to Helvetica (₹ shown as Rs.)
            pass


_register_fonts()


def e(value):
    """Escape user-entered text so characters like & or < cannot break the PDF markup."""
    return escape("" if value is None else str(value))


def money(amount):
    text = format_inr(amount)
    return text if FONT == "LCSans" else text.replace("₹", "Rs. ")


def styles():
    return {
        "body": ParagraphStyle("body", fontName=FONT, fontSize=9, leading=12, textColor=NAVY),
        "small": ParagraphStyle("small", fontName=FONT, fontSize=7.5, leading=10, textColor=MUTED),
        "label": ParagraphStyle("label", fontName=FONT_BOLD, fontSize=7.5, leading=10, textColor=MUTED),
        "h1": ParagraphStyle("h1", fontName=FONT_BOLD, fontSize=18, leading=22, textColor=NAVY),
        "h2": ParagraphStyle("h2", fontName=FONT_BOLD, fontSize=11, leading=14, textColor=NAVY),
        "right": ParagraphStyle("right", fontName=FONT, fontSize=9, leading=12, textColor=NAVY,
                                alignment=TA_RIGHT),
        "cell": ParagraphStyle("cell", fontName=FONT, fontSize=7.5, leading=9.5, textColor=NAVY),
    }


def _logo(width_mm=58):
    if not os.path.exists(config.LOGO_FULL):
        return Paragraph(config.APP_NAME, styles()["h1"])
    from PIL import Image as PILImage
    with PILImage.open(config.LOGO_FULL) as img:
        ratio = img.height / img.width
    return Image(config.LOGO_FULL, width=width_mm * mm, height=width_mm * mm * ratio)


def _page_decorations(canvas, doc):
    """Watermark + footer drawn on every page."""
    canvas.saveState()
    page_w, page_h = doc.pagesize
    canvas.setFont(FONT_BOLD, 54)
    canvas.setFillColor(colors.Color(0.05, 0.58, 0.53, alpha=0.06))
    canvas.translate(page_w / 2, page_h / 2)
    canvas.rotate(35)
    canvas.drawCentredString(0, 0, "ACADEMIC DEMO")
    canvas.restoreState()

    canvas.saveState()
    canvas.setStrokeColor(BORDER)
    canvas.line(15 * mm, 14 * mm, page_w - 15 * mm, 14 * mm)
    canvas.setFont(FONT, 7)
    canvas.setFillColor(MUTED)
    canvas.drawString(15 * mm, 9.5 * mm,
                      f"{config.APP_NAME} v{config.APP_VERSION}  |  Academic demonstration document "
                      "- fictional data, not a valid medical or tax record")
    canvas.drawRightString(page_w - 15 * mm, 9.5 * mm, f"Page {doc.page}")
    canvas.restoreState()


# ----------------------------------------------------------------------
# Amount in words (Indian numbering: thousand, lakh, crore)
# ----------------------------------------------------------------------
_ONES = ["", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine", "Ten",
         "Eleven", "Twelve", "Thirteen", "Fourteen", "Fifteen", "Sixteen", "Seventeen",
         "Eighteen", "Nineteen"]
_TENS = ["", "", "Twenty", "Thirty", "Forty", "Fifty", "Sixty", "Seventy", "Eighty", "Ninety"]


def _two_digits(n):
    return _ONES[n] if n < 20 else (_TENS[n // 10] + (" " + _ONES[n % 10] if n % 10 else ""))


def _three_digits(n):
    hundreds, rest = divmod(n, 100)
    parts = []
    if hundreds:
        parts.append(_ONES[hundreds] + " Hundred")
    if rest:
        parts.append(_two_digits(rest))
    return " ".join(parts)


def amount_in_words(amount):
    amount = round(float(amount), 2)
    rupees, paise = int(amount), int(round((amount - int(amount)) * 100))
    if rupees == 0:
        words = "Zero"
    else:
        parts = []
        crore, rupees = divmod(rupees, 10_000_000)
        lakh, rupees = divmod(rupees, 100_000)
        thousand, rupees = divmod(rupees, 1000)
        if crore:
            parts.append(_three_digits(crore) + " Crore")
        if lakh:
            parts.append(_two_digits(lakh) + " Lakh")
        if thousand:
            parts.append(_two_digits(thousand) + " Thousand")
        if rupees:
            parts.append(_three_digits(rupees))
        words = " ".join(parts)
    text = f"Rupees {words}"
    if paise:
        text += f" and {_two_digits(paise)} Paise"
    return text + " Only"


# ----------------------------------------------------------------------
# Invoice
# ----------------------------------------------------------------------
def generate_invoice_pdf(bill, items, profile, output_dir=None):
    """bill: joined invoice row (Bill.get_by_id); items: Bill.get_items();
    profile: Settings.get_profile(). Returns the PDF file path."""
    output_dir = output_dir or config.INVOICES_DIR
    os.makedirs(output_dir, exist_ok=True)
    path = os.path.join(output_dir, f"{bill['invoice_no']}.pdf")
    s = styles()
    doc = SimpleDocTemplate(path, pagesize=A4, leftMargin=15 * mm, rightMargin=15 * mm,
                            topMargin=14 * mm, bottomMargin=20 * mm,
                            title=f"Invoice {bill['invoice_no']}", author=config.APP_NAME)
    story = []

    # Header -------------------------------------------------------------
    hospital = Paragraph(
        f"<font name='{FONT_BOLD}' size='10'>{e(profile['hospital_name'])}</font><br/>"
        f"{e(profile['hospital_address'])}<br/>Phone: {e(profile['hospital_phone'])}  |  "
        f"{e(profile['hospital_email'])}<br/>Reg. No.: {e(profile['registration_no'])}", s["small"])
    status_color = "#16A34A" if bill["payment_status"] == "Paid" else "#DC2626"
    title = Paragraph(
        f"<font name='{FONT_BOLD}' size='20' color='{config.NAVY}'>INVOICE</font><br/>"
        f"<font size='9'>{bill['invoice_no']}</font><br/>"
        f"<font size='9'>Date: {format_date(bill['invoice_date'])}</font><br/>"
        f"<font name='{FONT_BOLD}' size='10' color='{status_color}'>"
        f"{bill['payment_status'].upper()}</font>", s["right"])
    header = Table([[[_logo(), Spacer(1, 3 * mm), hospital], title]], colWidths=[110 * mm, 70 * mm])
    header.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP")]))
    story += [header, Spacer(1, 4 * mm)]

    band = Table([[""]], colWidths=[180 * mm], rowHeights=[1.2 * mm])
    band.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), TEAL)]))
    story += [band, Spacer(1, 5 * mm)]

    # Patient / doctor blocks ----------------------------------------------
    age = calculate_age(bill["date_of_birth"]) if bill["date_of_birth"] else "-"
    patient_block = Paragraph(
        f"<font name='{FONT_BOLD}' color='{config.SLATE_500}' size='7.5'>BILLED TO</font><br/>"
        f"<font name='{FONT_BOLD}' size='10.5'>{e(bill['patient_name'])}</font><br/>"
        f"Patient ID: {bill['patient_id']}<br/>Age / Gender: {age} yrs / {bill['gender']}<br/>"
        f"Mobile: {bill['patient_mobile']}<br/>{e(bill['patient_address'])}", s["body"])
    doctor_block = Paragraph(
        f"<font name='{FONT_BOLD}' color='{config.SLATE_500}' size='7.5'>CONSULTING DOCTOR</font><br/>"
        f"<font name='{FONT_BOLD}' size='10.5'>{e(bill['doctor_name'] or '-')}</font><br/>"
        f"{e(bill['specialization'])}<br/>{e(bill['qualification'])}<br/>"
        f"Appointment: {bill['appointment_id'] or 'Walk-in'}<br/>"
        f"Payment method: {bill['payment_method'] or '-'}", s["body"])
    info = Table([[patient_block, doctor_block]], colWidths=[90 * mm, 90 * mm])
    info.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), LIGHT), ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("BOX", (0, 0), (-1, -1), 0.5, BORDER), ("LINEAFTER", (0, 0), (0, 0), 0.5, BORDER),
        ("LEFTPADDING", (0, 0), (-1, -1), 8), ("TOPPADDING", (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
    ]))
    story += [info, Spacer(1, 6 * mm)]

    # Line items -------------------------------------------------------------
    rows = [["#", "Description", "Qty", "Rate", "Amount"]]
    number = 1
    if bill["consultation_charges"]:
        rows.append([number, Paragraph(f"Consultation charges - {e(bill['doctor_name'])}", s["body"]),
                     1, money(bill["consultation_charges"]), money(bill["consultation_charges"])])
        number += 1
    for item in items:
        rows.append([number, Paragraph(e(item["description"]), s["body"]), item["quantity"],
                     money(item["unit_price"]), money(item["line_total"])])
        number += 1
    if bill["service_charges"]:
        rows.append([number, Paragraph(f"Additional services - {e(bill['service_description'])}",
                                       s["body"]), 1, money(bill["service_charges"]),
                     money(bill["service_charges"])])
    table = Table(rows, colWidths=[10 * mm, 98 * mm, 14 * mm, 28 * mm, 30 * mm], repeatRows=1)
    table.setStyle(TableStyle([
        ("FONT", (0, 0), (-1, 0), FONT_BOLD, 8.5), ("FONT", (0, 1), (-1, -1), FONT, 9),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white), ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("ALIGN", (2, 0), (-1, -1), "RIGHT"), ("ALIGN", (0, 0), (0, -1), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT]),
        ("LINEBELOW", (0, 1), (-1, -1), 0.4, BORDER),
        ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    story += [table, Spacer(1, 4 * mm)]

    # Totals -----------------------------------------------------------------
    totals = [
        ["Consultation", money(bill["consultation_charges"])],
        ["Medicines", money(bill["medicine_charges"])],
        ["Additional services", money(bill["service_charges"])],
        ["Subtotal", money(bill["subtotal"])],
        ["Discount", "- " + money(bill["discount"])],
        ["TOTAL", money(bill["total_amount"])],
    ]
    totals_table = Table(totals, colWidths=[40 * mm, 34 * mm])
    totals_table.setStyle(TableStyle([
        ("FONT", (0, 0), (-1, -1), FONT, 9), ("ALIGN", (1, 0), (1, -1), "RIGHT"),
        ("TEXTCOLOR", (0, 0), (0, -2), MUTED), ("LINEABOVE", (0, 3), (-1, 3), 0.5, BORDER),
        ("FONT", (0, -1), (-1, -1), FONT_BOLD, 11), ("TEXTCOLOR", (0, -1), (-1, -1), colors.white),
        ("BACKGROUND", (0, -1), (-1, -1), TEAL), ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4), ("TOPPADDING", (0, -1), (-1, -1), 7),
        ("BOTTOMPADDING", (0, -1), (-1, -1), 7),
    ]))
    words = Paragraph(
        f"<font name='{FONT_BOLD}' color='{config.SLATE_500}' size='7.5'>AMOUNT IN WORDS</font><br/>"
        f"{amount_in_words(bill['total_amount'])}"
        + (f"<br/><br/><font name='{FONT_BOLD}' color='{config.SLATE_500}' size='7.5'>NOTES</font><br/>"
           f"{e(bill['notes'])}" if bill["notes"] else ""), s["body"])
    bottom = Table([[words, totals_table]], colWidths=[104 * mm, 76 * mm])
    bottom.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP")]))
    story += [KeepTogether([bottom]), Spacer(1, 12 * mm)]

    story.append(Paragraph(
        "This is a computer-generated invoice from <b>Latur Care</b>, a fictional academic "
        "hospital management project. It is produced for demonstration purposes only and is not a "
        "valid medical bill, tax invoice or receipt. "
        f"Generated on {datetime.now().strftime('%d %b %Y, %I:%M %p')}.", s["small"]))

    doc.build(story, onFirstPage=_page_decorations, onLaterPages=_page_decorations)
    return path


# ----------------------------------------------------------------------
# Reports
# ----------------------------------------------------------------------
def generate_report_pdf(result, path, profile=None):
    """result: models.reports.ReportResult"""
    from utils.charts import chart_png_bytes

    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    s = styles()
    page = landscape(A4)
    doc = SimpleDocTemplate(path, pagesize=page, leftMargin=15 * mm, rightMargin=15 * mm,
                            topMargin=12 * mm, bottomMargin=20 * mm, title=result.title,
                            author=config.APP_NAME)
    usable = page[0] - 30 * mm
    story = []

    heading = Paragraph(
        f"<font name='{FONT_BOLD}' size='16'>{result.title}</font><br/>"
        f"<font size='8.5' color='{config.SLATE_500}'>Period: {result.period}<br/>"
        f"Generated: {datetime.now().strftime('%d %b %Y, %I:%M %p')}"
        + (f"<br/>{e(profile['hospital_name'])}" if profile else "") + "</font>", s["right"])
    header = Table([[_logo(52), heading]], colWidths=[usable * 0.45, usable * 0.55])
    header.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE")]))
    band = Table([[""]], colWidths=[usable], rowHeights=[1.2 * mm])
    band.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), TEAL)]))
    story += [header, Spacer(1, 2 * mm), band, Spacer(1, 4 * mm)]

    if result.summary:
        cells = [Paragraph(f"<font name='{FONT_BOLD}' color='{config.SLATE_500}' size='7.5'>"
                           f"{e(label.upper())}</font><br/><font name='{FONT_BOLD}' size='13'>{e(value)}</font>",
                           s["body"]) for label, value in result.summary]
        summary = Table([cells], colWidths=[usable / len(cells)] * len(cells))
        summary.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), LIGHT), ("BOX", (0, 0), (-1, -1), 0.5, BORDER),
            ("LINEAFTER", (0, 0), (-2, -1), 0.5, BORDER), ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
        ]))
        story += [summary, Spacer(1, 4 * mm)]

    if result.chart and result.chart.get("values"):
        story += [Image(chart_png_bytes(result.chart, 10, 2.8), width=usable * 0.8,
                        height=usable * 0.8 * 2.8 / 10), Spacer(1, 4 * mm)]

    if not result.rows:
        story.append(Paragraph("No records found for the selected period.", s["body"]))
    else:
        display = result.display_rows()
        # Column widths proportional to the longest text in each column
        lengths = []
        for index, column in enumerate(result.columns):
            longest = max([len(column)] + [len(str(r[index])) for r in display[:200]])
            lengths.append(min(max(longest, 5), 34))
        total = sum(lengths)
        widths = [usable * n / total for n in lengths]
        data = [result.columns] + [[Paragraph(e(v), s["cell"]) for v in row] for row in display]
        table = Table(data, colWidths=widths, repeatRows=1)
        table.setStyle(TableStyle([
            ("FONT", (0, 0), (-1, 0), FONT_BOLD, 7.5), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("BACKGROUND", (0, 0), (-1, 0), NAVY), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT]),
            ("LINEBELOW", (0, 1), (-1, -1), 0.3, BORDER),
            ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ]))
        story += [table, Spacer(1, 3 * mm),
                  Paragraph(f"Total records: {len(result.rows)}", s["small"])]

    doc.build(story, onFirstPage=_page_decorations, onLaterPages=_page_decorations)
    return path
