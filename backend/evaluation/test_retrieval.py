
import json
import requests
import sys
from pathlib import Path


VIDEO_ID = "SI0_-7llgJo"
API_URL = "http://localhost:8000"

BASE_DIR = Path(__file__).resolve().parent
EVALUATION_FILE = BASE_DIR / "retrieval_evaluation.json"

with open(EVALUATION_FILE, "r", encoding="utf-8-sig") as file:
    evaluation_data = json.load(file)

print(f"Testing {len(evaluation_data)} questions")
print("=" * 70)
 # Load the video before testing retrieval
print("\nLoading video...")

load_response = requests.post(
    f"{API_URL}/load",
    json={"video": VIDEO_ID},
    timeout=300
)

if load_response.status_code != 200:
    print("Video loading failed:")
    print(load_response.text)
    raise SystemExit(1)

print("Video loaded successfully!")
print("=" * 70)

for index, item in enumerate(evaluation_data, start=1):
    question = item["question"]

    print(f"\nTEST {index}")
    print("Question:", question)
    print("Expected topics:", item["expected_topics"])

    try:
        response = requests.post(
            f"{API_URL}/retrieve",
            json={
                "video_id": VIDEO_ID,
                "question": question
            },
            timeout=180
        )

        if response.status_code != 200:
            print("HTTP Status:", response.status_code)
            print("Backend Error:", response.text)
            continue
        data = response.json()

        passages = data.get("passages", [])

        print(f"\nRetrieved passages: {len(passages)}")

        for passage in passages:
            print("\nPassage ID:", passage.get("id"))
            print("Timestamp:", passage.get("timestamp"))
            print("Text:", passage.get("text", ""))

    except requests.RequestException as error:
        print("Retrieval failed:", error)

    print("\n" + "-" * 70)
