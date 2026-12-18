
import json
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent

DATASET_PATH = BASE_DIR / "test_dataset.json"
INVENTORY_PATH = BASE_DIR / "chunk_inventory.json"
OUTPUT_PATH = BASE_DIR / "ground_truth.json"


def timestamp_to_seconds(timestamp):
    """Convert MM:SS or HH:MM:SS into seconds."""
    parts = [int(part) for part in timestamp.split(":")]

    if len(parts) == 2:
        minutes, seconds = parts
        return minutes * 60 + seconds

    if len(parts) == 3:
        hours, minutes, seconds = parts
        return hours * 3600 + minutes * 60 + seconds

    raise ValueError(f"Invalid timestamp: {timestamp}")



def find_relevant_chunks(evidence, chunks):
    """Find chunks overlapping each evidence interval."""

    relevant_chunks = {}

    for window in evidence:
        evidence_start = timestamp_to_seconds(window["start"])
        evidence_end = timestamp_to_seconds(window["end"])

        for chunk in chunks:
            chunk_start = float(chunk["start_seconds"])
            chunk_end = float(chunk["end_seconds"])

            overlap = min(chunk_end, evidence_end) - max(
                chunk_start, evidence_start
            )

            if overlap <= 0:
                continue

            chunk_id = chunk["chunk_id"]

            if chunk_id not in relevant_chunks:
                relevant_chunks[chunk_id] = {
                    "chunk_id": chunk_id,
                    "overlap_seconds": 0,
                    "evidence_windows": []
                }

            relevant_chunks[chunk_id]["overlap_seconds"] += overlap

            window_label = (
                f'{window["start"]}-{window["end"]}'
            )

            if window_label not in relevant_chunks[chunk_id]["evidence_windows"]:
                relevant_chunks[chunk_id]["evidence_windows"].append(
                    window_label
                )

    results = list(relevant_chunks.values())

    for item in results:
        item["overlap_seconds"] = round(
            item["overlap_seconds"], 2
        )

    return sorted(
        results,
        key=lambda item: item["chunk_id"]
    )


def main():
    with open(DATASET_PATH, "r", encoding="utf-8") as f:
        dataset = json.load(f)

    with open(INVENTORY_PATH, "r", encoding="utf-8") as f:
        inventory = json.load(f)

    ground_truth = {
        "dataset_name": dataset.get("dataset_name"),
        "version": "1.0",
        "mapping_method": "timestamp_overlap",
        "videos": []
    }

    total_questions = 0
    questions_without_chunks = []

    for video in dataset["videos"]:
        language = video["language"]
        video_id = video["video_id"]

        chunks = inventory.get(language)

        if chunks is None:
            raise ValueError(
                f"No chunk inventory found for {language}"
            )

        print(f"\nProcessing {language}: {video_id}")
        print(f"Available chunks: {len(chunks)}")

        video_result = {
            "language": language,
            "video_id": video_id,
            "questions": []
        }

        for question in video["questions"]:
            total_questions += 1

            evidence = question.get("evidence", [])

            relevant_chunks = find_relevant_chunks(
                evidence,
                chunks
            )

            relevant_ids = [
                item["chunk_id"] for item in relevant_chunks
            ]

            result = {
                "id": question["id"],
                "type": question["type"],
                "question": question["question"],
                "expected_answer": question["expected_answer"],
                "evidence": evidence,
                "relevant_chunk_ids": relevant_ids,
                "chunk_details": relevant_chunks,
                "relevance_criteria": question.get(
                    "relevance_criteria", ""
                )
            }

            video_result["questions"].append(result)

            print(
                f'  {question["id"]}: '
                f'{len(relevant_ids)} relevant chunks '
                f'{relevant_ids}'
            )

            if not relevant_ids:
                questions_without_chunks.append(question["id"])

        ground_truth["videos"].append(video_result)

    with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
        json.dump(
            ground_truth,
            f,
            ensure_ascii=False,
            indent=2
        )

    print("\n" + "=" * 50)
    print("GROUND-TRUTH MAPPING COMPLETE")
    print("=" * 50)
    print(f"Total questions: {total_questions}")
    print(
        f"Questions without matching chunks: "
        f"{len(questions_without_chunks)}"
    )

    if questions_without_chunks:
        print("Questions requiring inspection:")
        for question_id in questions_without_chunks:
            print(" -", question_id)

    print(f"\nSaved to: {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
