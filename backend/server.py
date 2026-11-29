import os
from dotenv import load_dotenv
from google import genai
# Load environment variables from backend/.env
load_dotenv()

# Gemini configuration (used only for PDF generation)
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

gemini_client = (
    genai.Client(api_key=GEMINI_API_KEY)
    if GEMINI_API_KEY
    else None
)

GEMINI_MODEL = "gemini-3.5-flash-lite"
print("Gemini configured:", gemini_client is not None)
import re
import time

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from youtube_transcript_api import (
    YouTubeTranscriptApi,
    TranscriptsDisabled,
)

from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_ollama import OllamaEmbeddings, ChatOllama
from langchain_community.vectorstores import FAISS
from langchain_core.prompts import PromptTemplate
from langchain_core.output_parsers import StrOutputParser
from io import BytesIO
from html import escape

from fastapi.responses import StreamingResponse

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    PageBreak,
)



# --------------------------------------------------
# 1. FASTAPI APPLICATION
# --------------------------------------------------

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=[
    "X-PDF-Provider",
    "X-Gemini-Fallback"
],
)


# --------------------------------------------------
# 2. INITIALIZE EMBEDDING MODEL AND LLM
# --------------------------------------------------

embeddings = OllamaEmbeddings(
    model="nomic-embed-text"
)

llm = ChatOllama(
    model="qwen2.5:3b",
    temperature=0.2
)


# --------------------------------------------------
# 3. PROMPT TEMPLATE
# --------------------------------------------------


prompt = PromptTemplate(
    template="""You are an intelligent and helpful YouTube learning assistant.

Your task is to answer the user's question using ONLY the
provided transcript context.

GENERAL ANSWERING RULES:

1. Give a clear, accurate, natural, and satisfying answer.
2. Explain the answer properly instead of giving only one or two sentences.
3. Include all important details from the transcript that help answer the question.
4. Organize longer answers into paragraphs or bullet points when appropriate.
5. Explain concepts in simple language so the user can understand them.
6. Do not repeat the same information.
7. Do not copy large portions of the transcript.
8. Do not list raw transcript chunks.
9. Do not mention unrelated events or topics.
10. Never invent facts or information.
11. If the context does not contain enough information, clearly say so.
12. NEVER write timestamps in the main answer.
13. NEVER create YouTube links in the answer.
14. NEVER quote long transcript passages directly.
15. Explain the meaning of the transcript in your own words.
16. Do not write phrases such as "the relevant passage is"
    or "at 12:06".
17. The answer must be a standalone explanation.
18. All timestamps must be returned separately through
    the backend sources field.

TIMESTAMP INSTRUCTIONS:

{timestamp_instruction}

IMPORTANT TIMESTAMP RULES:

- Only include timestamps when the user asks about a specific
  moment, event, topic, example, or explanation in the video.
- Include only the most relevant timestamps.
- Prefer 1-3 timestamps, depending on how many genuinely relevant
  moments are available.
- Never include timestamps for unrelated transcript passages.
- Do not add transcript descriptions, explanations, or extra
  context beside timestamps.
- Do not insert timestamps inside the answer paragraphs.
- The application will display timestamps separately.
- Never invent timestamps.

SPECIAL INSTRUCTIONS FOR GENERAL VIDEO QUESTIONS:

If the user asks whether the video is useful, worth watching,
interesting, or asks for an overall opinion:

- Give a meaningful assessment based on the available transcript.
- Explain the main value and important things someone can learn.
- Mention who would benefit from watching the video.
- Provide enough detail to justify your assessment.
- Be honest if the transcript provides insufficient evidence.
- Do not give random transcript examples.
- Do not include timestamps.

IMPORTANT:
Timestamp instructions apply ONLY to the separate
timestamp verification process.
Never include timestamps in the written answer.
Never include timestamp links in the written answer.

Context:
{context}

Question:
{question}

Write a complete, helpful, and informative answer:
""",
    input_variables=[
        "context",
        "question",
        "timestamp_instruction"
    ],
)



# --------------------------------------------------
# 4. STORE VIDEO DATA
# --------------------------------------------------

# video_id -> FAISS vector database
stores = {}

# video_id -> transcript chunks
video_chunks = {}

pdf_progress = {}


TIMESTAMP_PATTERN = re.compile(
    r"\[(\d{2}):(\d{2})\]"
)


# --------------------------------------------------
# 5. EXTRACT YOUTUBE VIDEO ID
# --------------------------------------------------

def extract_video_id(value: str) -> str:

    match = re.search(
        r"(?:v=|youtu\.be/|embed/|shorts/)([A-Za-z0-9_-]{11})",
        value
    )

    return match.group(1) if match else value.strip()


# --------------------------------------------------
# 6. CONVERT SECONDS INTO MM:SS
# --------------------------------------------------

def seconds_to_timestamp(seconds: float) -> str:

    total = max(0, int(seconds))

    minutes, secs = divmod(total, 60)

    return f"{minutes:02d}:{secs:02d}"


# --------------------------------------------------
# 7. BUILD TIMESTAMPED TRANSCRIPT
# --------------------------------------------------

def build_timestamped_transcript(fetched) -> str:

    lines = []

    for segment in fetched:

        text = segment.text.strip()

        if not text:
            continue

        timestamp = seconds_to_timestamp(segment.start)

        lines.append(
            f"[{timestamp}] {text}"
        )

    return "\n".join(lines)


# --------------------------------------------------
# 8. DETECT WHETHER TIMESTAMPS ARE NEEDED
# --------------------------------------------------



import re

def needs_timestamps(question: str) -> bool:
    question = question.lower().strip()

    # General questions that should NOT show timestamps
    general_patterns = [
        r"\b(is|was)\s+this\s+video\s+(useful|helpful|interesting|worth watching)\b",
        r"\b(is|was)\s+the\s+video\s+(useful|helpful|interesting|worth watching)\b",
        r"\b(what do you think|your opinion|overall opinion)\b",
        r"\b(give me|provide|tell me)\s+(an\s+)?overall\s+(summary|overview|opinion|assessment)\b",
        r"\b(is it worth watching)\b",
        r"\b(who should watch this video)\b",
    ]

    for pattern in general_patterns:
        if re.search(pattern, question):
            return False

    # Any other question about video content should show
    # timestamps for relevant transcript passages.
    return True
def clean_answer(answer: str) -> str:

    # Remove Markdown YouTube links containing timestamps
    answer = re.sub(
        r'\[\\?\[?\d{1,2}:\d{2}\]?\\?\]\([^)]*\)',
        '',
        answer
    )

    # Remove standalone timestamp markers
    answer = re.sub(
        r'\[\d{1,2}:\d{2}\]',
        '',
        answer
    )

    # Remove extra spaces
    answer = re.sub(r' {2,}', ' ', answer)

    return answer.strip()
 
def verify_timestamp_sources(question, docs):
    """
    Ask the LLM to verify whether each retrieved transcript
    passage genuinely discusses the user's question.

    Only verified timestamps are returned.
    """

    candidates = []
    seen_times = set()

    # Prepare candidate passages
    for index, doc in enumerate(docs):

        seconds = doc.metadata.get("start_seconds")

        if seconds is None or seconds in seen_times:
            continue

        seen_times.add(seconds)

        candidates.append({
            "id": len(candidates),
            "seconds": seconds,
            "text": doc.page_content
        })

    if not candidates:
        return []

    # Build verification context
    candidate_context = ""

    for candidate in candidates:
        candidate_context += f"""
Passage ID: {candidate['id']}
Timestamp: {seconds_to_timestamp(candidate['seconds'])}
Transcript:
{candidate['text']}

-------------------------
"""

    verification_prompt = f"""
You are a transcript relevance verifier.

User question:
{question}

Your task is to verify which transcript passages
DIRECTLY discuss the topic asked in the question.

Rules:
1. Read every transcript passage carefully.
2. Keep a passage only if it genuinely discusses,
   explains, mentions, or gives an example of the
   specific topic in the user's question.
3. Do not accept passages just because they discuss
   a generally related subject.
4. Reject unrelated passages.
5. Never invent timestamps or passage IDs.
6. If no passage is relevant, return NONE.

Transcript passages:

{candidate_context}

Return ONLY the relevant passage IDs in this format:

RELEVANT_IDS: 0, 2

If no passage is relevant, return:

RELEVANT_IDS: NONE
"""

    # Second LLM call: Verify retrieved passages
    response = llm.invoke(verification_prompt).content

    # Extract verified IDs
    match = re.search(
        r"RELEVANT_IDS:\s*(.*)",
        response,
        re.IGNORECASE
    )

    if not match:
        return []

    result = match.group(1).strip()

    if result.upper() == "NONE":
        return []

    verified_ids = re.findall(r"\d+", result.splitlines()[0])

    # Return only verified timestamps
    sources = []

    for candidate in candidates:
        if str(candidate["id"]) in verified_ids:

            sources.append({
                "seconds": candidate["seconds"],
                "timestamp": seconds_to_timestamp(
                    candidate["seconds"]
                )
            })

        if len(sources) == 3:
            break

    return sources



def verify_answer_citations(question, answer, docs):
    """
    Find individual timestamped transcript segments
    that directly support the generated answer.
    """

    candidates = []
    seen_passages = set()

    # Extract individual timestamped transcript segments
    for doc in docs:

        matches = re.finditer(
            r"\[(\d{2}):(\d{2})\]\s*([^\n]+)",
            doc.page_content
        )

        for match in matches:

            minutes = int(match.group(1))
            seconds = int(match.group(2))
            passage_seconds = minutes * 60 + seconds

            passage_text = match.group(3).strip()

            if not passage_text:
                continue

            # Avoid duplicate segments caused by chunk overlap
            passage_key = (passage_seconds, passage_text)

            if passage_key in seen_passages:
                continue

            seen_passages.add(passage_key)

            candidates.append({
                "id": len(candidates),
                "seconds": passage_seconds,
                "timestamp": seconds_to_timestamp(passage_seconds),
                "text": passage_text
            })

            # Keep the verification prompt manageable
            if len(candidates) >= 40:
                break

        if len(candidates) >= 40:
            break

    if not candidates:
        return []

    # Prepare transcript segments for verification
    candidate_context = ""

    for candidate in candidates:

        candidate_context += f"""
PASSAGE ID: {candidate['id']}
TIMESTAMP: {candidate['timestamp']}
TRANSCRIPT:
{candidate['text']}

-------------------------
"""

    verification_prompt = f"""
You are a source citation verifier for a YouTube learning assistant.

USER QUESTION:
{question}

GENERATED ANSWER:
{answer}

TIMESTAMPED TRANSCRIPT SEGMENTS:
{candidate_context}

TASK:
Identify which individual transcript segments directly support
important factual statements in the generated answer.

RULES:
1. Select only segments that provide actual evidence for the answer.
2. A segment must directly support at least one important statement.
3. Do not select merely related or irrelevant segments.
4. Do not invent passage IDs.
5. Select at most 3 supporting segments.
6. If no segment supports the answer, return NONE.

Return ONLY this format:

SUPPORTED_IDS: 0, 2

If no segment supports the answer, return:

SUPPORTED_IDS: NONE
"""

    response = llm.invoke(verification_prompt).content

    match = re.search(
        r"SUPPORTED_IDS:\s*(.*)",
        response,
        re.IGNORECASE
    )

    if not match:
        return []

    result = match.group(1).strip()

    if result.upper() == "NONE":
        return []

    verified_ids = set(
        re.findall(r"\d+", result.splitlines()[0])
    )

    citations = []

    for candidate in candidates:

        if str(candidate["id"]) not in verified_ids:
            continue

        citations.append({
            "seconds": candidate["seconds"],
            "timestamp": candidate["timestamp"],
            "text": candidate["text"][:350]
        })

        if len(citations) >= 3:
            break

    return citations


def generate_follow_up_questions(question, answer):
    """
    Generate three relevant follow-up questions
    based on the user's question and chatbot answer.
    """

    prompt = f"""
You are a helpful YouTube learning assistant.

USER QUESTION:
{question}

CHATBOT ANSWER:
{answer}

TASK:
Generate exactly 3 useful follow-up questions
that help the user explore the video topic further.

RULES:
1. Questions must be relevant to the answer.
2. Questions must be answerable using the video transcript.
3. Avoid repeating the original question.
4. Keep questions short and clear.
5. Return only the questions, one per line.
6. Do not include explanations.

OUTPUT FORMAT:
1. First question?
2. Second question?
3. Third question?
"""

    try:
        response = llm.invoke(prompt).content

        questions = []

        for line in response.splitlines():

            cleaned = re.sub(
                r"^\s*(?:\d+[.)]\s*|[-*]\s*)",
                "",
                line
            ).strip()

            cleaned = cleaned.strip('"').strip("'")

            if cleaned and "?" in cleaned:
                questions.append(cleaned)

            if len(questions) == 3:
                break

        return questions

    except Exception as e:
        print("Follow-up generation error:", e)
        return []
  


# --------------------------------------------------
# 9. DETECT GENERAL VIDEO QUESTIONS
# --------------------------------------------------

def is_overall_question(question: str) -> bool:

    q = question.lower().strip()

    patterns = [
        r"\bis this video useful\b",
        r"\bis the video useful\b",
        r"\bis this video worth watching\b",
        r"\bis this worth watching\b",
        r"\bshould i watch this video\b",
        r"\bwhat is this video about\b",
        r"\bwhat is the video about\b",
        r"\bsummarize this video\b",
        r"\bsummarise this video\b",
        r"\bgive me a summary\b",
        r"\bprovide a summary\b",
        r"\boverall summary\b",
        r"\bmain topics\b",
        r"\bkey takeaways\b",
        r"\bgive me an overview\b",
        r"\boverview of this video\b",
    ]

    return any(
        re.search(pattern, q)
        for pattern in patterns
    )


# --------------------------------------------------
# 10. SELECT REPRESENTATIVE VIDEO CHUNKS
# --------------------------------------------------

def select_representative_chunks(chunks, max_chunks=6):

    if len(chunks) <= max_chunks:
        return chunks

    selected = []

    # Select chunks from different positions in the video.
    # This helps with questions about the overall video.
    for i in range(max_chunks):

        index = round(
            i * (len(chunks) - 1) / (max_chunks - 1)
        )

        selected.append(chunks[index])

    return selected


# --------------------------------------------------
# 11. BUILD FAISS VECTOR STORE
# --------------------------------------------------

def build_store(video_id: str):

    try:

        fetched = YouTubeTranscriptApi().fetch(
            video_id,
            languages=["en"]
        )

    except TranscriptsDisabled:

        raise HTTPException(
            400,
            "This video has no captions available."
        )

    except Exception as e:

        raise HTTPException(
            400,
            f"Could not fetch transcript: {e}"
        )

    transcript = build_timestamped_transcript(fetched)

    if not transcript:

        raise HTTPException(
            400,
            "The video transcript is empty."
        )

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=1000,
        chunk_overlap=200,
        add_start_index=True,
    )

    chunks = splitter.create_documents(
        [transcript]
    )

    # Attach timestamp metadata to every chunk.
    for chunk in chunks:

        match = TIMESTAMP_PATTERN.search(
            chunk.page_content
        )

        if match:

            minutes, seconds = map(
                int,
                match.groups()
            )

            chunk.metadata["start_seconds"] = (
                minutes * 60 + seconds
            )

            chunk.metadata["timestamp"] = (
                f"{minutes:02d}:{seconds:02d}"
            )

        else:

            chunk.metadata["start_seconds"] = 0
            chunk.metadata["timestamp"] = "00:00"

    store = FAISS.from_documents(
        chunks,
        embeddings
    )

    return store, chunks

def generate_study_notes(chunks,video_id=None):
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
def generate_study_notes_gemini(chunks,video_id):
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


# --------------------------------------------------
# 12. REQUEST MODELS
# --------------------------------------------------

class LoadReq(BaseModel):

    video: str


class AskReq(BaseModel):

    video_id: str
    question: str


class GeneratePDFReq(BaseModel):
    video_id: str



# --------------------------------------------------
# 13. LOAD VIDEO API
# --------------------------------------------------

@app.post("/load")
def load_video(req: LoadReq):

    vid = extract_video_id(req.video)

    if not re.fullmatch(
        r"[A-Za-z0-9_-]{11}",
        vid
    ):

        raise HTTPException(
            400,
            "Please provide a valid YouTube video ID or URL."
        )

    if vid not in stores:

        store, chunks = build_store(vid)

        stores[vid] = store
        video_chunks[vid] = chunks

    return {
        "video_id": vid,
        "status": "ready"
    }


# --------------------------------------------------
# 14. ASK QUESTION API
# --------------------------------------------------

@app.post("/ask")
def ask(req: AskReq):

    store = stores.get(req.video_id)

    if store is None:

        raise HTTPException(
            400,
            "Load the video first."
        )

    question = req.question.strip()

    if not question:

        raise HTTPException(
            400,
            "Please enter a question."
        )

    # Determine the type of question.
    timestamp_mode = needs_timestamps(question)

    overall_mode = is_overall_question(question)

    # ----------------------------------------------
    # RETRIEVAL
    # ----------------------------------------------

    if overall_mode:

        # For overall questions, use representative
        # chunks from across the entire video.
        docs = select_representative_chunks(
            video_chunks[req.video_id],
            max_chunks=6
        )

    else:

        # For specific questions, retrieve the
        # most relevant transcript chunks.
        docs = store.similarity_search(
            question,
            k=6
        )

    if not docs:

        raise HTTPException(
            404,
            "No transcript sections were found."
        )

    # ----------------------------------------------
    # PREPARE CONTEXT
    # ----------------------------------------------

    context_parts = []

    for doc in docs:
     content = doc.page_content

    # Remove timestamps from the context sent to the answer LLM
     content = TIMESTAMP_PATTERN.sub("", content)

     context_parts.append(content.strip())

    # Combine all transcript passages
    clean_context = "\n\n".join(context_parts)
    # ----------------------------------------------
    # TIMESTAMP INSTRUCTIONS
    # ----------------------------------------------

    if timestamp_mode:

     timestamp_instruction = """
The user wants to locate a specific event, example,
discussion, explanation, or moment in the video.

Your tasks:

1. Identify the transcript passages that directly relate
   to the user's question.
2. Give the explanation briefly.
3. Include the exact timestamp from the relevant passage.
4. Format timestamps as [MM:SS].
5. Never invent or estimate timestamps.
6. Do not include timestamps from unrelated passages.
7. If no relevant passage exists in the context,
   clearly say that you could not locate it.
"""

    else:

        timestamp_instruction = """
The user is NOT asking for a video timestamp.

Do not include timestamps in your answer.
Do not create clickable timestamp references.
Answer naturally using relevant transcript information.
"""

    # ----------------------------------------------
    # GENERATE ANSWER
    # ----------------------------------------------

    chain = prompt | llm | StrOutputParser()

    # First LLM call: Generate answer
    answer = chain.invoke({
    "context": clean_context,
    "question": req.question,
    "timestamp_instruction": timestamp_instruction
     })
    answer = clean_answer(answer)

    # Second LLM call: Verify timestamps
    if timestamp_mode:
     sources = verify_timestamp_sources(
        req.question,
        docs
    )
    else:
     sources = []

    # Verify transcript passages supporting the answer
    citations = verify_answer_citations(
     req.question,
     answer,
     docs
)

# Remove relevant-moment timestamps that are already
# displayed as supporting citations.

    citation_times = {
    int(citation["seconds"])
    for citation in citations
}
    # Generate suggested follow-up questions
    follow_up_questions = generate_follow_up_questions(
     req.question,
     answer
)

    sources = [
    source
    for source in sources
    if int(source["seconds"]) not in citation_times
]

    return {
    "answer": answer,
    "sources": sources,
    "citations": citations,
    "timestamp_mode": timestamp_mode,
    "follow_up_questions": follow_up_questions
}

@app.post("/generate-pdf")
def generate_pdf(req: GeneratePDFReq):
    vid = req.video_id

    if not re.fullmatch(r"[A-Za-z0-9_-]{11}", vid):
        raise HTTPException(400, "Invalid YouTube video ID.")

    if vid not in video_chunks:
        raise HTTPException(
            404,
            "Please load the YouTube video before generating PDF."
        )

    if gemini_client is None:
        raise HTTPException(
            500,
            "Gemini API key is not configured."
        )

    try:
        chunks = video_chunks[vid]
    
        pdf_progress[vid] = {
          "progress": 2,
          "stage": "Starting PDF generation",
          "provider": "Gemini",
          "completed_batches": 0,
          "total_batches": 0,
          "estimated_seconds_remaining": 0,
          "completed": False
           }

        # Try Gemini first
        try:
            print("Generating PDF using Gemini...")

            notes = generate_study_notes_gemini(chunks,vid)

            provider = "Gemini"
            fallback = "none"

        except Exception as gemini_error:

            # Use Ollama only when Gemini quota is exceeded
            if is_gemini_fallback_error(gemini_error):

                print(
                 f"Gemini temporarily unavailable or limit reached: {gemini_error}"
                )
                print("Switching to Ollama...")
                update_pdf_progress(
                   vid,
                       5,
                       "Gemini quota exceeded. Switching to Ollama...",
                       "Ollama"
                )

                notes = generate_study_notes(chunks,vid)

                provider = "Ollama"
                fallback = "quota_exceeded"

            else:
                print("Gemini PDF generation error:", gemini_error)

                pdf_progress[vid]["stage"] = "PDF generation failed"

                raise HTTPException(
                    500,
                    "Gemini PDF generation failed. "
                    "Please check your Gemini API configuration."
                )

        if not notes or not notes.strip():
            raise HTTPException(
                500,
                "Could not generate study notes."
            )
        update_pdf_progress(
             vid,
              95,
              "Creating downloadable PDF",
              provider
          )
        update_pdf_progress(
             vid,
              100,
              "PDF generation completed",
              provider
          )
          
        pdf_buffer = create_study_notes_pdf(vid, notes)

        return StreamingResponse(
            pdf_buffer,
            media_type="application/pdf",
            headers={
                "Content-Disposition": (
                    f'attachment; filename="youtube_study_notes_{vid}.pdf"'
                ),
                "X-PDF-Provider": provider,
                "X-Gemini-Fallback": fallback,
            }
        )

    except HTTPException:
        raise

    except Exception as e:
        print("PDF generation error:", e)

        if vid in pdf_progress:
         pdf_progress[vid]["stage"] = "PDF generation failed"
         pdf_progress[vid]["completed"] = False

        raise HTTPException(
            500,
            "An error occurred while generating the study notes PDF."
        )
@app.get("/pdf-progress/{video_id}")
def get_pdf_progress(video_id: str):

    if not re.fullmatch(r"[A-Za-z0-9_-]{11}", video_id):
        raise HTTPException(400, "Invalid YouTube video ID.")

    if video_id not in pdf_progress:
        raise HTTPException(
            404,
            "No PDF generation progress found."
        )

    return pdf_progress[video_id]

# --------------------------------------------------
# 15. HEALTH CHECK
# --------------------------------------------------

@app.get("/")
def home():

    return {
        "message": "YouTube Learning Assistant API is running."
    }
