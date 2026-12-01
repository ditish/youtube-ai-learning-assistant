"""YouTube transcript ingestion, chunking, embedding and FAISS indexing."""
import re
from fastapi import HTTPException
from youtube_transcript_api import YouTubeTranscriptApi, TranscriptsDisabled
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_community.vectorstores import FAISS
from utils import build_timestamped_transcript

TIMESTAMP_PATTERN = re.compile(r"\\[(\\d{2}):(\\d{2})\\]")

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

def build_store(video_id: str, embeddings):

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
