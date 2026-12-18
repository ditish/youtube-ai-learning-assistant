from youtube_transcript_api import YouTubeTranscriptApi
from utils import (
    build_recursive_chunks,
    build_segment_aware_chunks
)

VIDEO_ID = "i7l_wSgTOP0"

print("Fetching transcript...")

transcript_list = YouTubeTranscriptApi().list(VIDEO_ID)

supported = {"en", "hi", "ne"}

available = [
    t for t in transcript_list
    if t.language_code.split("-")[0] in supported
]

manual = [t for t in available if not t.is_generated]

selected = manual[0] if manual else available[0]

fetched = selected.fetch()

print(f"Transcript language: {selected.language}")

# Build both chunking strategies from the same transcript.
old_chunks = build_recursive_chunks(fetched)
new_chunks = build_segment_aware_chunks(fetched)

print("\n========== CHUNKING COMPARISON ==========")

print(f"Old recursive chunks: {len(old_chunks)}")
print(f"New segment-aware chunks: {len(new_chunks)}")

print("\n--- OLD: First chunk ---")
print(old_chunks[0].page_content[:500])
print("Metadata:", old_chunks[0].metadata)

print("\n--- NEW: First chunk ---")
print(new_chunks[0].page_content[:500])
print("Metadata:", new_chunks[0].metadata)
 
print("\n========== DETAILED COMPARISON ==========")

identical_chunks = sum(
    old.page_content == new.page_content
    for old, new in zip(old_chunks, new_chunks)
)

print(
    f"Identical chunks at matching positions: "
    f"{identical_chunks}/{min(len(old_chunks), len(new_chunks))}"
)

print("\nFirst 5 chunk lengths:")

for i in range(5):
    old = old_chunks[i]
    new = new_chunks[i]

    print(f"\nChunk {i + 1}")
    print(f"Old length: {len(old.page_content)}")
    print(f"New length: {len(new.page_content)}")
    print(f"Old timestamp: {old.metadata.get('timestamp')}")
    print(f"New timestamp: {new.metadata.get('timestamp')}")
    print(
        "Identical content:",
        old.page_content == new.page_content
    )

print("\nTotal characters:")
print(
    "Old:",
    sum(len(doc.page_content) for doc in old_chunks)
)
print(
    "New:",
    sum(len(doc.page_content) for doc in new_chunks)
)


print("\nComparison test completed.")
