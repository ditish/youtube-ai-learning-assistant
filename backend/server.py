"""FastAPI entry point for the YouTube Learning Assistant."""
import re
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from langchain_core.output_parsers import StrOutputParser

from config import embeddings, llm, gemini_client, GEMINI_MODEL, prompt
from state import stores, video_chunks, pdf_progress,video_metadata
from schemas import LoadReq, AskReq, GeneratePDFReq
from utils import extract_video_id, clean_answer
from retrieval_service import build_store, select_representative_chunks, TIMESTAMP_PATTERN
from question_service import understand_question
from citation_service import (
    verify_timestamp_sources,
    verify_answer_citations,
    generate_follow_up_questions,
)
from pdf_service import (
    generate_study_notes,
    create_study_notes_pdf,
    is_gemini_fallback_error,
    generate_study_notes_gemini,
    update_pdf_progress,
)

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-PDF-Provider", "X-Gemini-Fallback"],
)


@app.post("/load")
def load_video(req: LoadReq):
    vid = extract_video_id(req.video)
    if not re.fullmatch(r"[A-Za-z0-9_-]{11}", vid):
        raise HTTPException(400, "Please provide a valid YouTube video ID or URL.")

    if vid not in stores:
        store, chunks = build_store(vid, embeddings)
        stores[vid] = store
        video_chunks[vid] = chunks

    return {"video_id": vid, "status": "ready"}


@app.post("/ask")
def ask(req: AskReq):
    store = stores.get(req.video_id)
    if store is None:
        raise HTTPException(400, "Load the video first.")

    question = req.question.strip()
    if not question:
        raise HTTPException(400, "Please enter a question.")

    # Existing local Qwen model is passed explicitly to the question analyzer.
    query_info = understand_question(question, llm)
    english_question = query_info["english_question"]
    timestamp_mode = query_info["needs_timestamps"]
    overall_mode = query_info["is_overall_question"]
    answer_language = query_info["question_language"]

    print("Original question:", question)
    print("English question:", english_question)
    print("Detected language:", answer_language)
    print("Overall question:", overall_mode)
    print("Timestamp required:", timestamp_mode)

    if overall_mode:
        docs = select_representative_chunks(video_chunks[req.video_id], max_chunks=6)
    else:
        docs = store.similarity_search(english_question, k=6)

    if not docs:
        raise HTTPException(404, "No transcript sections were found.")

    context_parts = []
    for doc in docs:
        content = TIMESTAMP_PATTERN.sub("", doc.page_content)
        context_parts.append(content.strip())
    clean_context = "\\n\\n".join(context_parts)

    # Get video metadata
    metadata = video_metadata.get(req.video_id, {})

    metadata_context = f"""
VIDEO METADATA (supplementary information):

Title: {metadata.get("title", "")}
Channel: {metadata.get("channel", "")}
Description: {metadata.get("description", "")}
Upload date: {metadata.get("upload_date", "")}
Tags: {", ".join(metadata.get("tags", []))}
"""

    if timestamp_mode:
        timestamp_instruction = """
The user wants to locate a specific event, example, discussion, explanation, or moment in the video.
Your tasks:
1. Identify transcript passages directly related to the user's question.
2. Give the explanation briefly.
3. Use exact timestamps only in the separate verification process.
4. Never invent or estimate timestamps.
5. If no relevant passage exists, clearly say so.
"""
    else:
        timestamp_instruction = """
The user is NOT asking for a video timestamp.
Do not include timestamps or clickable timestamp references in your answer.
Answer naturally using relevant transcript information.
"""

    chain = prompt | llm | StrOutputParser()
    answer = chain.invoke({
        "context": clean_context,
        "question": req.question,
        "metadata_context": metadata_context,
        "timestamp_instruction": timestamp_instruction,
    })
    answer = clean_answer(answer)

    sources = verify_timestamp_sources(question, docs, llm) if timestamp_mode else []
    citations = verify_answer_citations(question, answer, docs, llm)
    citation_times = {int(citation["seconds"]) for citation in citations}
    follow_up_questions = generate_follow_up_questions(question, answer, llm)
    sources = [source for source in sources if int(source["seconds"]) not in citation_times]

    return {
        "answer": answer,
        "sources": sources,
        "citations": citations,
        "timestamp_mode": timestamp_mode,
        "follow_up_questions": follow_up_questions,
    }


@app.post("/generate-pdf")
def generate_pdf(req: GeneratePDFReq):
    vid = req.video_id
    if not re.fullmatch(r"[A-Za-z0-9_-]{11}", vid):
        raise HTTPException(400, "Invalid YouTube video ID.")
    if vid not in video_chunks:
        raise HTTPException(404, "Please load the YouTube video before generating PDF.")
    if gemini_client is None:
        raise HTTPException(500, "Gemini API key is not configured.")

    try:
        chunks = video_chunks[vid]
        pdf_progress[vid] = {
            "progress": 2,
            "stage": "Starting PDF generation",
            "provider": "Gemini",
            "completed_batches": 0,
            "total_batches": 0,
            "estimated_seconds_remaining": 0,
            "completed": False,
        }

        try:
            print("Generating PDF using Gemini...")
            notes = generate_study_notes_gemini(chunks, vid, gemini_client, GEMINI_MODEL)
            provider = "Gemini"
            fallback = "none"
        except Exception as gemini_error:
            if is_gemini_fallback_error(gemini_error):
                print(f"Gemini temporarily unavailable or limit reached: {gemini_error}")
                print("Switching to Ollama...")
                update_pdf_progress(vid, 5, "Gemini quota exceeded. Switching to Ollama...", "Ollama")
                notes = generate_study_notes(chunks, llm, vid)
                provider = "Ollama"
                fallback = "quota_exceeded"
            else:
                print("Gemini PDF generation error:", gemini_error)
                pdf_progress[vid]["stage"] = "PDF generation failed"
                raise HTTPException(500, "Gemini PDF generation failed. Please check your Gemini API configuration.")

        if not notes or not notes.strip():
            raise HTTPException(500, "Could not generate study notes.")

        pdf_buffer = create_study_notes_pdf(vid, notes)
        update_pdf_progress(vid, 100, "PDF generation completed", provider)
        return StreamingResponse(
            pdf_buffer,
            media_type="application/pdf",
            headers={
                "Content-Disposition": f'attachment; filename="youtube_study_notes_{vid}.pdf"',
                "X-PDF-Provider": provider,
                "X-Gemini-Fallback": fallback,
            },
        )
    except HTTPException:
        raise
    except Exception as e:
        print("PDF generation error:", e)
        if vid in pdf_progress:
            pdf_progress[vid]["stage"] = "PDF generation failed"
            pdf_progress[vid]["completed"] = False
        raise HTTPException(500, "An error occurred while generating the study notes PDF.")


@app.get("/pdf-progress/{video_id}")
def get_pdf_progress(video_id: str):
    if not re.fullmatch(r"[A-Za-z0-9_-]{11}", video_id):
        raise HTTPException(400, "Invalid YouTube video ID.")
    if video_id not in pdf_progress:
        raise HTTPException(404, "No PDF generation progress found.")
    return pdf_progress[video_id]


@app.get("/")
def home():
    return {"message": "YouTube Learning Assistant API is running."}
