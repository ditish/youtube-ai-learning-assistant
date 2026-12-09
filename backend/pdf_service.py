"""PDF study-note generation, progress tracking and PDF rendering."""
import re
from io import BytesIO
from html import escape
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer




def create_study_notes_pdf(video_id, notes):

    pdf_buffer = BytesIO()

    document = SimpleDocTemplate(
        pdf_buffer,
        pagesize=A4,
        rightMargin=0.65 * inch,
        leftMargin=0.65 * inch,
        topMargin=0.7 * inch,
        bottomMargin=0.7 * inch,
        title="YouTube Video Study Notes"
    )

    styles = getSampleStyleSheet()

    title_style = ParagraphStyle(
        "CustomTitle",
        parent=styles["Title"],
        fontSize=22,
        leading=28,
        alignment=TA_CENTER,
        textColor=colors.HexColor("#1e3a8a"),
        spaceAfter=18
    )

    heading_style = ParagraphStyle(
        "CustomHeading",
        parent=styles["Heading1"],
        fontSize=16,
        leading=21,
        textColor=colors.HexColor("#1e40af"),
        spaceBefore=16,
        spaceAfter=9
    )

    subheading_style = ParagraphStyle(
        "CustomSubheading",
        parent=styles["Heading2"],
        fontSize=12,
        leading=16,
        textColor=colors.HexColor("#334155"),
        spaceBefore=10,
        spaceAfter=5
    )

    body_style = ParagraphStyle(
        "CustomBody",
        parent=styles["BodyText"],
        fontSize=10,
        leading=15,
        spaceAfter=7
    )

    story = []

    story.append(
        Paragraph(
            "YouTube Video Study Notes",
            title_style
        )
    )

    story.append(
        Paragraph(
            f"Video ID: {escape(video_id)}",
            body_style
        )
    )

    story.append(Spacer(1, 15))

    # Convert generated Markdown into PDF elements
    for line in notes.splitlines():

        line = line.strip()

        if not line:
            story.append(Spacer(1, 5))
            continue

        if line.startswith("# "):

            heading = escape(line[2:])

            story.append(
                Paragraph(heading, heading_style)
            )

        elif line.startswith("## "):

            heading = escape(line[3:])

            story.append(
                Paragraph(heading, subheading_style)
            )

        elif line.startswith("- ") or line.startswith("* "):

            content = escape(line[2:])

            story.append(
                Paragraph(
                    f"&bull; {content}",
                    body_style
                )
            )

        elif re.match(r"^\d+[.)]\s+", line):

            content = escape(line)

            story.append(
                Paragraph(content, body_style)
            )

        else:

            content = escape(line)

            story.append(
                Paragraph(content, body_style)
            )

    # Add page numbers
    def add_page_number(canvas, doc):

        canvas.saveState()

        canvas.setFont("Helvetica", 9)

        canvas.setFillColor(
            colors.HexColor("#64748b")
        )

        canvas.drawRightString(
            A4[0] - 0.65 * inch,
            0.4 * inch,
            f"Page {doc.page}"
        )

        canvas.restoreState()

    document.build(
        story,
        onFirstPage=add_page_number,
        onLaterPages=add_page_number
    )

    pdf_buffer.seek(0)

    return pdf_buffer


