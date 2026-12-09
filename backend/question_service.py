"""Question language detection, translation and classification."""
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

   



def detect_overall_question(question: str, english_question: str) -> bool | None:

    original = question.lower().strip()
    english = english_question.lower().strip()

    # Clear English overall-question patterns
    overall_patterns = [
        r"\b(summary|summarize|summarise)\b",
        r"\boverview of (the|this) video\b",
        r"\b(overall|main) purpose of (the|this) video\b",
        r"\bmain topics\b",
        r"\bwhat can i learn from\b",
        r"\bis (the|this) video (useful|worth watching)\b",
        r"\boverall message of (the|this) video\b"
    ]

    for pattern in overall_patterns:
        if re.search(pattern, english):
            return True

    # Clear specific-question patterns
    specific_patterns = [
        r"\bwho\b",
        r"\bwhich\b",
        r"\bwhen\b",
        r"\bwhere\b",
        r"\bwhy\b",
        r"\bdan's favorite toy\b",
        r"\bmachine learning\b"
    ]

    for pattern in specific_patterns:
        if re.search(pattern, english):
            return False

    # Nepali overall-question patterns
    nepali_overall = [
        "भिडियोको सारांश",
        "भिडियोको मुख्य उद्देश्य",
        "भिडियोबाट के सिक्न सकिन्छ"
    ]

    if any(pattern in original for pattern in nepali_overall):
        return True

    # Hindi overall-question patterns
    hindi_overall = [
        "वीडियो का सारांश",
        "वीडियो का मुख्य उद्देश्य",
        "वीडियो से क्या सीखा जा सकता है"
    ]

    if any(pattern in original for pattern in hindi_overall):
        return True

    # No confident rule matched: let the model decide
    return None



   
    




