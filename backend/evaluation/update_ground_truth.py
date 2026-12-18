
import json
from pathlib import Path

ground_truth_path = Path(__file__).with_name("ground_truth.json")

# Only the four mappings that need correction
CORRECTIONS = {
    "HI-03": [15, 16, 17],
    "HI-04": list(range(4, 21)),
    "NE-02": [15],
    "NE-04": [7, 8, 9, 10, 11, 12, 13, 14, 15, 60, 61, 62],
}

with open(ground_truth_path, "r", encoding="utf-8") as file:
    data = json.load(file)

updated = []

for video in data["videos"]:
    for question in video["questions"]:
        question_id = question["id"]

        if question_id in CORRECTIONS:
            question["relevant_chunk_ids"] = CORRECTIONS[question_id]
            updated.append(question_id)

missing = set(CORRECTIONS) - set(updated)

if missing:
    raise ValueError(f"Could not find question IDs: {sorted(missing)}")

with open(ground_truth_path, "w", encoding="utf-8") as file:
    json.dump(data, file, ensure_ascii=False, indent=2)

print("Ground truth updated successfully.")
print("Corrected mappings:", len(updated))

for question_id in updated:
    print(f"{question_id}: {CORRECTIONS[question_id]}")
