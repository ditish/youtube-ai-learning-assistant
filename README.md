# YouTube Learning Assistant — Advanced Multilingual RAG System

An AI-powered YouTube learning assistant that transforms video transcripts into searchable, conversational learning resources. Ask questions about a YouTube video in English, Nepali, Hindi, or mixed-language text and retrieve relevant information with contextual evidence.

This project goes beyond a basic Retrieval-Augmented Generation (RAG) pipeline. It implements an advanced retrieval architecture combining **multilingual dense retrieval, BM25 sparse retrieval, Reciprocal Rank Fusion (RRF), cross-encoder reranking, segment-aware chunking, and experimental query rewriting**.

The system is actively evolving, with further improvements planned to make retrieval more accurate, reliable, and context-aware.

---

## Table of Contents

- [Project Overview](#project-overview)
- [Key Features](#key-features)
- [System Architecture](#system-architecture)
- [RAG Pipeline](#rag-pipeline)
  - [1. YouTube Transcript Ingestion](#1-youtube-transcript-ingestion)
  - [2. Segment-Aware Chunking](#2-segment-aware-chunking)
  - [3. Multilingual Embedding Generation](#3-multilingual-embedding-generation)
  - [4. Hybrid Retrieval](#4-hybrid-retrieval)
  - [5. Reciprocal Rank Fusion](#5-reciprocal-rank-fusion)
  - [6. Cross-Encoder Reranking](#6-cross-encoder-reranking)
  - [7. Context Construction and Answer Generation](#7-context-construction-and-answer-generation)
- [Query Rewriting](#query-rewriting)
- [Retrieval Evaluation](#retrieval-evaluation)
- [Technology Stack](#technology-stack)
- [Project Structure](#project-structure)
- [Future Improvements](#future-improvements)
- [Getting Started](#getting-started)
- [Project Status](#project-status)

---

## Project Overview

Traditional YouTube summarization tools generally provide a single summary or rely on limited keyword-based searching.

The YouTube Learning Assistant takes a different approach.

It processes a video's transcript, converts it into searchable chunks, indexes those chunks, and retrieves relevant passages when a user asks a question.

Instead of searching through the entire transcript for every question, the system uses a multi-stage retrieval pipeline to identify the most relevant information before generating an answer.

The application is designed to support:

- Questions about specific statements, people, concepts, and events in a video.
- General questions about the overall video.
- Multilingual questions in English, Nepali, and Hindi.
- Code-mixed and natural-language queries.
- Contextual retrieval with timestamp information.
- Conversational learning based on video content.

**Core objective:** Build a modular, multilingual RAG system that focuses on retrieval quality rather than simply connecting an LLM to a vector database.

---

## Key Features

### Multilingual Question Answering

- Supports English, Nepali, and Hindi queries.
- Designed to handle code-mixed questions.
- Uses multilingual embeddings for cross-language semantic retrieval.
- Supports natural-language questions rather than requiring exact transcript keywords.

### Advanced Hybrid Retrieval

- Dense semantic retrieval using multilingual embeddings.
- Sparse keyword retrieval using BM25.
- Reciprocal Rank Fusion to combine retrieval results.
- Candidate retrieval followed by reranking.

### Segment-Aware Chunking

- Uses transcript segment boundaries when constructing chunks.
- Preserves timestamp information.
- Maintains contextual overlap between chunks.
- Retains chunk metadata for retrieval and evidence mapping.

### Cross-Encoder Reranking

- Reranks the initial retrieval candidates according to their relevance to the original user question.
- Uses a multilingual reranking model.
- Reduces the impact of irrelevant passages returned by the initial retrieval stages.

### Query Rewriting

- Uses an LLM to convert user questions into search-friendly queries.
- Preserves the original question for reranking and answer generation.
- Includes fallback to the original question if rewriting fails.
- Evaluated experimentally against original-query retrieval.

### Video-Based Learning Resources

- Retrieves relevant passages from loaded video transcripts.
- Maintains timestamp information for retrieved content.
- Includes backend functionality for video retrieval, moment validation, PDF context, and PDF generation.

---

## System Architecture

The system separates transcript processing, retrieval, and answer generation into distinct stages.

```mermaid
flowchart TD
    A[YouTube Video URL] --> B[Transcript Ingestion]
    B --> C[Transcript Segmentation]
    C --> D[Segment-Aware Chunking]
    D --> E[Multilingual Embeddings]
    E --> F[FAISS Vector Index]
    D --> G[BM25 Index]

    H[User Question] --> I[Optional Query Rewriting]
    I --> J[Hybrid Retrieval]
    F --> J
    G --> J

    J --> K[Candidate Passages]
    K --> L[Reciprocal Rank Fusion]
    L --> M[Cross-Encoder Reranking]
    M --> N[Top Relevant Passages]
    N --> O[Context Construction]
    O --> P[LLM Answer Generation]
    P --> Q[Answer to User]
```

The architecture uses a multi-stage retrieval process:

1. Generate dense and sparse retrieval results independently.
2. Combine their rankings using RRF.
3. Select candidate passages.
4. Rerank candidates using the original question.
5. Construct the final context for answer generation.

This separation makes individual components easier to evaluate, optimize, and replace.

---

## RAG Pipeline

### 1. YouTube Transcript Ingestion

The pipeline starts with a YouTube video URL or video ID.

The backend extracts the video ID and retrieves the available transcript using `youtube-transcript-api`.

Transcript metadata can also be retrieved using `yt-dlp`, with an oEmbed fallback where applicable.

The ingestion stage prepares the transcript for subsequent processing.

The system maintains video-specific retrieval data so that questions can be associated with the correct video.

### 2. Segment-Aware Chunking

Chunking is an important part of retrieval quality.

Rather than treating the transcript as one large document, the system constructs smaller chunks using transcript segment boundaries.

The current chunking configuration includes:

| Parameter | Configuration |
|---|---:|
| Chunk size | 1000 characters |
| Chunk overlap | 200 characters |
| Chunking strategy | Segment-aware |
| Timestamp metadata | Preserved |

Each chunk maintains relevant metadata, including:

- Chunk content.
- Start timestamp.
- End timestamp.
- Chunk identification information.

Segment-aware chunking helps preserve the relationship between transcript content and its position in the original video.

A recursive character-based chunking implementation was also retained for comparison during development.

### 3. Multilingual Embedding Generation

The system uses:

**Model:** `intfloat/multilingual-e5-small`

This embedding model converts transcript passages and user queries into numerical vector representations.

The embedding pipeline uses the appropriate prefixes:

- `passage:` for transcript chunks.
- `query:` for user questions.

Embeddings are normalized before retrieval.

The model produces 384-dimensional vectors and supports multilingual semantic representation.

This enables the system to retrieve semantically relevant content even when the wording of a question differs from the transcript.

### 4. Hybrid Retrieval

A major part of this project's architecture is hybrid retrieval.

Instead of relying exclusively on vector similarity, the system combines two retrieval approaches.

**Dense retrieval — FAISS**

FAISS is used for vector similarity search.

It identifies passages based on semantic similarity between the question embedding and transcript chunk embeddings.

This helps retrieve conceptually relevant information even when the same words are not used.

**Sparse retrieval — BM25**

BM25 identifies relevant passages using keyword-based matching.

It is particularly useful when queries contain:

- Specific names.
- Technical terms.
- Important keywords.
- Exact phrases.
- Distinctive entities.

**Why hybrid retrieval?**

Dense retrieval understands semantic relationships, while BM25 provides lexical matching.

Combining both approaches helps reduce the limitations of relying on only one retrieval method.

### 5. Reciprocal Rank Fusion (RRF)

The system combines dense and sparse retrieval results using Reciprocal Rank Fusion.

RRF combines rankings rather than directly comparing scores produced by different retrieval systems.

The general formula is:

\[
RRF(d)=\sum_{r \in R}\frac{1}{k+rank_r(d)}
\]

Where:

- \(d\) represents a retrieved document or chunk.
- \(R\) represents the collection of retrieval rankings.
- \(rank_r(d)\) is the position of the document in a particular ranking.
- \(k\) is a ranking constant.

The resulting ranking combines evidence from both retrieval approaches.

This provides a unified candidate list for the next stage.

### 6. Cross-Encoder Reranking

Initial retrieval is designed to find a broad set of potentially relevant passages.

However, the initial ranking is not necessarily the best ranking for the user's exact question.

To improve relevance, the system applies a separate reranking stage.

**Reranker:** Horizon multilingual reranker (ONNX)

Current retrieval configuration:

| Parameter | Value |
|---|---:|
| Candidate retrieval | Top 20 |
| Reranked results | Top 6 |
| Execution | ONNX CPU |

The reranker evaluates the relationship between the original user question and each retrieved passage.

This is important because query rewriting is used only for the retrieval query. The original question is retained for reranking.

The final six passages are selected based on reranking relevance.

### 7. Context Construction and Answer Generation

After reranking, the system constructs the context from the selected passages.

The original user question and retrieved transcript context are passed to the answer-generation stage.

The frontend uses Puter.js to access the selected LLM.

This separation allows retrieval and generation to operate as distinct components.

The LLM generates an answer based on the retrieved context rather than requiring the entire transcript to be included in every request.

---

## Query Rewriting

Query rewriting is implemented as an additional retrieval enhancement.

The purpose is to transform a user's original question into a concise, search-friendly query without changing its meaning.

For example:

**Original question:**

"According to Mel, what are the three things a person can control?"

**Rewritten search query:**

"Mel three things a person can control"

The rewritten query is used for hybrid retrieval.

Importantly:

- The original question is retained for cross-encoder reranking.
- The original question is retained for answer generation.
- If rewriting fails or produces an empty result, the original question is used.

### Query Rewriting Evaluation

Rather than assuming that query rewriting improves retrieval, it was evaluated against the original-query baseline.

The experiment used:

- Three evaluation videos.
- English, Hindi, and Nepali.
- Twelve evaluation questions.
- Manually reviewed ground-truth relevant chunk IDs.
- Recall@6, Precision@6, and MRR@6.

**Experimental results**

| Metric | Original Query | Rewritten Query |
|---|---:|---:|
| Recall@6 | 0.5417 | 0.5417 |
| Precision@6 | 0.3056 | 0.3056 |
| MRR@6 | 0.6278 | 0.6319 |

The experiment showed no improvement in average Recall@6 or Precision@6, while MRR@6 showed a very small increase.

The experiment also showed that six questions had different retrieved chunk lists, while six produced identical retrieval lists.

**Interpretation:** Query rewriting is implemented and experimentally evaluated, but the current experiment does not demonstrate a meaningful improvement in overall retrieval quality.

This evaluation is a small pilot, not evidence of general performance across all videos and languages.

---

## Retrieval Evaluation

Retrieval quality is evaluated independently from answer generation.

This is important because a system can produce fluent answers while retrieving incorrect or incomplete evidence.

The evaluation framework includes:

| Metric | Purpose |
|---|---|
| Recall@6 | Measures how many relevant chunks appear in the top six results. |
| Precision@6 | Measures the proportion of top-six results that are relevant. |
| MRR@6 | Measures how highly the first relevant result is ranked. |
| Retrieval latency | Measures the time taken by the retrieval request. |

### Ground-Truth Evaluation Dataset

The evaluation dataset contains:

- Three YouTube videos.
- Three languages.
- Twelve questions.
- Manually reviewed relevant chunk mappings.

Relevant chunk IDs are mapped against the corresponding video chunk inventory.

The evaluation scripts also check that retrieved passages can be mapped back to their original chunks.

This makes it possible to compare retrieval approaches under the same evaluation conditions.

### Reproducibility

The evaluation scripts and experiment outputs are maintained in:

`backend/evaluation/`

This includes:

- Evaluation questions.
- Chunk inventory.
- Ground-truth mappings.
- Original-query baseline results.
- Rewritten-query results.
- Query rewriting comparison report.

The purpose is to make retrieval improvements measurable rather than relying only on subjective chatbot responses.

---

## Technology Stack

| Component | Technology |
|---|---|
| Frontend | React |
| Frontend tooling | Vite |
| Backend | Python, FastAPI |
| Transcript extraction | youtube-transcript-api |
| Video metadata | yt-dlp, YouTube oEmbed |
| Embedding model | multilingual-e5-small |
| Vector search | FAISS |
| Sparse retrieval | BM25 |
| Retrieval fusion | Reciprocal Rank Fusion |
| Reranking | Horizon multilingual reranker |
| Reranker execution | ONNX Runtime |
| Answer generation | Puter.js LLM integration |
| Evaluation | Python, JSON-based evaluation scripts |

---

## Project Structure

The project is organized into separate frontend, backend, and evaluation components.

```text
youtube/
│
├── backend/
│   ├── server.py
│   ├── schemas.py
│   │
│   └── evaluation/
│       │
│       ├── test_dataset.json
│       ├── chunk_inventory.json
│       ├── ground_truth.json
│       │
│       ├── english_transcripts.txt
│       ├── hindi_transcripts.txt
│       ├── nepali_transcripts.txt
│       │
│       ├── build_ground_truth.py
│       ├── update_ground_truth.py
│       ├── validate_ground_truth.py
│       ├── validate_final_ground_truth.py
│       │
│       ├── inspect_chunks.py
│       ├── inspect_inventory.py
│       ├── test_chunking.py
│       ├── test_chunking_comparison.py
│       │
│       ├── test_embeeding.py
│       │
│       ├── test_retrieval.py
│       ├── test_horizon_inference.py
│       ├── test_horizon_multilingual.py
│       ├── inspect_reranker.py
│       │
│       ├── run_retrieval_evaluation.py
│       ├── run_rewritten_query_evaluation.py
│       ├── compare_query_rewriting.py
│       │
│       ├── rewritten_queries.json
│       ├── retrieval_baseline.txt
│       ├── retrieval_evaluation.json
│       ├── validation_output.txt
│       ├── n retrieval_evaluation.json
│       │
│       └── results/
│           ├── original_query_baseline.json
│           ├── rewritten_query_evaluation.json
│           └── query_rewriting_comparison.json
│
├── frontend/
│   └── youtube-learning-assistant/
│       ├── src/
│       │   ├── App.jsx
│       │   └── ...
│       └── ...
│
└── README.md
```

The backend is responsible for transcript ingestion, chunking, embedding generation, indexing, retrieval, reranking, and supporting API operations.

The frontend provides the user interface, question submission, and LLM integration.

---

## Future Improvements

This project is intentionally designed as an evolving RAG system. Several improvements remain planned.

The following are future development goals, not features claimed as fully implemented.

### 1. Corrective RAG (CRAG)

Implement Corrective RAG to evaluate the relevance and quality of retrieved documents before answer generation.

Potential improvements include:

- Assessing retrieved document relevance.
- Detecting insufficient or unreliable retrieval results.
- Triggering alternative retrieval strategies when necessary.
- Improving answer reliability when the initial retrieval is weak.

### 2. Retrieval Quality Improvements

Continue improving retrieval quality through controlled experiments.

Potential directions:

- Optimize dense and sparse retrieval.
- Experiment with different RRF configurations.
- Evaluate alternative multilingual embedding models.
- Experiment with candidate counts and reranking strategies.
- Improve retrieval for difficult Hindi and Nepali questions.

### 3. Better Query Understanding

Improve understanding of multilingual, code-mixed, ambiguous, and conversational questions.

Potential directions:

- Better intent classification.
- Improved query rewriting.
- Language-aware retrieval strategies.
- Handling follow-up questions and conversational context.

### 4. Retrieval Confidence and Fallback

Introduce a retrieval-confidence mechanism to detect when the retrieved context is insufficient.

Possible behavior:

- Request additional retrieval.
- Trigger corrective retrieval.
- Avoid generating unsupported answers.
- Clearly communicate when the video does not contain enough information.

### 5. Answer Quality Evaluation

Extend the current retrieval-only evaluation framework to evaluate generated answers.

Potential metrics:

- Answer correctness.
- Faithfulness to retrieved evidence.
- Context relevance.
- Citation accuracy.
- Timestamp accuracy.
- Multilingual answer quality.

### 6. Performance Optimization

Continue optimizing the system for efficient execution on resource-constrained hardware.

Potential directions:

- Reduce embedding and reranking latency.
- Improve caching.
- Optimize transcript processing.
- Evaluate lightweight models.
- Improve concurrent video handling.

### 7. Advanced Learning Features

Further develop the learning experience through:

- Improved PDF study notes.
- Topic-based learning materials.
- Better timestamp navigation.
- Follow-up question generation.
- More advanced video moment discovery.

---

## Getting Started

### Prerequisites

- Python 3.11 or a compatible Python version.
- Node.js and npm.
- Git.
- A Puter.js-compatible browser environment.
- Internet access for transcript extraction and online LLM services.

### Clone the Repository

```bash
git clone <https://github.com/ditish/youtube-ai-learning-assistant.git>
cd youtube
```

### Backend Setup

```bash
cd backend

python -m venv venv
```

Activate the virtual environment.

Windows PowerShell:

```powershell
.\venv\Scripts\Activate.ps1
```

Install the backend dependencies:

```bash
pip install -r requirements.txt
```

Start the backend:

```bash
py server.py
```

### Frontend Setup

Open another terminal:

```bash
cd frontend/youtube-learning-assistant

npm install
npm run dev
```

Open the local frontend URL displayed by Vite.

*Note: The backend and frontend dependency files should reflect the actual dependencies and configuration in the repository.*

---

## Project Status

<badge>Actively developing</badge>

The project has progressed beyond a basic vector-search RAG implementation.

**Currently implemented:**

- YouTube transcript ingestion.
- Segment-aware chunking.
- Multilingual embedding generation.
- FAISS-based dense retrieval.
- BM25 sparse retrieval.
- Reciprocal Rank Fusion.
- Multilingual cross-encoder reranking.
- Query rewriting with fallback.
- Original-versus-rewritten retrieval evaluation.
- Timestamp and chunk metadata handling.
- LLM-based answer generation through Puter.js.

**Planned for future development:**

- Corrective RAG (CRAG).
- Improved retrieval confidence and fallback.
- More extensive multilingual evaluation.
- Answer faithfulness and citation evaluation.
- Further retrieval and performance optimization.

---

## What This Project Demonstrates

This project explores the engineering challenges involved in building a practical RAG application.

It demonstrates work across:

- Document and transcript ingestion.
- Chunking strategy design.
- Multilingual semantic embeddings.
- Dense and sparse information retrieval.
- Hybrid retrieval and ranking fusion.
- Cross-encoder reranking.
- LLM-based query transformation.
- Retrieval evaluation using ground truth.
- Modular backend and frontend architecture.
- Iterative experimentation and performance analysis.

The central idea is simple: **A good RAG system is not just about choosing an LLM. It is about building, evaluating, and continuously improving the entire retrieval pipeline.**

This project is an ongoing exploration of how advanced RAG techniques can make video-based learning more accurate, useful, and accessible across languages.

---

**Built as an evolving project in Advanced Retrieval-Augmented Generation (RAG).**
