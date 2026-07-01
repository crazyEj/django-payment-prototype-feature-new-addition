"""
PDF receipt generation using ReportLab.

Generates professionally formatted PDF receipts for verified payments,
including student information, payment details, and a verification stamp.
"""

from io import BytesIO

from django.core.files.base import ContentFile
from reportlab.lib.colors import HexColor
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch, mm
from reportlab.platypus import (
    HRFlowable,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)


def generate_receipt_pdf(receipt):
    """
    Generate a PDF receipt and save it to the Receipt model's pdf_file field.

    Args:
        receipt: Receipt model instance (must have a related payment
                 with student and course).

    Returns:
        bytes: The raw PDF content.
    """
    payment = receipt.payment
    student = payment.student
    course = payment.course

    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=72,
        leftMargin=72,
        topMargin=72,
        bottomMargin=72,
    )

    styles = getSampleStyleSheet()

    # Custom styles
    title_style = ParagraphStyle(
        'ReceiptTitle',
        parent=styles['Title'],
        fontSize=24,
        textColor=HexColor('#1a1a2e'),
        spaceAfter=6,
    )

    subtitle_style = ParagraphStyle(
        'ReceiptSubtitle',
        parent=styles['Normal'],
        fontSize=11,
        textColor=HexColor('#666666'),
        alignment=TA_CENTER,
        spaceAfter=20,
    )

    heading_style = ParagraphStyle(
        'SectionHeading',
        parent=styles['Heading3'],
        fontSize=12,
        textColor=HexColor('#16213e'),
        spaceBefore=16,
        spaceAfter=8,
    )

    normal_style = ParagraphStyle(
        'ReceiptNormal',
        parent=styles['Normal'],
        fontSize=10,
        textColor=HexColor('#333333'),
    )

    verified_style = ParagraphStyle(
        'VerifiedBadge',
        parent=styles['Normal'],
        fontSize=14,
        textColor=HexColor('#27ae60'),
        alignment=TA_CENTER,
        spaceBefore=20,
        spaceAfter=20,
    )

    footer_style = ParagraphStyle(
        'Footer',
        parent=styles['Normal'],
        fontSize=8,
        textColor=HexColor('#999999'),
        alignment=TA_CENTER,
        spaceBefore=30,
    )

    # Build content
    elements = []

    # Header
    elements.append(Paragraph('PAYMENT RECEIPT', title_style))
    elements.append(
        Paragraph('Educational Platform \u2014 Official Receipt', subtitle_style)
    )
    elements.append(
        HRFlowable(width='100%', thickness=2, color=HexColor('#1a1a2e'))
    )
    elements.append(Spacer(1, 12))

    # Receipt info
    elements.append(Paragraph('Receipt Details', heading_style))
    receipt_data = [
        ['Receipt Number:', receipt.receipt_number],
        [
            'Date Issued:',
            receipt.issued_at.strftime('%B %d, %Y at %I:%M %p'),
        ],
        ['Payment Reference:', str(payment.id)[:8].upper()],
        ['Gateway Reference:', payment.gateway_ref or 'N/A'],
    ]
    receipt_table = Table(receipt_data, colWidths=[150, 300])
    receipt_table.setStyle(
        TableStyle(
            [
                ('FONTSIZE', (0, 0), (-1, -1), 10),
                ('TEXTCOLOR', (0, 0), (0, -1), HexColor('#666666')),
                ('TEXTCOLOR', (1, 0), (1, -1), HexColor('#1a1a2e')),
                ('FONTNAME', (0, 0), (0, -1), 'Helvetica'),
                ('FONTNAME', (1, 0), (1, -1), 'Helvetica-Bold'),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
                ('TOPPADDING', (0, 0), (-1, -1), 6),
                ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
                ('ALIGN', (1, 0), (1, -1), 'LEFT'),
            ]
        )
    )
    elements.append(receipt_table)
    elements.append(Spacer(1, 12))

    # Student info
    elements.append(Paragraph('Student Information', heading_style))
    student_data = [
        [
            'Student Name:',
            student.user.get_full_name() or student.user.username,
        ],
        ['Student ID:', student.student_id],
        ['Program:', student.program],
        ['Email:', student.user.email or 'N/A'],
    ]
    student_table = Table(student_data, colWidths=[150, 300])
    student_table.setStyle(
        TableStyle(
            [
                ('FONTSIZE', (0, 0), (-1, -1), 10),
                ('TEXTCOLOR', (0, 0), (0, -1), HexColor('#666666')),
                ('TEXTCOLOR', (1, 0), (1, -1), HexColor('#1a1a2e')),
                ('FONTNAME', (0, 0), (0, -1), 'Helvetica'),
                ('FONTNAME', (1, 0), (1, -1), 'Helvetica-Bold'),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
                ('TOPPADDING', (0, 0), (-1, -1), 6),
                ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
                ('ALIGN', (1, 0), (1, -1), 'LEFT'),
            ]
        )
    )
    elements.append(student_table)
    elements.append(Spacer(1, 12))

    # Payment details
    elements.append(Paragraph('Payment Details', heading_style))
    payment_data = [
        ['Course:', f'{course.code} \u2014 {course.name}'],
        ['Amount:', f'{payment.currency} {payment.amount:,.2f}'],
        ['Payment Method:', payment.gateway_name.title()],
        [
            'Payment Date:',
            payment.created_at.strftime('%B %d, %Y at %I:%M %p'),
        ],
        [
            'Verified At:',
            (
                payment.verified_at.strftime('%B %d, %Y at %I:%M %p')
                if payment.verified_at
                else 'N/A'
            ),
        ],
    ]
    payment_table = Table(payment_data, colWidths=[150, 300])
    payment_table.setStyle(
        TableStyle(
            [
                ('FONTSIZE', (0, 0), (-1, -1), 10),
                ('TEXTCOLOR', (0, 0), (0, -1), HexColor('#666666')),
                ('TEXTCOLOR', (1, 0), (1, -1), HexColor('#1a1a2e')),
                ('FONTNAME', (0, 0), (0, -1), 'Helvetica'),
                ('FONTNAME', (1, 0), (1, -1), 'Helvetica-Bold'),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
                ('TOPPADDING', (0, 0), (-1, -1), 6),
                ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
                ('ALIGN', (1, 0), (1, -1), 'LEFT'),
            ]
        )
    )
    elements.append(payment_table)

    # Verified stamp
    elements.append(Spacer(1, 20))
    elements.append(
        HRFlowable(width='100%', thickness=1, color=HexColor('#e0e0e0'))
    )
    elements.append(Paragraph('\u2713 PAYMENT VERIFIED', verified_style))
    elements.append(
        HRFlowable(width='100%', thickness=1, color=HexColor('#e0e0e0'))
    )

    # Footer
    elements.append(
        Paragraph(
            'This is a system-generated receipt. '
            'For questions, contact the registrar office.',
            footer_style,
        )
    )
    elements.append(
        Paragraph(
            f'Generated on {receipt.issued_at.strftime("%Y-%m-%d %H:%M:%S")}',
            footer_style,
        )
    )

    doc.build(elements)

    # Save PDF to receipt
    pdf_content = buffer.getvalue()
    buffer.close()

    filename = f'receipt_{receipt.receipt_number}.pdf'
    receipt.pdf_file.save(filename, ContentFile(pdf_content), save=True)

    return pdf_content
