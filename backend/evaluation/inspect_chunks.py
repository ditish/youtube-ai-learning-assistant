
import json
import os
import sys

print("Starting evaluation script...", flush=True)

# Add backend directory to Python path.
sys.path.insert(
    0,
    os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
)

print("Importing retrieval_service...", flush=True)
from retrieval_service import build_store

print("Importing config...", flush=True)
from config import embeddings

print("Imports completed successfully!", flush=True)


VIDEOS = {
    "English": "j1pKDa1sHqI",
    "Hindi": "m5VbK66a254",
    "Nepali": "OiPEKm0q71Y",
}

OUTPUT_DIR = os.path.dirname(os.path.abspath(__file__))


def main():
    all_chunks = {}

    for language, video_id in VIDEOS.items():

        print(
            f"\nProcessing {language}: {video_id}",
            flush=True
        )

        try:
            _, chunks, _ = build_store(video_id, embeddings)

            all_chunks[language] = []

            for chunk in chunks:
                all_chunks[language].append({
                    "chunk_id": chunk.metadata["chunk_id"],
                    "start_seconds": chunk.metadata["start_seconds"],
                    "end_seconds": chunk.metadata["end_seconds"],
                    "timestamp": chunk.metadata["timestamp"],
                    "end_timestamp": chunk.metadata["end_timestamp"],
                    "page_content": chunk.page_content,
                })

            print(f"Chunks found: {len(chunks)}", flush=True)

        except Exception as e:
            print(f"Could not process {language}: {e}", flush=True)
            all_chunks[language] = []
            continue

    output_path = os.path.join(
        OUTPUT_DIR,
        "chunk_inventory.json"
    )

    with open(output_path, "w", encoding="utf-8") as file:
        json.dump(
            all_chunks,
            file,
            ensure_ascii=False,
            indent=2
        )

    print(
        f"\nSaved chunk inventory: {output_path}",
        flush=True
    )


if __name__ == "__main__":
    main()
