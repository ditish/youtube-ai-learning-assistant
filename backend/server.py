"""FastAPI entry point for the YouTube Learning Assistant."""
import re
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from reranker_service import rerank_documents


from config import embeddings
from state import stores, bm25_stores,video_chunks, video_metadata
from schemas import LoadReq, AskReq, GeneratePDFReq
from utils import extract_video_id
from retrieval_service import build_store,hybrid_search

from pdf_service import (
    
    create_study_notes_pdf,
)

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-PDF-Provider"],
)

@app.post("/load")
def load_video(req: LoadReq):
    vid = extract_video_id(req.video)

    if not re.fullmatch(r"[A-Za-z0-9_-]{11}", vid):
        raise HTTPException(
            400,
            "Please provide a valid YouTube video ID or URL."
        )

    if vid not in stores:
        store, chunks, bm25_retriever = build_store(
            vid,
            embeddings
        )

        stores[vid] = store
        bm25_stores[vid] = bm25_retriever
        video_chunks[vid] = chunks

    return {
        "video_id": vid,
        "status": "ready"
    }


@app.post("/retrieve")
def retrieve(req: AskReq):
    store = stores.get(req.video_id)

    if store is None:
        raise HTTPException(400, "Load the video first.")

    question = req.question.strip()

    if not question:
        raise HTTPException(400, "Please enter a question.")

    # Retrieve relevant transcript chunks using hybrid search.
    bm25_retriever = bm25_stores.get(req.video_id)

    if bm25_retriever is None:
        raise HTTPException(
            500,
            "BM25 index is missing. Please reload the video."
        )

    docs = hybrid_search(
        store,
        bm25_retriever,
        question,
        candidate_k=20,
    )

    if not docs:
            raise HTTPException(404, "No transcript sections were found.")
    
    # Rerank the 20 hybrid-search candidates.
    docs = rerank_documents(
     question,
     docs,
     top_k=6
    )

    

    # Keep timestamps in the context so Puter can refer to
    # relevant moments in the video.
    context = "\n\n".join(
        doc.page_content for doc in docs
    )

    metadata = video_metadata.get(req.video_id, {})

    metadata_context = f"""
VIDEO METADATA (supplementary information):

Title: {metadata.get("title", "")}
Channel: {metadata.get("channel", "")}
Description: {metadata.get("description", "")}
Upload date: {metadata.get("upload_date", "")}
Tags: {", ".join(metadata.get("tags", []))}
"""

    return {
        "context": context,
        "metadata_context": metadata_context
    }


@app.get("/pdf-context/{video_id}")
def get_pdf_context(video_id: str):
    if not re.fullmatch(r"[A-Za-z0-9_-]{11}", video_id):
        raise HTTPException(400, "Invalid YouTube video ID.")

    if video_id not in video_chunks:
        raise HTTPException(
            404,
            "Please load the YouTube video before generating PDF."
        )

    chunks = video_chunks[video_id]

    metadata = video_metadata.get(video_id, {})

    return {
        "video_id": video_id,
        "chunks": [
            chunk.page_content for chunk in chunks
        ],
        "metadata": {
            "title": metadata.get("title", ""),
            "channel": metadata.get("channel", ""),
            "description": metadata.get("description", ""),
        }
    }
@app.post("/generate-pdf")
def generate_pdf(req: GeneratePDFReq):
    vid = req.video_id

    if not re.fullmatch(r"[A-Za-z0-9_-]{11}", vid):
        raise HTTPException(400, "Invalid YouTube video ID.")

    if not req.notes.strip():
        raise HTTPException(400, "Study notes cannot be empty.")

    pdf_buffer = create_study_notes_pdf(vid, req.notes)

    pdf_buffer.seek(0)

    return StreamingResponse(
        pdf_buffer,
        media_type="application/pdf",
        headers={
            "Content-Disposition": (
                f'attachment; filename="youtube_study_notes_{vid}.pdf"'
            )
        }
    )




@app.get("/")
def home():
    return {"message": "YouTube Learning Assistant API is running."}
