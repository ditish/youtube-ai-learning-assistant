"""Shared transcript and formatting utilities."""
import re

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

