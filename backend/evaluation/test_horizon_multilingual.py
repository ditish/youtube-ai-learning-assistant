
from pathlib import Path

import numpy as np
import onnxruntime as ort
from tokenizers import Tokenizer

MODEL_DIR = Path("models/horizon-reranker")

tokenizer = Tokenizer.from_file(
    str(MODEL_DIR / "tokenizer.json")
)
tokenizer.enable_truncation(max_length=384)

options = ort.SessionOptions()
options.intra_op_num_threads = 2
options.inter_op_num_threads = 1

session = ort.InferenceSession(
    str(MODEL_DIR / "onnx" / "model_quantized.onnx"),
    sess_options=options,
    providers=["CPUExecutionProvider"]
)


def score(question, passage):
    encoding = tokenizer.encode(question, passage)

    inputs = {
        "input_ids": np.asarray([encoding.ids], dtype=np.int64),
        "attention_mask": np.asarray(
            [encoding.attention_mask], dtype=np.int64
        )
    }

    output = session.run(["logits"], inputs)[0]
    return float(output[0][0])


tests = [
    {
        "language": "Nepali",
        "question": "यो भिडियोमा अतिथि को हुनुहुन्छ?",
        "relevant": "यस भिडियोमा अतिथि डा. रमेश शर्मा हुनुहुन्छ।",
        "irrelevant": "यस भिडियोमा मेसिन लर्निङ र न्युरल नेटवर्कको बारेमा चर्चा गरिएको छ।"
    },
    {
        "language": "Hindi",
        "question": "वीडियो में अतिथि कौन हैं?",
        "relevant": "इस वीडियो में अतिथि डॉ. रमेश शर्मा हैं।",
        "irrelevant": "इस वीडियो में मशीन लर्निंग और न्यूरल नेटवर्क के बारे में चर्चा की गई है।"
    },
    {
        "language": "English",
        "question": "Who is the guest in this video?",
        "relevant": "The guest in this video is Dr. Ramesh Sharma.",
        "irrelevant": "The video discusses machine learning and neural networks."
    },
    {
        "language": "Code-mixed",
        "question": "Yo video ma guest ko hunuhunchha?",
        "relevant": "Yo video ma guest Dr. Ramesh Sharma hunuhunchha.",
        "irrelevant": "Yo video ma machine learning ra neural networks ko barema discussion cha."
    }
]

print("\nHORIZON MULTILINGUAL TEST")
print("=" * 55)

passed = 0

for test in tests:
    relevant_score = score(
        test["question"],
        test["relevant"]
    )

    irrelevant_score = score(
        test["question"],
        test["irrelevant"]
    )

    success = relevant_score > irrelevant_score

    if success:
        passed += 1

    print(f"\nLanguage: {test['language']}")
    print(f"Relevant score:   {relevant_score:.6f}")
    print(f"Irrelevant score: {irrelevant_score:.6f}")
    print("Result:", "PASS" if success else "FAIL")

print("\n" + "=" * 55)
print(f"Passed: {passed}/{len(tests)}")
