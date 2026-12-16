"""Helpers for understanding what the patient said (Dutch speech-recognizer output)."""
import re

# Dutch number words the speech recognizer may write out instead of digits
# ("een" is handled separately in parse_score because it is also the article "een")
SCORE_WORDS = {
    "één": 1, "twee": 2, "drie": 3, "vier": 4, "vijf": 5,
    "zes": 6, "zeven": 7, "acht": 8, "negen": 9, "tien": 10,
}

SCORE_PROMPT_RETRY = "Ik kon geen getal vinden. Kun je een cijfer van 1 tot 10 geven voor je spanningsniveau?"


def parse_score(q: str) -> int | None:
    """Finds a tension score from 1 to 10 in what the patient said ('7', 'zeven', '10')."""
    match = re.search(r'\b(10|[1-9])\b', q)
    if match:
        return int(match.group())
    match = re.search(r'\b(' + '|'.join(SCORE_WORDS) + r')\b', q)
    if match:
        return SCORE_WORDS[match.group()]
    if q.strip(" .,!?") == "een":
        return 1
    return None


def is_yes(q: str) -> bool:
    return bool(re.search(r'\b(ja|jawel|graag|oke|oké|prima|zeker|doe maar)\b', q))


def is_no(q: str) -> bool:
    return bool(re.search(r'\b(nee|nu niet|liever niet|hoeft niet)\b', q))