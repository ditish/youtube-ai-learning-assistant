import json
import requests
import time
from pathlib import Path
from collections import defaultdict


# --------------------------------------------------
# Configuration
# --------------------------------------------------

BASE_URL = "http://localhost:8000"

EVALUATION_DIR = Path(__file__).parent
GROUND_TRUTH_FILE = EVALUATION_DIR / "ground_truth.json"
CHUNK_INVENTORY_FILE = EVALUATION_DIR / "chunk_inventory.json"
REWRITTEN_QUERY_FILE = EVALUATION_DIR / "rewritten_queries.json"

RESULTS_DIR = EVALUATION_DIR / "results"
RESULTS_DIR.mkdir(exist_ok=True)
 
# --------------------------------------------------
# Load evaluation data
# --------------------------------------------------

def load_json(file_path):
    if not file_path.exists():
        raise FileNotFoundError(
            f"Required file not found: {file_path}"
        )

    with open(file_path, "r", encoding="utf-8") as file:
        return json.load(file)


def load_evaluation_data():
    rewritten_data = load_json(REWRITTEN_QUERY_FILE)
    chunk_inventory = load_json(CHUNK_INVENTORY_FILE)

    print("Rewritten queries loaded successfully.")
    print("Chunk inventory loaded successfully.")

    return rewritten_data, chunk_inventory


# --------------------------------------------------
# Backend API helpers
# --------------------------------------------------

def load_video(video_id):
    response = requests.post(
        f"{BASE_URL}/load",
        json={"video": video_id},
        timeout=300
    )

    response.raise_for_status()
    return response.json()


def retrieve_passages(video_id, question, search_query=None):
    payload = {
        "video_id": video_id,
        "question": question,
    }

    if search_query:
        payload["search_query"] = search_query

    response = requests.post(
        f"{BASE_URL}/retrieve",
        json=payload,
        timeout=120
    )

    response.raise_for_status()
    return response.json()
 
# --------------------------------------------------
# Map retrieved passages to original chunk IDs
# --------------------------------------------------

def map_passages_to_chunk_ids(passages, language_chunks):

    # Index original chunks by their starting timestamp.
    chunks_by_start = {}

    for chunk in language_chunks:
        start = round(float(chunk["start_seconds"]), 3)
        chunks_by_start.setdefault(start, []).append(chunk)

    retrieved_chunk_ids = []
    unmatched_passages = []

    for passage in passages:

        passage_start = passage.get("start_seconds")

        if passage_start is None:
            unmatched_passages.append(passage)
            continue

        start = round(float(passage_start), 3)

        candidates = chunks_by_start.get(start, [])

        # Confirm the passage text matches the original chunk.
        matched_chunk = next(
            (
                chunk for chunk in candidates
                if chunk["page_content"] == passage["text"]
            ),
            None
        )

        if matched_chunk is None:
            unmatched_passages.append(passage)
            continue

        chunk_id = matched_chunk["chunk_id"]

        if chunk_id not in retrieved_chunk_ids:
            retrieved_chunk_ids.append(chunk_id)

    if unmatched_passages:
        print(
            f"Warning: {len(unmatched_passages)} passages "
            "could not be mapped to original chunks."
        )

    return retrieved_chunk_ids

# --------------------------------------------------
# Retrieval evaluation metrics
# --------------------------------------------------

def calculate_metrics(retrieved_chunk_ids, relevant_chunk_ids, k=6):

    retrieved = retrieved_chunk_ids[:k]

    retrieved_set = set(retrieved)
    relevant_set = set(relevant_chunk_ids)

    # Number of relevant chunks retrieved.
    relevant_retrieved = len(retrieved_set & relevant_set)

    # Recall@K: How many relevant chunks were retrieved?
    recall = (
        relevant_retrieved / len(relevant_set)
        if relevant_set else 0.0
    )

    # Precision@K: How many retrieved chunks were relevant?
    precision = relevant_retrieved / k if k else 0.0

    # MRR@K: Reciprocal rank of the first relevant result.
    reciprocal_rank = 0.0

    for rank, chunk_id in enumerate(retrieved, start=1):
        if chunk_id in relevant_set:
            reciprocal_rank = 1 / rank
            break

    return {
        "recall_at_6": round(recall, 4),
        "precision_at_6": round(precision, 4),
        "mrr_at_6": round(reciprocal_rank, 4),
        "relevant_retrieved": relevant_retrieved,
        "total_relevant": len(relevant_set),
    }

# --------------------------------------------------

if __name__ == "__main__":

    rewritten_data, chunk_inventory = load_evaluation_data()

    all_results = []
    loaded_videos = set()

    for question_data in rewritten_data["questions"]:

        language = question_data["language"]
        video_id = question_data["video_id"]
        question_id = question_data["question_id"]

        original_question = question_data["original_question"]
        rewritten_query = question_data["rewritten_query"]
        relevant_chunk_ids = question_data["relevant_chunk_ids"]

        print("\n" + "=" * 60)
        print(f"Question: {question_id}")
        print(f"Language: {language}")
        print(f"Original: {original_question}")
        print(f"Rewritten: {rewritten_query}")

        if video_id not in loaded_videos:
            print("\nLoading video...")
            print(load_video(video_id))
            loaded_videos.add(video_id)

        language_chunks = chunk_inventory[language]

        try:
            start_time = time.perf_counter()

            result = retrieve_passages(
                video_id,
                original_question,
                search_query=rewritten_query
            )

            latency = time.perf_counter() - start_time

            passages = result["passages"]

            retrieved_chunk_ids = map_passages_to_chunk_ids(
                passages,
                language_chunks
            )

            metrics = calculate_metrics(
                retrieved_chunk_ids,
                relevant_chunk_ids
            )

            question_result = {
                "question_id": question_id,
                "language": language,
                "video_id": video_id,
                "original_question": original_question,
                "rewritten_query": rewritten_query,
                "relevant_chunk_ids": relevant_chunk_ids,
                "retrieved_chunk_ids": retrieved_chunk_ids,
                "retrieved_passages": len(passages),
                "unmapped_passages": len(passages) - len(retrieved_chunk_ids),
                "latency_seconds": round(latency, 4),
                **metrics
            }

            all_results.append(question_result)

            print("\nRetrieval results:")
            print("Retrieved chunks:", retrieved_chunk_ids)
            print("Recall@6:", metrics["recall_at_6"])
            print("Precision@6:", metrics["precision_at_6"])
            print("MRR@6:", metrics["mrr_at_6"])
            print("Latency:", round(latency, 4), "seconds")

        except Exception as e:
            print(f"ERROR testing {question_id}: {e}")

    # ------------------------------------------
    # Calculate language-wise averages
    # ------------------------------------------

    language_summary = {}

    for language in ["English", "Hindi", "Nepali"]:

        language_results = [
            item for item in all_results
            if item["language"] == language
        ]

        if not language_results:
            continue

        count = len(language_results)

        language_summary[language] = {
            "questions_tested": count,
            "average_recall_at_6": round(
                sum(x["recall_at_6"] for x in language_results) / count, 4
            ),
            "average_precision_at_6": round(
                sum(x["precision_at_6"] for x in language_results) / count, 4
            ),
            "average_mrr_at_6": round(
                sum(x["mrr_at_6"] for x in language_results) / count, 4
            ),
            "average_latency_seconds": round(
                sum(x["latency_seconds"] for x in language_results) / count, 4
            )
        }

    # ------------------------------------------
    # Save evaluation results
    # ------------------------------------------

    output = {
        "experiment": "Rewritten Query Evaluation",
        "model": rewritten_data.get("model"),
        "total_questions": len(all_results),
        "language_summary": language_summary,
        "question_results": all_results
    }

    output_file = RESULTS_DIR / "rewritten_query_evaluation.json"

    with open(output_file, "w", encoding="utf-8") as file:
        json.dump(output, file, indent=4, ensure_ascii=False)

    print("\n" + "=" * 60)
    print("REWRITTEN QUERY EVALUATION SUMMARY")
    print("=" * 60)

    print("Questions successfully evaluated:", len(all_results))

    for language, summary in language_summary.items():
        print(f"\n{language}:")
        print("Questions:", summary["questions_tested"])
        print("Average Recall@6:", summary["average_recall_at_6"])
        print("Average Precision@6:", summary["average_precision_at_6"])
        print("Average MRR@6:", summary["average_mrr_at_6"])
        print("Average latency:", summary["average_latency_seconds"])

    print("\nResults saved to:", output_file)
