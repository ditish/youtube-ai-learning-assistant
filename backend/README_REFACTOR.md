# YouTube Learning Assistant backend refactor

## Files
- `server.py`: FastAPI app and API routes only.
- `config.py`: current Ollama/Gemini model setup and answer prompt.
- `schemas.py`: request models.
- `state.py`: current in-memory stores/progress.
- `utils.py`: video ID, timestamp and answer cleanup helpers.
- `retrieval_service.py`: transcript fetching, chunking, embeddings and FAISS creation.
- `question_service.py`: language detection, translation and question classification.
- `citation_service.py`: timestamp verification, answer citations and follow-up questions.
- `pdf_service.py`: PDF generation, Gemini/Ollama fallback and progress tracking.

## Run
From this backend folder:

```powershell
py -m uvicorn server:app --reload
```

The files are intentionally flat in the backend directory so the existing `server:app` command continues to work.

## Important
This refactor preserves the current local Ollama embedding and Qwen chat configuration. It does not yet implement the Gemini/Ollama chat provider selector. That is the next stage after validating this refactor.

Before public hosting, replace global in-memory dictionaries with user-scoped persistent storage, configure production CORS, and add authentication/rate limiting.
