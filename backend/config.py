
"""Application embedding configuration."""

from langchain_huggingface import HuggingFaceEmbeddings


class E5Embeddings(HuggingFaceEmbeddings):

    def embed_documents(self, texts):
        prefixed_texts = [
            f"passage: {text}" for text in texts
        ]
        return super().embed_documents(prefixed_texts)

    def embed_query(self, text):
        return super().embed_query(f"query: {text}")


embeddings = E5Embeddings(
    model_name="intfloat/multilingual-e5-small",
    model_kwargs={"device": "cpu"},
    encode_kwargs={"normalize_embeddings": True}
)
