
from pathlib import Path
import onnxruntime as ort
from tokenizers import Tokenizer

MODEL_DIR = Path("models/horizon-reranker")
ONNX_PATH = MODEL_DIR / "onnx" / "model_quantized.onnx"
TOKENIZER_PATH = MODEL_DIR / "tokenizer.json"

print("Checking files...")

for path in [ONNX_PATH, TOKENIZER_PATH]:
    print(path, "exists:", path.exists(), "size:", path.stat().st_size if path.exists() else 0)

print("\nLoading tokenizer...")
tokenizer = Tokenizer.from_file(str(TOKENIZER_PATH))

encoding = tokenizer.encode(
    "What is machine learning?",
    "Machine learning is a branch of artificial intelligence."
)

print("Tokenizer loaded successfully.")
print("Input IDs:", encoding.ids[:10])
print("Attention mask:", encoding.attention_mask[:10])
print("Token type IDs:", encoding.type_ids[:10])

print("\nLoading ONNX model...")
options = ort.SessionOptions()
options.intra_op_num_threads = 2
options.inter_op_num_threads = 1

session = ort.InferenceSession(
    str(ONNX_PATH),
    sess_options=options,
    providers=["CPUExecutionProvider"]
)

print("ONNX model loaded successfully.")

print("\nModel inputs:")
for item in session.get_inputs():
    print(item.name, item.shape, item.type)

print("\nModel outputs:")
for item in session.get_outputs():
    print(item.name, item.shape, item.type)
