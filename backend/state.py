"""In-memory application state. Replace with persistent/user-scoped storage before public multi-user hosting."""
stores = {}          # video_id -> FAISS vector store
video_chunks = {}    # video_id -> transcript chunks
pdf_progress = {}    # video_id -> PDF progress
video_metadata = {}
bm25_stores = {}