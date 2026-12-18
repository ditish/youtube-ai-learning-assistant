
from pathlib import Path

import numpy as np
import onnxruntime as ort
from tokenizers import Tokenizer

MODEL_DIR = Path("models/horizon-reranker")

# Load tokenizer
tokenizer = Tokenizer.from_file(
    str(MODEL_DIR / "tokenizer.json")
)

# Limit input length to reduce memory usage
tokenizer.enable_truncation(max_length=384)

# Load ONNX model
options = ort.SessionOptions()
options.intra_op_num_threads = 2
options.inter_op_num_threads = 1

session = ort.InferenceSession(
    str(MODEL_DIR / "onnx" / "model_quantized.onnx"),
    sess_options=options,
    providers=["CPUExecutionProvider"]
)

def get_relevance_score(question, passage):
    encoding = tokenizer.encode(question, passage)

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

    logits = session.run(["logits"], inputs)[0]

    return float(logits[0][0])


question = "Who is the guest in the video?"

passages = [
    "The guest on today's podcast is Dr. John Smith, "
    "who discusses artificial intelligence.",

    "The video explains how neural networks learn "
    "patterns from training data.",

    "The speaker introduces the history of computer programming."
]

print("\nHorizon Reranker Results")
print("-" * 50)

results = []

for passage in passages:
    score = get_relevance_score(question, passage)
    results.append((passage, score))

for passage, score in sorted(
    results,
    key=lambda item: item[1],
    reverse=True
):
    print(f"\nScore: {score:.6f}")
    print("Passage:", passage)
