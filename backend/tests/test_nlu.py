"""
Tests for the rule-based NLU (intent classification + slot extraction)
in app/services/voice_service.py.

All tests are pure-Python — no DB access required.

Pattern verification note
--------------------------
The patterns in voice_service.py were manually verified against the test
phrases below.  Phrases that look plausibly related but do NOT match the
real regex patterns (e.g. "Wie spät ist es?", "Jarvis bist du aktiv")
are intentionally placed in the UNKNOWN section.
"""

from __future__ import annotations

import pytest

# conftest patches pgvector / JSONB before this import resolves
from app.services.voice_service import Intent, parse_intent


# ---------------------------------------------------------------------------
# FIND_OBJECT
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("text", [
    "Wo ist mein Schlüssel?",
    "Wo sind meine Schlüssel?",
    "Jarvis wo ist mein Teller",
    "wo habe ich meine Brille gelassen",
    "wo hab ich meinen Laptop",
    "Zeig mir meinen Schlüssel",
    "Suche meine Brille",
    "find my keys",
    "where is my laptop",
    "where are my glasses",
])
def test_find_object_intent(text: str):
    result = parse_intent(text)
    assert result.intent == Intent.FIND_OBJECT, (
        f"Expected FIND_OBJECT for {text!r}, got {result.intent!r}"
    )
    assert result.confidence > 0.0
    assert "object_name" in result.slots


@pytest.mark.parametrize("text,expected_fragment", [
    ("Wo ist mein Schlüssel?", "schlüssel"),
    ("Wo sind meine Schlüssel?", "schlüssel"),
    ("Zeig mir meinen Teller", "teller"),
])
def test_find_object_slot_extraction(text: str, expected_fragment: str):
    """object_name slot should contain the object word (case-insensitive)."""
    result = parse_intent(text)
    assert result.intent == Intent.FIND_OBJECT
    obj_name = result.slots.get("object_name", "").lower()
    assert expected_fragment in obj_name, (
        f"Expected {expected_fragment!r} in object_name slot {obj_name!r} "
        f"for text {text!r}"
    )


# ---------------------------------------------------------------------------
# CHECK_OBJECT_VISIBLE
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("text", [
    "Siehst du gerade meinen Teller?",
    "Siehst du meinen Schlüssel?",
    # "Ist X sichtbar" pattern needs the sichtbar/da/hier/zu-sehen keyword
    "Ist mein Schlüssel gerade sichtbar",
    "Ist meine Brille zu sehen",
    "Ist meine Tasse hier",
    "kannst du meinen Laptop sehen",
    "Ist meine Brille da",
])
def test_check_object_visible_intent(text: str):
    result = parse_intent(text)
    assert result.intent == Intent.CHECK_OBJECT_VISIBLE, (
        f"Expected CHECK_OBJECT_VISIBLE for {text!r}, got {result.intent!r}"
    )
    assert result.confidence > 0.0
    assert "object_name" in result.slots


# ---------------------------------------------------------------------------
# ADD_OBJECT
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("text", [
    "füge dieses Objekt als Brille hinzu",
    "füg das ein",
    "registriere diese Tasche",
    "neues Objekt",
    "track my bag",
])
def test_add_object_intent(text: str):
    result = parse_intent(text)
    assert result.intent == Intent.ADD_OBJECT, (
        f"Expected ADD_OBJECT for {text!r}, got {result.intent!r}"
    )
    assert result.confidence > 0.0


# ---------------------------------------------------------------------------
# SYSTEM_INFO
#
# The system patterns match:
#   "wie geht es dir", "wie läuft es", "wie funktionierst du"
#   "hallo", "guten morgen/tag/abend"
#   "status", "system", "uhrzeit", "uhr"
#   "hello", "hi", "hey", "what time is it", "system status"
#
# Note: "Wie spät ist es?" and "Jarvis bist du aktiv" do NOT match any
# of these patterns and are therefore UNKNOWN (tested below).
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("text", [
    "Status",
    "system",
    "hallo",
    "guten Morgen",
    "guten Tag",
    "guten Abend",
    "what time is it",
    "hello",
    "hi",
    "Uhrzeit",
    "wie läuft es",
])
def test_system_info_intent(text: str):
    result = parse_intent(text)
    assert result.intent == Intent.SYSTEM_INFO, (
        f"Expected SYSTEM_INFO for {text!r}, got {result.intent!r}"
    )
    assert result.confidence > 0.0


# ---------------------------------------------------------------------------
# UNKNOWN
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("text", [
    "Was ist der Sinn des Lebens?",
    "Spiel Musik ab",
    "Berechne Pi auf 100 Stellen",
    "Erzähl mir einen Witz",
    "xyzzy",
    # These sound like SYSTEM_INFO but don't match any pattern:
    "Wie spät ist es?",
    "Jarvis bist du aktiv",
])
def test_unknown_intent(text: str):
    result = parse_intent(text)
    assert result.intent == Intent.UNKNOWN, (
        f"Expected UNKNOWN for {text!r}, got {result.intent!r}"
    )
    assert result.confidence == 0.0


# ---------------------------------------------------------------------------
# Empty string → UNKNOWN (note: API layer rejects it, but NLU handles it)
# ---------------------------------------------------------------------------

def test_empty_string_is_unknown():
    result = parse_intent("")
    assert result.intent == Intent.UNKNOWN
    assert result.confidence == 0.0


# ---------------------------------------------------------------------------
# Confidence ranges
# ---------------------------------------------------------------------------

def test_find_object_confidence_range():
    result = parse_intent("Wo ist mein Schlüssel?")
    assert 0.0 < result.confidence <= 1.0


def test_system_info_confidence_high():
    result = parse_intent("Status")
    assert result.confidence >= 0.8


def test_add_object_confidence_range():
    result = parse_intent("neues Objekt")
    assert 0.0 < result.confidence <= 1.0


# ---------------------------------------------------------------------------
# Return type is always IntentResponse with expected fields
# ---------------------------------------------------------------------------

def test_parse_intent_returns_intent_response_fields():
    result = parse_intent("Wo ist mein Laptop?")
    assert hasattr(result, "intent")
    assert hasattr(result, "confidence")
    assert hasattr(result, "slots")
    assert isinstance(result.slots, dict)
    assert isinstance(result.intent, str)
    assert isinstance(result.confidence, float)


# ---------------------------------------------------------------------------
# Slots dict is present and non-None for all intents
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("text,expected_intent", [
    ("Wo ist mein Schlüssel?", Intent.FIND_OBJECT),
    ("Siehst du meinen Teller?", Intent.CHECK_OBJECT_VISIBLE),
    ("neues Objekt", Intent.ADD_OBJECT),
    ("Status", Intent.SYSTEM_INFO),
    ("Spiel Musik", Intent.UNKNOWN),
])
def test_slots_always_dict(text: str, expected_intent: str):
    result = parse_intent(text)
    assert result.intent == expected_intent
    assert isinstance(result.slots, dict)
