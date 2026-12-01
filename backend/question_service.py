"""Question language detection, translation and classification."""
import re
import json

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

def detect_question_language(question: str, model_language: str) -> str:

    words = set(re.findall(r"[\u0900-\u097F]+", question))

    nepali_markers = {
        "यो", "भनेको", "हो", "छ", "छन्",
        "कसरी", "किन", "लाई", "बाट",
        "तपाईं", "गर्न", "हुन्छ", "के"
    }

    hindi_markers = {
        "क्या", "है", "हैं", "कैसे",
        "क्यों", "मशीन", "इस", "यह",
        "को", "से", "में", "करना"
    }

    nepali_score = len(words & nepali_markers)
    hindi_score = len(words & hindi_markers)

    if nepali_score > hindi_score:
        return "Nepali"

    if hindi_score > nepali_score:
        return "Hindi"

    return model_language

def understand_question(question: str, llm) -> dict:

    prompt = f"""
You are an expert multilingual question analyzer.

The user's original question may be in English, Nepali, or Hindi.

Analyze the question carefully.

USER QUESTION:
{question}

TASK 1: LANGUAGE DETECTION

Identify the language actually used in the user's question.

Rules:
- English written in Latin script = English
- Nepali written in Devanagari = Nepali
- Hindi written in Devanagari = Hindi

IMPORTANT:
Do not identify a language only from the script.
Distinguish Nepali from Hindi using vocabulary and grammar.

TASK 2: TRANSLATION

Translate the complete question into natural, grammatically
correct English.

Preserve the original meaning.
Do not translate word by word.

Examples:
- मेसिन लर्निङ भनेको के हो?
  -> What is machine learning?

- मशीन लर्निंग क्या है?
  -> What is machine learning?

- यो भिडियोको सारांश के हो?
  -> What is the summary of this video?

- What is machine learning?
  -> What is machine learning?
  IMPORTANT:
- Translate statements as statements.
- Translate questions as questions.
- Never convert a statement into a question.
- Never convert a question into a statement.
- Do not infer what the user might want to know.
- Do not replace the user's words with related topics.
- Do not summarize or rewrite the input.
- Do not invent missing information.

Examples:

Nepali:
यो भिडियोमा अचम्मका शब्दहरू प्रयोग भएका छन्।

Correct:
Amazing words have been used in this video.

Incorrect:
What topics are discussed in the video?

Nepali:
यो भिडियोको सारांश के हो?

Correct:
What is the summary of this video?

Incorrect:
What topics are discussed in the video?

TASK 3: QUESTION CLASSIFICATION

is_overall_question = true ONLY for:
- Video summaries
- General video overviews
- Main topics discussed in the video
- What the viewer can learn from the video
- Whether the video is useful or worth watching
- General opinions about the entire video

For specific topic questions, definitions, explanations,
examples, or concepts, use false.

TASK 4: TIMESTAMP CLASSIFICATION

needs_timestamps = true for specific questions about
topics, concepts, definitions, examples, or events
discussed in the video.

needs_timestamps = false for overall video questions.

TASK 5: CONSISTENCY

- If is_overall_question is true, needs_timestamps MUST be false.
- If is_overall_question is false, needs_timestamps MUST be true.

OUTPUT:
Return ONLY valid JSON.

{{
    "english_question": "Correct English translation",
    "question_language": "English, Nepali, or Hindi",
    "is_overall_question": false,
    "needs_timestamps": true
}}
"""

    try:
        response = llm.invoke(prompt).content.strip()

        match = re.search(
            r"\{.*\}",
            response,
            re.DOTALL
        )
        print("\nRAW MODEL RESPONSE:")
        print(response)

        if not match:
            raise ValueError("Invalid JSON response")

        result = json.loads(match.group())

        english_question = result.get("english_question")
        model_language = result.get("question_language")

        question_language = detect_question_language(
            question,
            model_language
        )

        if not isinstance(english_question, str) or not english_question.strip():
            raise ValueError("Invalid English translation")

        if question_language not in ["English", "Nepali", "Hindi"]:
            raise ValueError("Invalid detected language")

        is_overall = result.get("is_overall_question") is True

        

        return {
            "english_question": english_question.strip(),
            "question_language": question_language,
            "is_overall_question": is_overall,
            "needs_timestamps": not is_overall
        }

    except Exception as e:

        print("Question understanding error:", e)

        return {
            "english_question": question,
            "question_language": "Unknown",
            "is_overall_question": False,
            "needs_timestamps": True
        }
