
import re

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from youtube_transcript_api import (
    YouTubeTranscriptApi,
    TranscriptsDisabled,
)

from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_ollama import OllamaEmbeddings, ChatOllama
from langchain_community.vectorstores import FAISS
from langchain_core.prompts import PromptTemplate
from langchain_core.output_parsers import StrOutputParser


# --------------------------------------------------
# 1. FASTAPI APPLICATION
# --------------------------------------------------

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# --------------------------------------------------
# 2. INITIALIZE EMBEDDING MODEL AND LLM
# --------------------------------------------------

embeddings = OllamaEmbeddings(
    model="nomic-embed-text"
)

llm = ChatOllama(
    model="qwen2.5:3b",
    temperature=0.2
)


# --------------------------------------------------
# 3. PROMPT TEMPLATE
# --------------------------------------------------


prompt = PromptTemplate(
    template="""You are an intelligent and helpful YouTube learning assistant.

Your task is to answer the user's question using ONLY the
provided transcript context.

GENERAL ANSWERING RULES:

1. Give a clear, accurate, natural, and satisfying answer.
2. Explain the answer properly instead of giving only one or two sentences.
3. Include all important details from the transcript that help answer the question.
4. Organize longer answers into paragraphs or bullet points when appropriate.
5. Explain concepts in simple language so the user can understand them.
6. Do not repeat the same information.
7. Do not copy large portions of the transcript.
8. Do not list raw transcript chunks.
9. Do not mention unrelated events or topics.
10. Never invent facts or information.
11. If the context does not contain enough information, clearly say so.
12. NEVER write timestamps in the main answer.
13. NEVER create YouTube links in the answer.
14. NEVER quote long transcript passages directly.
15. Explain the meaning of the transcript in your own words.
16. Do not write phrases such as "the relevant passage is"
    or "at 12:06".
17. The answer must be a standalone explanation.
18. All timestamps must be returned separately through
    the backend sources field.

TIMESTAMP INSTRUCTIONS:

{timestamp_instruction}

IMPORTANT TIMESTAMP RULES:

- Only include timestamps when the user asks about a specific
  moment, event, topic, example, or explanation in the video.
- Include only the most relevant timestamps.
- Prefer 1-3 timestamps, depending on how many genuinely relevant
  moments are available.
- Never include timestamps for unrelated transcript passages.
- Do not add transcript descriptions, explanations, or extra
  context beside timestamps.
- Do not insert timestamps inside the answer paragraphs.
- The application will display timestamps separately.
- Never invent timestamps.

SPECIAL INSTRUCTIONS FOR GENERAL VIDEO QUESTIONS:

If the user asks whether the video is useful, worth watching,
interesting, or asks for an overall opinion:

- Give a meaningful assessment based on the available transcript.
- Explain the main value and important things someone can learn.
- Mention who would benefit from watching the video.
- Provide enough detail to justify your assessment.
- Be honest if the transcript provides insufficient evidence.
- Do not give random transcript examples.
- Do not include timestamps.

IMPORTANT:
Timestamp instructions apply ONLY to the separate
timestamp verification process.
Never include timestamps in the written answer.
Never include timestamp links in the written answer.

Context:
{context}

Question:
{question}

Write a complete, helpful, and informative answer:
""",
    input_variables=[
        "context",
        "question",
        "timestamp_instruction"
    ],
)



# --------------------------------------------------
# 4. STORE VIDEO DATA
# --------------------------------------------------

# video_id -> FAISS vector database
stores = {}

# video_id -> transcript chunks
video_chunks = {}


TIMESTAMP_PATTERN = re.compile(
    r"\[(\d{2}):(\d{2})\]"
)


# --------------------------------------------------
# 5. EXTRACT YOUTUBE VIDEO ID
# --------------------------------------------------

def extract_video_id(value: str) -> str:

    match = re.search(
        r"(?:v=|youtu\.be/|embed/|shorts/)([A-Za-z0-9_-]{11})",
        value
    )

    return match.group(1) if match else value.strip()


# --------------------------------------------------
# 6. CONVERT SECONDS INTO MM:SS
# --------------------------------------------------

def seconds_to_timestamp(seconds: float) -> str:

    total = max(0, int(seconds))

    minutes, secs = divmod(total, 60)

    return f"{minutes:02d}:{secs:02d}"


# --------------------------------------------------
# 7. BUILD TIMESTAMPED TRANSCRIPT
# --------------------------------------------------

def build_timestamped_transcript(fetched) -> str:

    lines = []

    for segment in fetched:

        text = segment.text.strip()

        if not text:
            continue

        timestamp = seconds_to_timestamp(segment.start)

        lines.append(
            f"[{timestamp}] {text}"
        )

    return "\n".join(lines)


# --------------------------------------------------
# 8. DETECT WHETHER TIMESTAMPS ARE NEEDED
# --------------------------------------------------



import re

def needs_timestamps(question: str) -> bool:
    question = question.lower().strip()

    # General questions that should NOT show timestamps
    general_patterns = [
        r"\b(is|was)\s+this\s+video\s+(useful|helpful|interesting|worth watching)\b",
        r"\b(is|was)\s+the\s+video\s+(useful|helpful|interesting|worth watching)\b",
        r"\b(what do you think|your opinion|overall opinion)\b",
        r"\b(give me|provide|tell me)\s+(an\s+)?overall\s+(summary|overview|opinion|assessment)\b",
        r"\b(is it worth watching)\b",
        r"\b(who should watch this video)\b",
    ]

    for pattern in general_patterns:
        if re.search(pattern, question):
            return False

    # Any other question about video content should show
    # timestamps for relevant transcript passages.
    return True
def clean_answer(answer: str) -> str:

    # Remove Markdown YouTube links containing timestamps
    answer = re.sub(
        r'\[\\?\[?\d{1,2}:\d{2}\]?\\?\]\([^)]*\)',
        '',
        answer
    )

    # Remove standalone timestamp markers
    answer = re.sub(
        r'\[\d{1,2}:\d{2}\]',
        '',
        answer
    )

    # Remove extra spaces
    answer = re.sub(r' {2,}', ' ', answer)

    return answer.strip()
 
def verify_timestamp_sources(question, docs):
    """
    Ask the LLM to verify whether each retrieved transcript
    passage genuinely discusses the user's question.

    Only verified timestamps are returned.
    """

    candidates = []
    seen_times = set()

    # Prepare candidate passages
    for index, doc in enumerate(docs):

        seconds = doc.metadata.get("start_seconds")

        if seconds is None or seconds in seen_times:
            continue

        seen_times.add(seconds)

        candidates.append({
            "id": len(candidates),
            "seconds": seconds,
            "text": doc.page_content
        })

    if not candidates:
        return []

    # Build verification context
    candidate_context = ""

    for candidate in candidates:
        candidate_context += f"""
Passage ID: {candidate['id']}
Timestamp: {seconds_to_timestamp(candidate['seconds'])}
Transcript:
{candidate['text']}

-------------------------
"""

    verification_prompt = f"""
You are a transcript relevance verifier.

User question:
{question}

Your task is to verify which transcript passages
DIRECTLY discuss the topic asked in the question.

Rules:
1. Read every transcript passage carefully.
2. Keep a passage only if it genuinely discusses,
   explains, mentions, or gives an example of the
   specific topic in the user's question.
3. Do not accept passages just because they discuss
   a generally related subject.
4. Reject unrelated passages.
5. Never invent timestamps or passage IDs.
6. If no passage is relevant, return NONE.

Transcript passages:

{candidate_context}

Return ONLY the relevant passage IDs in this format:

RELEVANT_IDS: 0, 2

If no passage is relevant, return:

RELEVANT_IDS: NONE
"""

    # Second LLM call: Verify retrieved passages
    response = llm.invoke(verification_prompt).content

    # Extract verified IDs
    match = re.search(
        r"RELEVANT_IDS:\s*(.*)",
        response,
        re.IGNORECASE
    )

    if not match:
        return []

    result = match.group(1).strip()

    if result.upper() == "NONE":
        return []

    verified_ids = re.findall(r"\d+", result.splitlines()[0])

    # Return only verified timestamps
    sources = []

    for candidate in candidates:
        if str(candidate["id"]) in verified_ids:

            sources.append({
                "seconds": candidate["seconds"],
                "timestamp": seconds_to_timestamp(
                    candidate["seconds"]
                )
            })

        if len(sources) == 3:
            break

    return sources



def verify_answer_citations(question, answer, docs):
    """
    Find individual timestamped transcript segments
    that directly support the generated answer.
    """

    candidates = []
    seen_passages = set()

    # Extract individual timestamped transcript segments
    for doc in docs:

        matches = re.finditer(
            r"\[(\d{2}):(\d{2})\]\s*([^\n]+)",
            doc.page_content
        )

        for match in matches:

            minutes = int(match.group(1))
            seconds = int(match.group(2))
            passage_seconds = minutes * 60 + seconds

            passage_text = match.group(3).strip()

            if not passage_text:
                continue

            # Avoid duplicate segments caused by chunk overlap
            passage_key = (passage_seconds, passage_text)

            if passage_key in seen_passages:
                continue

            seen_passages.add(passage_key)

            candidates.append({
                "id": len(candidates),
                "seconds": passage_seconds,
                "timestamp": seconds_to_timestamp(passage_seconds),
                "text": passage_text
            })

            # Keep the verification prompt manageable
            if len(candidates) >= 40:
                break

        if len(candidates) >= 40:
            break

    if not candidates:
        return []

    # Prepare transcript segments for verification
    candidate_context = ""

    for candidate in candidates:

        candidate_context += f"""
PASSAGE ID: {candidate['id']}
TIMESTAMP: {candidate['timestamp']}
TRANSCRIPT:
{candidate['text']}

-------------------------
"""

    verification_prompt = f"""
You are a source citation verifier for a YouTube learning assistant.

USER QUESTION:
{question}

GENERATED ANSWER:
{answer}

TIMESTAMPED TRANSCRIPT SEGMENTS:
{candidate_context}

TASK:
Identify which individual transcript segments directly support
important factual statements in the generated answer.

RULES:
1. Select only segments that provide actual evidence for the answer.
2. A segment must directly support at least one important statement.
3. Do not select merely related or irrelevant segments.
4. Do not invent passage IDs.
5. Select at most 3 supporting segments.
6. If no segment supports the answer, return NONE.

Return ONLY this format:

SUPPORTED_IDS: 0, 2

If no segment supports the answer, return:

SUPPORTED_IDS: NONE
"""

    response = llm.invoke(verification_prompt).content

    match = re.search(
        r"SUPPORTED_IDS:\s*(.*)",
        response,
        re.IGNORECASE
    )

    if not match:
        return []

    result = match.group(1).strip()

    if result.upper() == "NONE":
        return []

    verified_ids = set(
        re.findall(r"\d+", result.splitlines()[0])
    )

    citations = []

    for candidate in candidates:

        if str(candidate["id"]) not in verified_ids:
            continue

        citations.append({
            "seconds": candidate["seconds"],
            "timestamp": candidate["timestamp"],
            "text": candidate["text"][:350]
        })

        if len(citations) >= 3:
            break

    return citations


def generate_follow_up_questions(question, answer):
    """
    Generate three relevant follow-up questions
    based on the user's question and chatbot answer.
    """

    prompt = f"""
You are a helpful YouTube learning assistant.

USER QUESTION:
{question}

CHATBOT ANSWER:
{answer}

TASK:
Generate exactly 3 useful follow-up questions
that help the user explore the video topic further.

RULES:
1. Questions must be relevant to the answer.
2. Questions must be answerable using the video transcript.
3. Avoid repeating the original question.
4. Keep questions short and clear.
5. Return only the questions, one per line.
6. Do not include explanations.

OUTPUT FORMAT:
1. First question?
2. Second question?
3. Third question?
"""

    try:
        response = llm.invoke(prompt).content

        questions = []

        for line in response.splitlines():

            cleaned = re.sub(
                r"^\s*(?:\d+[.)]\s*|[-*]\s*)",
                "",
                line
            ).strip()

            cleaned = cleaned.strip('"').strip("'")

            if cleaned and "?" in cleaned:
                questions.append(cleaned)

            if len(questions) == 3:
                break

        return questions

    except Exception as e:
        print("Follow-up generation error:", e)
        return []
  


# --------------------------------------------------
# 9. DETECT GENERAL VIDEO QUESTIONS
# --------------------------------------------------

def is_overall_question(question: str) -> bool:

    q = question.lower().strip()

    patterns = [
        r"\bis this video useful\b",
        r"\bis the video useful\b",
        r"\bis this video worth watching\b",
        r"\bis this worth watching\b",
        r"\bshould i watch this video\b",
        r"\bwhat is this video about\b",
        r"\bwhat is the video about\b",
        r"\bsummarize this video\b",
        r"\bsummarise this video\b",
        r"\bgive me a summary\b",
        r"\bprovide a summary\b",
        r"\boverall summary\b",
        r"\bmain topics\b",
        r"\bkey takeaways\b",
        r"\bgive me an overview\b",
        r"\boverview of this video\b",
    ]

    return any(
        re.search(pattern, q)
        for pattern in patterns
    )


# --------------------------------------------------
# 10. SELECT REPRESENTATIVE VIDEO CHUNKS
# --------------------------------------------------

def select_representative_chunks(chunks, max_chunks=6):

    if len(chunks) <= max_chunks:
        return chunks

    selected = []

    # Select chunks from different positions in the video.
    # This helps with questions about the overall video.
    for i in range(max_chunks):

        index = round(
            i * (len(chunks) - 1) / (max_chunks - 1)
        )

        selected.append(chunks[index])

    return selected


# --------------------------------------------------
# 11. BUILD FAISS VECTOR STORE
# --------------------------------------------------

def build_store(video_id: str):

    try:

        fetched = YouTubeTranscriptApi().fetch(
            video_id,
            languages=["en"]
        )

    except TranscriptsDisabled:

        raise HTTPException(
            400,
            "This video has no captions available."
        )

    except Exception as e:

        raise HTTPException(
            400,
            f"Could not fetch transcript: {e}"
        )

    transcript = build_timestamped_transcript(fetched)

    if not transcript:

        raise HTTPException(
            400,
            "The video transcript is empty."
        )

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=1000,
        chunk_overlap=200,
        add_start_index=True,
    )

    chunks = splitter.create_documents(
        [transcript]
    )

    # Attach timestamp metadata to every chunk.
    for chunk in chunks:

        match = TIMESTAMP_PATTERN.search(
            chunk.page_content
        )

        if match:

            minutes, seconds = map(
                int,
                match.groups()
            )

            chunk.metadata["start_seconds"] = (
                minutes * 60 + seconds
            )

            chunk.metadata["timestamp"] = (
                f"{minutes:02d}:{seconds:02d}"
            )

        else:

            chunk.metadata["start_seconds"] = 0
            chunk.metadata["timestamp"] = "00:00"

    store = FAISS.from_documents(
        chunks,
        embeddings
    )

    return store, chunks


# --------------------------------------------------
# 12. REQUEST MODELS
# --------------------------------------------------

class LoadReq(BaseModel):

    video: str


class AskReq(BaseModel):

    video_id: str
    question: str


# --------------------------------------------------
# 13. LOAD VIDEO API
# --------------------------------------------------

@app.post("/load")
def load_video(req: LoadReq):

    vid = extract_video_id(req.video)

    if not re.fullmatch(
        r"[A-Za-z0-9_-]{11}",
        vid
    ):

        raise HTTPException(
            400,
            "Please provide a valid YouTube video ID or URL."
        )

    if vid not in stores:

        store, chunks = build_store(vid)

        stores[vid] = store
        video_chunks[vid] = chunks

    return {
        "video_id": vid,
        "status": "ready"
    }


# --------------------------------------------------
# 14. ASK QUESTION API
# --------------------------------------------------

@app.post("/ask")
def ask(req: AskReq):

    store = stores.get(req.video_id)

    if store is None:

        raise HTTPException(
            400,
            "Load the video first."
        )

    question = req.question.strip()

    if not question:

        raise HTTPException(
            400,
            "Please enter a question."
        )

    # Determine the type of question.
    timestamp_mode = needs_timestamps(question)

    overall_mode = is_overall_question(question)

    # ----------------------------------------------
    # RETRIEVAL
    # ----------------------------------------------

    if overall_mode:

        # For overall questions, use representative
        # chunks from across the entire video.
        docs = select_representative_chunks(
            video_chunks[req.video_id],
            max_chunks=6
        )

    else:

        # For specific questions, retrieve the
        # most relevant transcript chunks.
        docs = store.similarity_search(
            question,
            k=6
        )

    if not docs:

        raise HTTPException(
            404,
            "No transcript sections were found."
        )

    # ----------------------------------------------
    # PREPARE CONTEXT
    # ----------------------------------------------

    context_parts = []

    for doc in docs:
     content = doc.page_content

    # Remove timestamps from the context sent to the answer LLM
     content = TIMESTAMP_PATTERN.sub("", content)

     context_parts.append(content.strip())

    # Combine all transcript passages
    clean_context = "\n\n".join(context_parts)
    # ----------------------------------------------
    # TIMESTAMP INSTRUCTIONS
    # ----------------------------------------------

    if timestamp_mode:

     timestamp_instruction = """
The user wants to locate a specific event, example,
discussion, explanation, or moment in the video.

Your tasks:

1. Identify the transcript passages that directly relate
   to the user's question.
2. Give the explanation briefly.
3. Include the exact timestamp from the relevant passage.
4. Format timestamps as [MM:SS].
5. Never invent or estimate timestamps.
6. Do not include timestamps from unrelated passages.
7. If no relevant passage exists in the context,
   clearly say that you could not locate it.
"""

    else:

        timestamp_instruction = """
The user is NOT asking for a video timestamp.

Do not include timestamps in your answer.
Do not create clickable timestamp references.
Answer naturally using relevant transcript information.
"""

    # ----------------------------------------------
    # GENERATE ANSWER
    # ----------------------------------------------

    chain = prompt | llm | StrOutputParser()

    # First LLM call: Generate answer
    answer = chain.invoke({
    "context": clean_context,
    "question": req.question,
    "timestamp_instruction": timestamp_instruction
     })
    answer = clean_answer(answer)

    # Second LLM call: Verify timestamps
    if timestamp_mode:
     sources = verify_timestamp_sources(
        req.question,
        docs
    )
    else:
     sources = []

    # Verify transcript passages supporting the answer
    citations = verify_answer_citations(
     req.question,
     answer,
     docs
)

# Remove relevant-moment timestamps that are already
# displayed as supporting citations.

    citation_times = {
    int(citation["seconds"])
    for citation in citations
}
    # Generate suggested follow-up questions
    follow_up_questions = generate_follow_up_questions(
     req.question,
     answer
)

    sources = [
    source
    for source in sources
    if int(source["seconds"]) not in citation_times
]

    return {
    "answer": answer,
    "sources": sources,
    "citations": citations,
    "timestamp_mode": timestamp_mode,
    "follow_up_questions": follow_up_questions
}


# --------------------------------------------------
# 15. HEALTH CHECK
# --------------------------------------------------

@app.get("/")
def home():

    return {
        "message": "YouTube Learning Assistant API is running."
    }
