
import json
from pathlib import Path
from collections import defaultdict


# --------------------------------------------------
# File paths
# --------------------------------------------------

EVALUATION_DIR = Path(__file__).resolve().parent
RESULTS_DIR = EVALUATION_DIR / "results"

BASELINE_FILE = RESULTS_DIR / "original_query_baseline.json"
REWRITTEN_FILE = RESULTS_DIR / "rewritten_query_evaluation.json"

OUTPUT_FILE = RESULTS_DIR / "query_rewriting_comparison.json"


# --------------------------------------------------
# Load evaluation results
# --------------------------------------------------

def load_json(path):
    with path.open("r", encoding="utf-8") as file:
        return json.load(file)


baseline = load_json(BASELINE_FILE)
rewritten = load_json(REWRITTEN_FILE)

baseline_results = baseline["question_results"]
rewritten_results = rewritten["question_results"]


# --------------------------------------------------
# Validate matching questions
# --------------------------------------------------

baseline_by_id = {
    item["question_id"]: item for item in baseline_results
}

rewritten_by_id = {
    item["question_id"]: item for item in rewritten_results
}

if len(baseline_by_id) != len(baseline_results):
    raise ValueError("Duplicate question IDs in baseline results.")

if len(rewritten_by_id) != len(rewritten_results):
    raise ValueError("Duplicate question IDs in rewritten results.")

if set(baseline_by_id) != set(rewritten_by_id):
    raise ValueError("Question IDs do not match between experiments.")

if len(baseline_by_id) != 12:
    raise ValueError(
        f"Expected 12 questions, found {len(baseline_by_id)}."
    )


# --------------------------------------------------
# Metric calculations
# --------------------------------------------------

METRICS = [
    "recall_at_6",
    "precision_at_6",
    "mrr_at_6",
    "latency_seconds",
]

QUALITY_METRICS = [
    "recall_at_6",
    "precision_at_6",
    "mrr_at_6",
]


def average_metrics(results):
    count = len(results)

    if count == 0:
        raise ValueError("Cannot calculate averages for empty results.")

    return {
        metric: round(
            sum(item[metric] for item in results) / count, 4
        )
        for metric in METRICS
    }


def compare_group(original, updated):
    original_avg = average_metrics(original)
    rewritten_avg = average_metrics(updated)

    return {
        "questions_tested": len(original),
        "original_query": original_avg,
        "rewritten_query": rewritten_avg,
        "change": {
            metric: round(
                rewritten_avg[metric] - original_avg[metric], 4
            )
            for metric in METRICS
        },
    }


# --------------------------------------------------
# Overall and per-language comparison
# --------------------------------------------------

language_groups = defaultdict(list)

for question_id in sorted(baseline_by_id):
    original = baseline_by_id[question_id]
    updated = rewritten_by_id[question_id]

    if original["language"] != updated["language"]:
        raise ValueError(
            f"Language mismatch for question {question_id}."
        )

    if original["relevant_chunk_ids"] != updated["relevant_chunk_ids"]:
        raise ValueError(
            f"Ground-truth mismatch for question {question_id}."
        )

    language_groups[original["language"]].append(question_id)


overall_comparison = compare_group(
    list(baseline_by_id.values()),
    list(rewritten_by_id.values()),
)

language_comparison = {}

for language, question_ids in sorted(language_groups.items()):
    language_comparison[language] = compare_group(
        [baseline_by_id[qid] for qid in question_ids],
        [rewritten_by_id[qid] for qid in question_ids],
    )


# --------------------------------------------------
# Per-question comparison
# --------------------------------------------------

question_comparisons = []

status_counts = {
    "improved": 0,
    "worsened": 0,
    "mixed": 0,
    "no_change": 0,
}

changed_retrieval_sets = 0

for question_id in sorted(baseline_by_id):
    original = baseline_by_id[question_id]
    updated = rewritten_by_id[question_id]

    metric_changes = {
        metric: round(
            updated[metric] - original[metric], 4
        )
        for metric in METRICS
    }

    quality_changes = [
        metric_changes[metric]
        for metric in QUALITY_METRICS
    ]

    has_positive = any(value > 0 for value in quality_changes)
    has_negative = any(value < 0 for value in quality_changes)

    if has_positive and has_negative:
        status = "mixed"
    elif has_positive:
        status = "improved"
    elif has_negative:
        status = "worsened"
    else:
        status = "no_change"

    status_counts[status] += 1

    retrieval_changed = (
        original["retrieved_chunk_ids"]
        != updated["retrieved_chunk_ids"]
    )

    if retrieval_changed:
        changed_retrieval_sets += 1

    question_comparisons.append({
        "question_id": question_id,
        "language": original["language"],
        "question": original.get(
            "question",
            updated.get("original_question")
        ),
        "rewritten_query": updated.get("rewritten_query"),
        "original_retrieved_chunk_ids": original[
            "retrieved_chunk_ids"
        ],
        "rewritten_retrieved_chunk_ids": updated[
            "retrieved_chunk_ids"
        ],
        "retrieval_set_changed": retrieval_changed,
        "original_metrics": {
            metric: original[metric] for metric in METRICS
        },
        "rewritten_metrics": {
            metric: updated[metric] for metric in METRICS
        },
        "metric_changes": metric_changes,
        "quality_status": status,
    })


# --------------------------------------------------
# Final conclusion
# --------------------------------------------------

overall_changes = overall_comparison["change"]

if all(overall_changes[m] == 0 for m in QUALITY_METRICS):
    conclusion = (
        "Query rewriting produced no change in average retrieval "
        "quality across the tested questions."
    )
elif (
    any(overall_changes[m] > 0 for m in QUALITY_METRICS)
    and not any(overall_changes[m] < 0 for m in QUALITY_METRICS)
):
    conclusion = (
        "Query rewriting improved or maintained all average "
        "retrieval quality metrics."
    )
elif (
    any(overall_changes[m] < 0 for m in QUALITY_METRICS)
    and not any(overall_changes[m] > 0 for m in QUALITY_METRICS)
):
    conclusion = (
        "Query rewriting reduced or maintained average "
        "retrieval quality metrics."
    )
else:
    conclusion = (
        "Query rewriting produced mixed changes in average "
        "retrieval quality."
    )


# --------------------------------------------------
# Build report
# --------------------------------------------------

report = {
    "experiment": "Original Query vs Rewritten Query Comparison",
    "total_questions": len(question_comparisons),
    "rewriting_model": rewritten.get("model"),
    "metrics": [
        "Recall@6",
        "Precision@6",
        "MRR@6",
        "Average retrieval latency",
    ],
    "overall_comparison": overall_comparison,
    "language_comparison": language_comparison,
    "question_level_comparison": question_comparisons,
    "retrieval_analysis": {
        "retrieval_sets_changed": changed_retrieval_sets,
        "retrieval_sets_unchanged": (
            len(question_comparisons) - changed_retrieval_sets
        ),
        "quality_status_counts": status_counts,
    },
    "conclusion": conclusion,
    "interpretation_notes": [
        "Positive quality metric changes indicate improvement.",
        "Negative quality metric changes indicate deterioration.",
        "Latency differences are descriptive and do not establish "
        "that query rewriting caused faster or slower retrieval.",
        "The experiment contains only 12 questions, so findings "
        "should be treated as preliminary.",
        "Both experiments use the same ground-truth chunk labels."
    ],
}


# --------------------------------------------------
# Save report
# --------------------------------------------------

with OUTPUT_FILE.open("w", encoding="utf-8") as file:
    json.dump(report, file, indent=4, ensure_ascii=False)


# --------------------------------------------------
# Display summary
# --------------------------------------------------

print("\nQUERY REWRITING COMPARISON")
print("=" * 65)

print("\nOVERALL METRICS")

for metric in METRICS:
    original_value = overall_comparison["original_query"][metric]
    rewritten_value = overall_comparison["rewritten_query"][metric]
    change = overall_comparison["change"][metric]

    print(
        f"{metric:20} "
        f"Original: {original_value:.4f} | "
        f"Rewritten: {rewritten_value:.4f} | "
        f"Change: {change:+.4f}"
    )

print("\nPER-LANGUAGE RESULTS")

for language, result in language_comparison.items():
    print(f"\n{language}")

    for metric in QUALITY_METRICS:
        print(
            f"  {metric}: "
            f"{result['original_query'][metric]:.4f} -> "
            f"{result['rewritten_query'][metric]:.4f} "
            f"({result['change'][metric]:+.4f})"
        )

print("\nQUESTION-LEVEL ANALYSIS")
print("Quality status:", status_counts)
print("Changed retrieval sets:", changed_retrieval_sets)
print("Unchanged retrieval sets:", 12 - changed_retrieval_sets)

print("\nCONCLUSION")
print(conclusion)

print("\nComparison report saved to:")
print(OUTPUT_FILE)
