
from langchain_huggingface import HuggingFaceEmbeddings

print("Loading multilingual embedding model...")

embeddings = HuggingFaceEmbeddings(
    model_name="intfloat/multilingual-e5-small",
    model_kwargs={"device": "cpu"},
    encode_kwargs={"normalize_embeddings": True},
    query_encode_kwargs={"normalize_embeddings": True}
)

texts = [
    "What is the purpose of this video?",
    "यो भिडियोको उद्देश्य के हो?",
    "इस वीडियो का उद्देश्य क्या है?"
]

vectors = embeddings.embed_documents(
    [f"passage: {text}" for text in texts]
)

print("\nEmbedding test successful!")
print("Number of embeddings:", len(vectors))
print("Embedding dimensions:", len(vectors[0]))
print("All dimensions match:", all(len(v) == len(vectors[0]) for v in vectors))

