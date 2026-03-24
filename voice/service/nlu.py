import re
from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, Optional


class Intent(str, Enum):
    FIND_OBJECT = "FIND_OBJECT"
    CHECK_OBJECT_VISIBLE = "CHECK_OBJECT_VISIBLE"
    ADD_OBJECT = "ADD_OBJECT"
    SYSTEM_INFO = "SYSTEM_INFO"
    UNKNOWN = "UNKNOWN"


@dataclass
class IntentResult:
    intent: Intent
    slots: Dict[str, str] = field(default_factory=dict)
    confidence: float = 0.0


# ---------------------------------------------------------------------------
# Pattern definitions (German)
# ---------------------------------------------------------------------------

# Each entry: (intent, list-of-regex-patterns)
INTENT_PATTERNS = [
    (
        Intent.FIND_OBJECT,
        [
            r"wo ist\b",
            r"wo sind\b",
            r"hast du .+ gesehen",
            r"siehst du.+wo",
            r"wo habe ich",
            r"wo hab ich",
            r"wo liegt\b",
            r"wo liegt mein",
        ],
    ),
    (
        Intent.CHECK_OBJECT_VISIBLE,
        [
            r"siehst du gerade",
            r"ist .+ im bild",
            r"kannst du .+ sehen",
            r"liegt .+ da",
            r"siehst du .+ gerade",
            r"ist .+ sichtbar",
        ],
    ),
    (
        Intent.ADD_OBJECT,
        [
            r"f[üu]ge .+ hinzu",
            r"nenn(e)? das",
            r"das ist\b",
            r"dieses objekt .+ hei[ßs]t",
            r"nenn(e)? .+",
            r"speichere\b",
            r"das hei[ßs]t\b",
        ],
    ),
    (
        Intent.SYSTEM_INFO,
        [
            r"wie sp[äa]t",
            r"wie viel uhr",
            r"bist du aktiv",
            r"\bstatus\b",
            r"wie geht",
            r"alles ok",
        ],
    ),
]

# Articles / possessives to strip when extracting object names
_ARTICLE_PATTERN = re.compile(
    r"\b(mein(e|en|em)?|ihr(e|en|em)?|sein(e|en|em)?|der|die|das|den|dem|des|ein(e|en|em|es)?)\b",
    re.IGNORECASE,
)

# Stop words that should not be part of the extracted object name
_STOP_WORDS = {
    "wo", "ist", "sind", "bitte", "mal", "gerade", "jetzt", "da", "hier",
    "ob", "kannst", "du", "siehst", "ich", "habe", "hab", "gesehen",
    "bild", "liegt", "sehen", "noch", "schon", "bitte", "doch",
}


def _extract_object_name(text: str, trigger_words: list[str]) -> Optional[str]:
    """Extract the most likely object name from a German utterance."""
    lowered = text.lower()

    # Remove the trigger phrase to leave only the object part
    for trigger in sorted(trigger_words, key=len, reverse=True):
        lowered = re.sub(trigger, " ", lowered)

    # Strip articles and possessives
    cleaned = _ARTICLE_PATTERN.sub(" ", lowered)

    # Remove punctuation
    cleaned = re.sub(r"[^\w\s]", " ", cleaned)

    # Split and filter stop-words
    tokens = [t.strip() for t in cleaned.split() if t.strip() and t not in _STOP_WORDS]

    if not tokens:
        return None

    # Return the remaining tokens joined (usually just one noun)
    return " ".join(tokens)


def _find_object_triggers() -> list[str]:
    for intent, patterns in INTENT_PATTERNS:
        if intent == Intent.FIND_OBJECT:
            return patterns
    return []


def _check_visible_triggers() -> list[str]:
    for intent, patterns in INTENT_PATTERNS:
        if intent == Intent.CHECK_OBJECT_VISIBLE:
            return patterns
    return []


def _add_object_triggers() -> list[str]:
    for intent, patterns in INTENT_PATTERNS:
        if intent == Intent.ADD_OBJECT:
            return patterns
    return []


class NLUService:
    """Rule-based NLU – intent detection + slot extraction for German."""

    def parse(self, text: str) -> IntentResult:
        """Parse natural-language text and return intent + slots + confidence."""
        lowered = text.lower().strip()

        for intent, patterns in INTENT_PATTERNS:
            for pattern in patterns:
                if re.search(pattern, lowered):
                    slots = self._extract_slots(intent, lowered, patterns)
                    confidence = self._compute_confidence(lowered, pattern)
                    return IntentResult(intent=intent, slots=slots, confidence=confidence)

        return IntentResult(intent=Intent.UNKNOWN, slots={}, confidence=0.0)

    # ------------------------------------------------------------------
    def _extract_slots(self, intent: Intent, text: str, patterns: list[str]) -> Dict[str, str]:
        if intent == Intent.FIND_OBJECT:
            name = _extract_object_name(text, patterns)
            return {"object_name": name} if name else {}

        if intent == Intent.CHECK_OBJECT_VISIBLE:
            name = _extract_object_name(text, patterns)
            return {"object_name": name} if name else {}

        if intent == Intent.ADD_OBJECT:
            # For ADD_OBJECT we want the name the user is assigning
            # e.g. "nenn das Schlüssel" → "Schlüssel"
            name = _extract_object_name(text, patterns)
            return {"object_name": name} if name else {}

        return {}

    def _compute_confidence(self, text: str, matched_pattern: str) -> float:
        """Simple heuristic: longer pattern match → higher confidence."""
        pattern_len = len(matched_pattern)
        text_len = max(len(text), 1)
        base = 0.6
        bonus = min(0.35, pattern_len / text_len)
        return round(base + bonus, 2)
