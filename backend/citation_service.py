"""Timestamp verification, answer citations and suggested follow-up questions."""
import re
from utils import seconds_to_timestamp

def verify_timestamp_sources(question, docs, llm):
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

def verify_answer_citations(question, answer, docs, llm):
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

def generate_follow_up_questions(question, answer, llm):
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
