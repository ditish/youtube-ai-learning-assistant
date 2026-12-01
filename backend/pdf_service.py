"""PDF study-note generation, progress tracking and PDF rendering."""
import re
import time
from io import BytesIO
from html import escape
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
from state import pdf_progress

def generate_study_notes(chunks, llm, video_id=None):
    """
    Generate structured study notes from the complete
    timestamped YouTube transcript.
    """

    chunk_notes = []
    start_time = time.time()
    total_batches = len(chunks)

    if video_id:
        update_pdf_progress(
            video_id,
            5,
            "Starting Ollama fallback",
            "Ollama",
            0,
            total_batches,
            start_time
        )

    # STEP 1: Process transcript chunks individually
    for index, chunk in enumerate(chunks):

        transcript_text = chunk.page_content

        prompt = f"""
You are an expert study-notes creator.

Analyze this part of a YouTube video transcript.

TRANSCRIPT:
{transcript_text}

TASK:
Extract the important information from this transcript section.

RULES:
1. Include important concepts and explanations.
2. Preserve examples given by the speaker.
3. Include important definitions.
4. Preserve timestamps when available.
5. Do not add information that is not in the transcript.
6. Avoid unnecessary repetition.
7. Keep the notes concise but informative.

Return only the notes for this section.
"""

        response = llm.invoke(prompt).content

        chunk_notes.append(
            f"SECTION {index + 1}:\n{response}"
        )

        if video_id:
            completed_batches = index + 1

            progress = 10 + int(
                (completed_batches / total_batches) * 75
            )

            update_pdf_progress(
                video_id,
                progress,
                f"Generating notes with Ollama "
                f"({completed_batches}/{total_batches})",
                "Ollama",
                completed_batches,
                total_batches,
                start_time
            )    

    # STEP 2: Combine all extracted notes
    combined_notes = "\n\n".join(chunk_notes)

    final_prompt = f"""
You are an expert educational content creator.

Create a complete study document using the following
notes extracted from a YouTube video.

EXTRACTED VIDEO NOTES:
{combined_notes}

Create exactly these four main sections:

# Introduction

Explain the overall subject, purpose and main ideas
of the video.

# Important Topics

Identify the major topics discussed in the video.

For each topic:
- Give a clear topic heading.
- Explain its main idea.
- Include its timestamp when available.

# Detailed Notes

Provide organized, detailed notes covering the
important concepts, definitions, examples and
explanations discussed in the video.

Use subheadings and bullet points where appropriate.

# Video Summary

Provide a complete summary of the video and its
main lessons or conclusions.

IMPORTANT RULES:
1. Use only information from the supplied video notes.
2. Do not invent facts, examples or timestamps.
3. Avoid repeating the same information unnecessarily.
4. Use simple, clear educational language.
5. Make the document useful for exam preparation.
6. Preserve relevant timestamps.
7. Return the complete document using Markdown headings
   and bullet points.
"""
    if video_id:
        update_pdf_progress(
            video_id,
            90,
            "Organizing study notes with Ollama",
            "Ollama",
            total_batches,
            total_batches,
            start_time
        )
    final_notes = llm.invoke(final_prompt).content

    return final_notes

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

def is_gemini_fallback_error(error):
    error_text = str(error).lower()

    fallback_indicators = [
        # Quota and rate limits
        "429",
        "resource_exhausted",
        "quota exceeded",
        "quota limit",
        "rate limit exceeded",

        # Temporary Gemini availability
        "503",
        "unavailable",
        "high demand",

        # Temporary connection errors
        "ssl: unexpected_eof_while_reading",
        "unexpected eof",
        "connection reset",
        "connection aborted",
        "connection error",
        "timed out",
        "timeout",
    ]

    return any(
        indicator in error_text
        for indicator in fallback_indicators
    )

def generate_study_notes_gemini(chunks, video_id, gemini_client, GEMINI_MODEL):
    batch_size = 4
    batch_summaries = []

    total_batches = (
        len(chunks) + batch_size - 1
    ) // batch_size
    start_time = time.time()

    update_pdf_progress(
      video_id,
     5,
    "Starting Gemini generation",
    "Gemini",
    0,
    total_batches,
    start_time
)

    for start in range(0, len(chunks), batch_size):
        batch = chunks[start:start + batch_size]

        batch_text = "\n\n".join(
            chunk.page_content for chunk in batch
        )

        batch_number = start // batch_size + 1


        prompt = f"""
You are an expert educational note-making assistant.

Analyze the following YouTube transcript batch.

TRANSCRIPT:
{batch_text}

TASK:
Extract useful educational information from this transcript.

Include:
1. Important topics and their timestamps.
2. Detailed explanations of the concepts.
3. Definitions and examples mentioned.
4. Important facts and key points.

RULES:
- Use only information from the transcript.
- Do not invent information.
- Preserve timestamps in [MM:SS] format.
- Organize the output clearly.
- Do not omit important concepts.

Return well-organized notes in Markdown.
"""

        response = gemini_client.models.generate_content(
            model=GEMINI_MODEL,
            contents=prompt
        )

        if not response.text:
            raise Exception("Gemini returned an empty response.")

        batch_summaries.append(
            f"SECTION {batch_number}\n{response.text.strip()}"
        )

        print(
            f"Gemini PDF generation: "
            f"Processed batch {batch_number}/{total_batches}"
        )

        progress = 10 + int(
            (batch_number / total_batches) * 75
        )

        update_pdf_progress(
            video_id,
            progress,
            f"Generating notes with Gemini ({batch_number}/{total_batches})",
            "Gemini",
            batch_number,
            total_batches,
            start_time
        )

    combined_notes = "\n\n".join(batch_summaries)

    final_prompt = f"""
You are an expert educational note organizer.

Organize the following transcript analysis into a complete
YouTube study-notes document.

NOTES:
{combined_notes}

Use these four main sections:

# 1. Introduction
Explain what the video is about.

# 2. Important Topics
List the major topics and their timestamps.

# 3. Detailed Notes
Explain each topic clearly, including definitions,
examples, and important points.

# 4. Video Summary
Provide a concise summary of the entire video.

RULES:
- Use only the supplied notes.
- Do not invent facts or examples.
- Preserve available timestamps.
- Avoid unnecessary repetition.
- Use clear Markdown headings and bullet points.
"""
    update_pdf_progress(
        video_id,
        90,
        "Organizing study notes with Gemini",
        "Gemini",
        total_batches,
        total_batches,
        start_time
    )
    final_response = gemini_client.models.generate_content(
        model=GEMINI_MODEL,
        contents=final_prompt
    )

    if not final_response.text:
        raise Exception("Gemini returned empty final study notes.")

    print("Gemini study notes completed.")

    return final_response.text.strip()

def update_pdf_progress(
    video_id,
    progress,
    stage,
    provider,
    completed_batches=0,
    total_batches=0,
    start_time=None
):
    remaining_seconds = 0

    if start_time and completed_batches > 0:
        elapsed = time.time() - start_time
        remaining_batches = max(
            0,
            total_batches - completed_batches
        )

        # Include one additional step for final note consolidation
        remaining_steps = remaining_batches + 1

        average_batch_time = elapsed / completed_batches

        remaining_seconds = int(
        average_batch_time * remaining_steps
        )

    pdf_progress[video_id] = {
        "progress": min(100, max(0, int(progress))),
        "stage": stage,
        "provider": provider,
        "completed_batches": completed_batches,
        "total_batches": total_batches,
        "estimated_seconds_remaining": remaining_seconds,
        "completed": progress >= 100
    }
