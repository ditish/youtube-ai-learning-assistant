
"""
Horizon multilingual reranking service.

Uses a local quantized ONNX model with CPU inference.
"""

from pathlib import Path

import numpy as np
import onnxruntime as ort
from tokenizers import Tokenizer


# Model paths
BASE_DIR = Path(__file__).resolve().parent

MODEL_DIR = BASE_DIR / "models" / "horizon-reranker"

ONNX_PATH = MODEL_DIR / "onnx" / "model_quantized.onnx"
TOKENIZER_PATH = MODEL_DIR / "tokenizer.json"

# Model settings
MAX_LENGTH = 384
CPU_THREADS = 2

# Lazy-loaded model objects
_tokenizer = None
_session = None


def load_reranker():
    """
    Load the tokenizer and ONNX model once.
    Reuse them for subsequent questions.
    """

    global _tokenizer, _session

    if _tokenizer is not None and _session is not None:
        return _tokenizer, _session

    if not ONNX_PATH.exists():
        raise FileNotFoundError(
            f"Reranker ONNX model not found: {ONNX_PATH}"
        )

    if not TOKENIZER_PATH.exists():
        raise FileNotFoundError(
            f"Reranker tokenizer not found: {TOKENIZER_PATH}"
        )

    print("Loading Horizon multilingual reranker...")

    # Load tokenizer
    tokenizer = Tokenizer.from_file(
        str(TOKENIZER_PATH)
    )

    tokenizer.enable_truncation(
        max_length=MAX_LENGTH
    )

    # Configure CPU inference
    options = ort.SessionOptions()

    options.intra_op_num_threads = CPU_THREADS
    options.inter_op_num_threads = 1

    session = ort.InferenceSession(
        str(ONNX_PATH),
        sess_options=options,
        providers=["CPUExecutionProvider"]
    )

    _tokenizer = tokenizer
    _session = session

    print("Horizon reranker loaded successfully.")

    return _tokenizer, _session


def calculate_relevance(question, passage, tokenizer, session):
    """
    Calculate relevance between one question and one passage.
    """

    encoding = tokenizer.encode(
        question,
        passage
    )

    inputs = {
        "input_ids": np.asarray(
            [encoding.ids],
            dtype=np.int64
        ),
        "attention_mask": np.asarray(
            [encoding.attention_mask],
            dtype=np.int64
        )
    }

    output = session.run(
        ["logits"],
        inputs
    )[0]

    return float(output[0][0])



def rerank_documents(question, documents, top_k=6):
    """
    Rerank retrieved transcript chunks.

    Displays all candidates before and after reranking.
    Preserves original document objects and metadata.
    """

    if not documents:
        return []

    tokenizer, session = load_reranker()

    scored_documents = []

    print("\n" + "=" * 80)
    print("BEFORE RERANKING")
    print("=" * 80)

    # Display all original candidates.
    for original_rank, doc in enumerate(documents, start=1):

        print(f"\nOriginal Rank: {original_rank}")
        print(f"Timestamp: {doc.metadata.get('timestamp', 'N/A')}")
        print(f"Start seconds: {doc.metadata.get('start_seconds', 'N/A')}")
        print(f"Start index: {doc.metadata.get('start_index', 'N/A')}")
        print(f"Content:\n{doc.page_content}")

    # Calculate relevance scores.
    for original_rank, doc in enumerate(documents, start=1):

        score = calculate_relevance(
            question,
            doc.page_content,
            tokenizer,
            session
        )

        scored_documents.append({
            "doc": doc,
            "score": score,
            "original_rank": original_rank
        })

    # Sort by relevance score.
    scored_documents.sort(
        key=lambda item: item["score"],
        reverse=True
    )

    print("\n" + "=" * 80)
    print("AFTER RERANKING")
    print("=" * 80)

    selected = scored_documents[:top_k]

    for new_rank, item in enumerate(selected, start=1):

        doc = item["doc"]

        print(f"\nNew Rank: {new_rank}")
        print(f"Original Rank: {item['original_rank']}")
        print(f"Horizon Score: {item['score']:.6f}")
        print(f"Timestamp: {doc.metadata.get('timestamp', 'N/A')}")
        print(f"Start seconds: {doc.metadata.get('start_seconds', 'N/A')}")
        print(f"Start index: {doc.metadata.get('start_index', 'N/A')}")
        print(f"Content:\n{doc.page_content}")

    print("\n" + "=" * 80)
    print(f"Candidates: {len(documents)}")
    print(f"Selected: {len(selected)}")
    print("=" * 80)

    return [
        item["doc"]
        for item in selected
    ]
