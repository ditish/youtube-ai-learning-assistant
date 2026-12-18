"""FastAPI entry point for the YouTube Learning Assistant."""
import re
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from reranker_service import rerank_documents
from uuid import uuid4
from collections import OrderedDict


from config import embeddings
from state import stores, bm25_stores,video_chunks, video_metadata
from schemas import LoadReq, AskReq, GeneratePDFReq,  ValidateMomentsReq
from utils import extract_video_id
from retrieval_service import build_store,hybrid_search

from pdf_service import (
    
    create_study_notes_pdf,
)

app = FastAPI()
# Store the six reranked passages for each retrieval request.
retrieval_cache = OrderedDict()

MAX_RETRIEVAL_CACHE = 500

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
    retrieval_query = (req.search_query or "").strip() or question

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
        retrieval_query,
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

    # Return structured passages for relevant-moment generation.
    passages = []
    retrieval_id = str(uuid4())
    for index, doc in enumerate(docs, start=1):
        passages.append({
            "id": index,
            "text": doc.page_content,
            "timestamp": doc.metadata.get("timestamp"),
            "start_seconds": doc.metadata.get("start_seconds")
        })

    # Store the trusted backend passages.
    retrieval_cache[retrieval_id] = {
        "video_id": req.video_id,
        "passages": passages
    }

    # Prevent unlimited memory growth.
    while len(retrieval_cache) > MAX_RETRIEVAL_CACHE:
        retrieval_cache.popitem(last=False)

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
        "retrieval_id": retrieval_id,
        "context": context,
        "metadata_context": metadata_context,
        "passages": passages
    }

@app.post("/validate-moments")
def validate_moments(req: ValidateMomentsReq):

    # Check whether this retrieval request exists.
    cached = retrieval_cache.get(req.retrieval_id)

    if cached is None:
        raise HTTPException(
            status_code=404,
            detail="Retrieval session not found. Please ask the question again."
        )

    # Make sure the retrieval belongs to this video.
    if cached["video_id"] != req.video_id:
        raise HTTPException(
            status_code=400,
            detail="Retrieval session does not match this video."
        )

    # Create a trusted lookup using the original backend passages.
    passage_lookup = {
        passage["id"]: passage
        for passage in cached["passages"]
    }

    validated_moments = []
    used_ids = set()

    for moment in req.moments:

        # Reject IDs that were not returned by this retrieval.
        if moment.id not in passage_lookup:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid passage ID: {moment.id}"
            )

        # Avoid duplicate moments.
        if moment.id in used_ids:
            continue

        used_ids.add(moment.id)

        original_passage = passage_lookup[moment.id]

        # A moment without a verified timestamp cannot produce
        # a reliable clickable video link.
        if (
            original_passage["timestamp"] is None
            or original_passage["start_seconds"] is None
        ):
            continue

        validated_moments.append({
            "id": moment.id,
            "title": moment.title,
            "description": moment.description,
            "timestamp": original_passage["timestamp"],
            "start_seconds": original_passage["start_seconds"]
        })

    return {
        "retrieval_id": req.retrieval_id,
        "moments": validated_moments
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
