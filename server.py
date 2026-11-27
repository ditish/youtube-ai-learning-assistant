import re
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from youtube_transcript_api import YouTubeTranscriptApi, TranscriptsDisabled
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_ollama import OllamaEmbeddings, ChatOllama
from langchain_community.vectorstores import FAISS
from langchain_core.prompts import PromptTemplate
from langchain_core.runnables import RunnableParallel, RunnablePassthrough, RunnableLambda
from langchain_core.output_parsers import StrOutputParser

app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],  # Vite dev server
    allow_methods=["*"],
    allow_headers=["*"],
)

embeddings = OllamaEmbeddings(model="nomic-embed-text")
llm = ChatOllama(model="llama3.2:3b", temperature=0.2)

prompt = PromptTemplate(
    template="""You are a helpful assistant.
Answer ONLY from the transcript context below.
If the context is not enough, say you don't know.

Context:
{context}

Question: {question}""",
    input_variables=["context", "question"],
)

chains = {}  # video_id -> chain (in memory, cleared when the server restarts)


def extract_video_id(value: str) -> str:
    """Accepts a plain ID or a full YouTube URL."""
    m = re.search(r"(?:v=|youtu\.be/|embed/|shorts/)([A-Za-z0-9_-]{11})", value)
    return m.group(1) if m else value.strip()


def format_docs(docs):
    return "\n\n".join(d.page_content for d in docs)


def build_chain(video_id: str):
    try:
        fetched = YouTubeTranscriptApi().fetch(video_id, languages=["en"])
    except TranscriptsDisabled:
        raise HTTPException(400, "This video has no captions available.")
    except Exception as e:
        raise HTTPException(400, f"Could not fetch transcript: {e}")

    transcript = " ".join(s.text for s in fetched)
    splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=200)
    chunks = splitter.create_documents([transcript])

    store = FAISS.from_documents(chunks, embeddings)
    retriever = store.as_retriever(search_type="similarity", search_kwargs={"k": 4})

    parallel = RunnableParallel({
        "context": retriever | RunnableLambda(format_docs),
        "question": RunnablePassthrough(),
    })
    return parallel | prompt | llm | StrOutputParser()


class LoadReq(BaseModel):
    video: str  # ID or URL


class AskReq(BaseModel):
    video_id: str
    question: str


@app.post("/load")
def load_video(req: LoadReq):
    vid = extract_video_id(req.video)
    if vid not in chains:
        chains[vid] = build_chain(vid)
    return {"video_id": vid, "status": "ready"}


@app.post("/ask")
def ask(req: AskReq):
    chain = chains.get(req.video_id)
    if chain is None:
        raise HTTPException(400, "Load the video first.")
    return {"answer": chain.invoke(req.question)}