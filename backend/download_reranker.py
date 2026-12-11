
from huggingface_hub import snapshot_download

MODEL_ID = "Horizon-Labs/multilingual-reranker-small"

MODEL_DIR = snapshot_download(
    repo_id=MODEL_ID,
    allow_patterns=[
        "config.json",
        "tokenizer.json",
        "tokenizer_config.json",
        "special_tokens_map.json",
        "onnx/model_quantized.onnx",
    ],
    local_dir="models/horizon-reranker",
)

print("Model downloaded successfully.")
print("Location:", MODEL_DIR)
