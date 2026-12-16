"""Shared transcript and formatting utilities."""
import re
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter

def extract_video_id(value: str) -> str:

    match = re.search(
        r"(?:v=|youtu\.be/|embed/|shorts/)([A-Za-z0-9_-]{11})",
        value
    )

    return match.group(1) if match else value.strip()

def seconds_to_timestamp(seconds: float) -> str:

    total = max(0, int(seconds))

    minutes, secs = divmod(total, 60)

    return f"{minutes:02d}:{secs:02d}"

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

def build_segment_aware_chunks(
    fetched,
    chunk_size=1000,
    chunk_overlap=200
):
    """
    Build chunks from complete YouTube transcript segments.

    Preserves timestamps and adds start/end metadata.
    """

    segments = []

    # 1. Prepare transcript segments.
    for segment in fetched:
        text = segment.text.strip()

        if not text:
            continue

        start_seconds = float(segment.start)
        duration = float(getattr(segment, "duration", 0) or 0)
        end_seconds = start_seconds + duration

        timestamp = seconds_to_timestamp(start_seconds)

        segments.append({
            "text": f"[{timestamp}] {text}",
            "start_seconds": start_seconds,
            "end_seconds": end_seconds,
        })

    if not segments:
        return []

    chunks = []
    current_segments = []
    current_length = 0

    # 2. Combine complete segments into chunks.
    for segment in segments:
        segment_length = len(segment["text"]) + 1

        if (
            current_segments
            and current_length + segment_length > chunk_size
        ):
            chunks.append(current_segments)

            # 3. Preserve overlap using complete segments.
            overlap_segments = []
            overlap_length = 0

            for previous in reversed(current_segments):
                previous_length = len(previous["text"]) + 1

                if overlap_length + previous_length > chunk_overlap:
                    break

                overlap_segments.insert(0, previous)
                overlap_length += previous_length

            current_segments = overlap_segments
            current_length = overlap_length

        current_segments.append(segment)
        current_length += segment_length

    # 4. Add the final chunk.
    if current_segments:
        chunks.append(current_segments)

    # 5. Convert chunks into LangChain Documents.
    documents = []

    for index, chunk_segments in enumerate(chunks):

        first_segment = chunk_segments[0]
        last_segment = chunk_segments[-1]

        page_content = "\n".join(
            segment["text"]
            for segment in chunk_segments
        )

        start_seconds = first_segment["start_seconds"]
        end_seconds = last_segment["end_seconds"]

        documents.append(
            Document(
                page_content=page_content,
                metadata={
                    "chunk_id": index,
                    "start_seconds": start_seconds,
                    "end_seconds": end_seconds,
                    "timestamp": seconds_to_timestamp(start_seconds),
                    "end_timestamp": seconds_to_timestamp(end_seconds),
                }
            )
        )

    return documents
 
def build_recursive_chunks(
    fetched,
    chunk_size=1000,
    chunk_overlap=200
):
    """
    Reproduce the previous RecursiveCharacterTextSplitter
    approach for controlled retrieval evaluation.
    """

    # Build the same timestamped transcript used previously.
    transcript = build_timestamped_transcript(fetched)

    if not transcript:
        return []

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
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

    # Split transcript into documents.
    documents = splitter.create_documents([transcript])

    timestamp_pattern = re.compile(
        r"\[(\d{2}):(\d{2})\]"
    )

    for index, doc in enumerate(documents):

        timestamps = timestamp_pattern.findall(
            doc.page_content
        )

        if not timestamps:
            continue

        first_minutes, first_seconds = map(
            int, timestamps[0]
        )

        last_minutes, last_seconds = map(
            int, timestamps[-1]
        )

        start_seconds = first_minutes * 60 + first_seconds
        end_seconds = last_minutes * 60 + last_seconds

        doc.metadata.update({
            "chunk_id": index,
            "start_seconds": start_seconds,
            "end_seconds": end_seconds,
            "timestamp": seconds_to_timestamp(start_seconds),
            "end_timestamp": seconds_to_timestamp(end_seconds)
        })

    return documents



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

