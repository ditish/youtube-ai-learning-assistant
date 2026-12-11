# Horizon Multilingual Reranker Evaluation

## Overview

This document records the initial integration checks and a real retrieval example for the Horizon multilingual reranker used in the YouTube Learning Assistant.

The reranker is integrated into the retrieval pipeline after hybrid retrieval (FAISS semantic search + BM25 keyword search with Reciprocal Rank Fusion). It scores the candidate transcript passages against the user's question and reorders them by relevance.

## Model and runtime

- **Model:** Horizon multilingual reranker
- **Format:** Quantized ONNX
- **Inference runtime:** ONNX Runtime
- **Execution provider:** CPU
- **Maximum input length:** 384 tokens
- **Configured CPU threads:** 2
- **Reranking flow:** Up to 20 hybrid-retrieval candidates are reranked; the top 6 are returned to the answer-generation stage.

The model is downloaded separately using `backend/download_reranker.py`. The model files are not committed to this repository; follow the project setup instructions and run the download script when preparing the backend environment.

## Multilingual sanity check

A small inference sanity check compared one relevant and one irrelevant passage for each language. The observed raw model scores were:

| Language | Relevant passage score | Irrelevant passage score |
|---|---:|---:|
| Nepali | 6.420447 | 0.485842 |
| Hindi | 5.661252 | -2.668496 |
| English | 5.687289 | -3.861922 |
| Romanized Nepali | 5.370706 | 1.576629 |

In all four test pairs, the relevant passage received the higher score.

**Important:** These values are raw reranker logits, not probabilities or percentages. They should only be compared within the same query/candidate-scoring context. This is a small sanity check, not a comprehensive multilingual benchmark.

## Real retrieval example

**User question:** “How does setting goals give you a purpose?”

The hybrid retriever returned 20 candidate transcript chunks. In the pre-reranking list, the most directly relevant passage appeared at **rank 13**.

That passage, around **35:01**, explains that having a purpose and a clear vision gives a person direction. With that direction, the goal can pull the person toward the work rather than requiring them to constantly force themselves through discipline or sacrifice.

After reranking, that same passage moved to **rank 1** among the six selected passages.

Other potentially useful passages were also promoted, including passages around:

- **30:23** — people lacking goals and direction.
- **48:47** — commitment to a goal and avoiding a fallback plan.
- **49:33** — belief in the goal and committing fully.

This example demonstrates that the reranker can move a directly relevant passage higher in the candidate list for this query.

## Current limitations

- The multilingual test contains only four small test pairs.
- The real retrieval example is one question from one video.
- The result does not establish a general accuracy improvement or a percentage gain.
- Some less relevant material can still appear in the final top-six results.
- Timestamp quality depends on transcript chunk metadata and must be validated separately.

## Next evaluation steps

To measure whether reranking consistently improves retrieval:

1. Build a held-out set of questions across English, Nepali, Hindi, and Romanized/code-mixed Nepali.
2. Label which transcript chunks genuinely answer each question.
3. Compare hybrid retrieval before reranking with the final reranked results.
4. Track metrics such as Recall@6, MRR@6, and nDCG@6.
5. Test across multiple videos and question types, including specific factual questions and broader conceptual questions.

Until that evaluation is complete, describe the current results as **promising preliminary checks**, not proof of a measured overall accuracy improvement.
