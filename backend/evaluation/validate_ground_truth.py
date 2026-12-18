
import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

with open(BASE_DIR / "ground_truth.json", "r", encoding="utf-8") as f:
    ground_truth = json.load(f)

with open(BASE_DIR / "chunk_inventory.json", "r", encoding="utf-8") as f:
    inventory = json.load(f)

for video in ground_truth["videos"]:
    language = video["language"]
    chunks = {
        chunk["chunk_id"]: chunk
        for chunk in inventory[language]
    }

    print("\n" + "=" * 80)
    print(f"LANGUAGE: {language}")
    print("=" * 80)

    for question in video["questions"]:
        print("\n" + "-" * 80)
        print(f'QUESTION: {question["id"]}')
        print(question["question"])
        print("\nEXPECTED ANSWER:")
        print(question["expected_answer"])

        print("\nEXPECTED EVIDENCE:")
        for evidence in question["evidence"]:
            print(
                f'{evidence["start"]} - {evidence["end"]}'
            )

        print("\nMAPPED CHUNKS:")

        for chunk_id in question["relevant_chunk_ids"]:
            chunk = chunks[chunk_id]

            print(
                f'\nChunk {chunk_id} '
                f'({chunk["timestamp"]} - {chunk["end_timestamp"]})'
            )
            print(chunk["page_content"])

print("\nGROUND-TRUTH VALIDATION INSPECTION COMPLETE")
