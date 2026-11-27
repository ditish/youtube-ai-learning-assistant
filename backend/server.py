
import re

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


# --------------------------------------------------
# 1. FASTAPI APPLICATION
# --------------------------------------------------

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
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
    template="""You are a helpful YouTube learning assistant.

Answer ONLY from the transcript context below.

If the context is not enough, say you don't know.

When a statement is supported by a transcript segment,
cite its timestamp exactly as shown in the context,
using the format [MM:SS].

Do not invent timestamps.

Context:
{context}

Question: {question}

Answer:""",
    input_variables=["context", "question"],
)


# --------------------------------------------------
# 4. STORE VIDEO VECTOR DATABASES
# --------------------------------------------------

# video_id -> FAISS vector store
# Stores remain in memory until the server restarts.

stores = {}


# Regular expression to identify timestamps like [02:15]
TIMESTAMP_PATTERN = re.compile(r"\[(\d{2}):(\d{2})\]")


# --------------------------------------------------
# 5. EXTRACT YOUTUBE VIDEO ID
# --------------------------------------------------

def extract_video_id(value: str) -> str:
    """
    Accepts either a YouTube video ID or full URL.
    """

    match = re.search(
        r"(?:v=|youtu\.be/|embed/|shorts/)([A-Za-z0-9_-]{11})",
        value
    )

    return match.group(1) if match else value.strip()


# --------------------------------------------------
# 6. CONVERT SECONDS INTO MM:SS FORMAT
# --------------------------------------------------

def seconds_to_timestamp(seconds: float) -> str:
    """
    Converts seconds into MM:SS format.

    Example:
    135 seconds -> 02:15
    """

    total = max(0, int(seconds))

    minutes, secs = divmod(total, 60)

    return f"{minutes:02d}:{secs:02d}"


# --------------------------------------------------
# 7. BUILD TIMESTAMPED TRANSCRIPT
# --------------------------------------------------

def build_timestamped_transcript(fetched) -> str:
    """
    Preserves the timestamp of every transcript segment.

    Example output:

    [00:00] Welcome to machine learning.
    [00:15] Let's understand supervised learning.
    [00:35] Now let's discuss unsupervised learning.
    """

    lines = []

    for segment in fetched:

        text = segment.text.strip()

        if not text:
            continue

        timestamp = seconds_to_timestamp(segment.start)

        lines.append(f"[{timestamp}] {text}")

    return "\n".join(lines)


# --------------------------------------------------
# 8. BUILD FAISS VECTOR STORE
# --------------------------------------------------

def build_store(video_id: str):

    # Fetch YouTube transcript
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


    # Preserve timestamps in transcript
    transcript = build_timestamped_transcript(fetched)

    if not transcript:

        raise HTTPException(
            400,
            "The video transcript is empty."
        )


    # Split transcript into smaller chunks
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=1000,
        chunk_overlap=200,
        add_start_index=True,
    )

    raw_chunks = splitter.create_documents([transcript])


    # Attach timestamp metadata to each chunk
    chunks = []

    for chunk in raw_chunks:

        match = TIMESTAMP_PATTERN.search(
            chunk.page_content
        )

        if match:

            minutes, seconds = map(int, match.groups())

            chunk.metadata["start_seconds"] = (
                minutes * 60 + seconds
            )

            chunk.metadata["timestamp"] = (
                f"{minutes:02d}:{seconds:02d}"
            )

        else:

            chunk.metadata["start_seconds"] = 0
            chunk.metadata["timestamp"] = "00:00"

        chunks.append(chunk)


    # Create FAISS vector database
    store = FAISS.from_documents(
        chunks,
        embeddings
    )

    return store


# --------------------------------------------------
# 9. REQUEST MODELS
# --------------------------------------------------

class LoadReq(BaseModel):

    video: str


class AskReq(BaseModel):

    video_id: str
    question: str


# --------------------------------------------------
# 10. LOAD YOUTUBE VIDEO API
# --------------------------------------------------

@app.post("/load")
def load_video(req: LoadReq):

    vid = extract_video_id(req.video)

    # Validate YouTube video ID
    if not re.fullmatch(r"[A-Za-z0-9_-]{11}", vid):

        raise HTTPException(
            400,
            "Please provide a valid YouTube video ID or URL."
        )


    # Build vector store if video is not already loaded
    if vid not in stores:

        stores[vid] = build_store(vid)


    return {
        "video_id": vid,
        "status": "ready"
    }


# --------------------------------------------------
# 11. ASK QUESTION API
# --------------------------------------------------

@app.post("/ask")
def ask(req: AskReq):

    store = stores.get(req.video_id)

    if store is None:

        raise HTTPException(
            400,
            "Load the video first."
        )


    # Retrieve relevant transcript chunks
    docs = store.similarity_search(
        req.question,
        k=4
    )

    if not docs:

        raise HTTPException(
            404,
            "No relevant transcript sections were found."
        )


    # Prepare context for LLM
    context = "\n\n".join(
        f"[Transcript timestamp: {doc.metadata.get('timestamp', '00:00')}]\n"
        f"{doc.page_content}"
        for doc in docs
    )


    # Generate answer using Ollama
    chain = prompt | llm | StrOutputParser()

    answer = chain.invoke(
        {
            "context": context,
            "question": req.question
        }
    )


    # Prepare source information for frontend
    sources = []

    seen = set()

    for doc in docs:

        seconds = int(
            doc.metadata.get("start_seconds", 0)
        )

        if seconds in seen:
            continue

        seen.add(seconds)

        sources.append(
            {
                "timestamp": doc.metadata.get(
                    "timestamp",
                    "00:00"
                ),

                "seconds": seconds,

                "text": doc.page_content,
            }
        )


    return {
        "answer": answer,
        "sources": sources
    }
