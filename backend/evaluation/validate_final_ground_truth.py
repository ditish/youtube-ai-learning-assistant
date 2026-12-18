
import json
from pathlib import Path

BASE_DIR = Path(__file__).parent

GROUND_TRUTH_PATH = BASE_DIR / "ground_truth.json"
INVENTORY_PATH = BASE_DIR / "chunk_inventory.json"

with open(GROUND_TRUTH_PATH, "r", encoding="utf-8") as file:
    ground_truth = json.load(file)

with open(INVENTORY_PATH, "r", encoding="utf-8") as file:
    inventory = json.load(file)

errors = []
total_questions = 0
total_relevant_chunks = 0

print("\nFINAL GROUND-TRUTH VALIDATION")
print("=" * 55)

for video in ground_truth["videos"]:
    language = video["language"]
    questions = video["questions"]

    # Get all available chunk IDs for this language
    available_ids = {
        chunk["chunk_id"]
        for chunk in inventory.get(language, [])
    }

    print(f"\n{language} | Video: {video['video_id']}")

    for question in questions:
        total_questions += 1

        question_id = question["id"]
        relevant_ids = question.get("relevant_chunk_ids", [])

        total_relevant_chunks += len(relevant_ids)

        if not relevant_ids:
            errors.append(f"{question_id}: No relevant chunk IDs.")

        invalid_ids = set(relevant_ids) - available_ids

        if invalid_ids:
            errors.append(
                f"{question_id}: Invalid chunk IDs: {sorted(invalid_ids)}"
            )
            status = "FAIL"
        else:
            status = "PASS"

        if len(relevant_ids) != len(set(relevant_ids)):
            errors.append(f"{question_id}: Duplicate chunk IDs.")

        print(
            f"{question_id} | "
            f"Relevant chunks: {len(relevant_ids)} | {status}"
        )

print("\n" + "=" * 55)
print(f"Total videos: {len(ground_truth['videos'])}")
print(f"Total questions: {total_questions}")
print(f"Total relevant chunk labels: {total_relevant_chunks}")

if errors:
    print("\nVALIDATION ERRORS:")
    for error in errors:
        print("-", error)
    print("\nVALIDATION FAILED.")
else:
    print("\nALL CHECKS PASSED.")
