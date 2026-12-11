"""YouTube transcript ingestion, chunking, embedding and FAISS indexing."""
import re
import yt_dlp
import requests
from fastapi import HTTPException
from youtube_transcript_api import YouTubeTranscriptApi, TranscriptsDisabled
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_community.vectorstores import FAISS
from langchain_community.retrievers import BM25Retriever
from utils import build_timestamped_transcript
from state import video_metadata

TIMESTAMP_PATTERN = re.compile(r"\[(\d+):([0-5]\d)\]")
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


def load_video_metadata(video_id: str):

    url = f"https://www.youtube.com/watch?v={video_id}"

    # First attempt: yt-dlp
    options = {
        "quiet": True,
        "no_warnings": True,
        "skip_download": True,
        "noplaylist": True,
    }

    try:
        with yt_dlp.YoutubeDL(options) as ydl:
            info = ydl.extract_info(url, download=False)

        metadata = {
            "title": info.get("title") or "",
            "description": info.get("description") or "",
            "channel": info.get("channel") or info.get("uploader") or "",
            "upload_date": info.get("upload_date") or "",
            "tags": info.get("tags") or [],
            "chapters": info.get("chapters") or [],
            "duration": info.get("duration"),
        }

        print("Metadata loaded successfully using yt-dlp")

        return metadata

    except Exception as e:

        print(f"yt-dlp metadata extraction failed: {e}")
        print("Trying YouTube oEmbed fallback...")

    # Second attempt: oEmbed
    try:
        response = requests.get(
            "https://www.youtube.com/oembed",
            params={
                "url": url,
                "format": "json"
            },
            timeout=10
        )

        response.raise_for_status()

        data = response.json()

        metadata = {
            "title": data.get("title") or "",
            "description": "",
            "channel": data.get("author_name") or "",
            "author_url": data.get("author_url") or "",
            "thumbnail": data.get("thumbnail_url") or "",
            "upload_date": "",
            "tags": [],
            "chapters": [],
            "duration": None,
        }

        print("Basic metadata loaded successfully using oEmbed")

        return metadata

    except Exception as e:

        print(f"oEmbed metadata extraction failed: {e}")
        print("Continuing with transcript loading...")

        return {}

def hybrid_search(vector_store, bm25_retriever, question,    candidate_k=20):
    """
    Combine FAISS semantic search and BM25 keyword search
    using Reciprocal Rank Fusion (RRF).
    """

    # Semantic search
    vector_docs = vector_store.similarity_search(
        question,
        k=candidate_k
    )

    # Keyword search
    keyword_docs = bm25_retriever.invoke(question)

    # Combine rankings using Reciprocal Rank Fusion.
    combined = {}

    for docs in (vector_docs, keyword_docs):

        for rank, doc in enumerate(docs, start=1):

            # Identify the original transcript chunk.
            key = doc.metadata.get("start_index")

            if key is None:
                key = doc.page_content

            if key not in combined:
                combined[key] = {
                    "doc": doc,
                    "score": 0.0
                }

            # RRF formula.
            combined[key]["score"] += 1 / (60 + rank)

    # Sort by combined relevance score.
    ranked_docs = sorted(
        combined.values(),
        key=lambda item: item["score"],
        reverse=True
    )

    return [
        item["doc"]
        for item in ranked_docs[:candidate_k]
    ]


def build_store(video_id: str, embeddings):
      # Load video metadata first
    metadata = load_video_metadata(video_id)
    video_metadata[video_id] = metadata

    try:
        # Get all transcripts available for this video
        transcript_list = YouTubeTranscriptApi().list(video_id)

        # Languages supported by our application
        supported_languages = {"en", "hi", "ne"}

        # Keep only supported language transcripts
        available_transcripts = [
            transcript
            for transcript in transcript_list
            if transcript.language_code.split("-")[0] in supported_languages
        ]

        if not available_transcripts:
            raise HTTPException(
                status_code=400,
                detail="No English, Hindi, or Nepali transcript is available for this video."
            )

        # Prefer manually created transcripts
        manual_transcripts = [
            transcript
            for transcript in available_transcripts
            if not transcript.is_generated
        ]

        # Use a manual transcript if available;
        # otherwise use an auto-generated transcript
        selected_transcript = (
            manual_transcripts[0]
            if manual_transcripts
            else available_transcripts[0]
        )

        # Fetch the selected transcript
        fetched = selected_transcript.fetch()

        print(
            f"Selected transcript language: "
            f"{selected_transcript.language} "
            f"({selected_transcript.language_code})"
        )

    except TranscriptsDisabled:
        raise HTTPException(
            status_code=400,
            detail="This video has no captions available."
        )

    except HTTPException:
        raise

    except Exception as e:
        raise HTTPException(
            status_code=400,
            detail=f"Could not fetch transcript: {e}"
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
    separators=[
        "\n\n",
        "\n",
        r"(?<=[.!?।॥])\s+",
        " ",
        ""
    ],
    is_separator_regex=True
)

    chunks = splitter.create_documents(
        [transcript]
    )

    # Attach timestamp metadata to every chunk.
    
    # Attach accurate timestamp metadata to every chunk.
    for chunk in chunks:

        chunk_start = chunk.metadata.get("start_index", 0)

        # Find the most recent timestamp before the chunk starts.
        previous_matches = list(
            TIMESTAMP_PATTERN.finditer(
                transcript,
                0,
                chunk_start
            )
        )

        if previous_matches:
            match = previous_matches[-1]
        else:
            # If no previous timestamp exists, use the first
            # timestamp inside the chunk, if available.
            match = TIMESTAMP_PATTERN.search(chunk.page_content)

        if match:
            minutes, seconds = map(int, match.groups())

            chunk.metadata["start_seconds"] = (
                minutes * 60 + seconds
            )

            chunk.metadata["timestamp"] = (
                f"{minutes:02d}:{seconds:02d}"
            )

        else:
            chunk.metadata["start_seconds"] = None
            chunk.metadata["timestamp"] = None


    store = FAISS.from_documents(
        chunks,
        embeddings
    )
    # Build BM25 keyword index.
    bm25_retriever = BM25Retriever.from_documents(
        chunks,
        k=20
    )

    return store, chunks, bm25_retriever
