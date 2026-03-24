"""
Voice / dialog-manager service.

Parses raw text into intents + slots (rule-based NLU) and dispatches
to intent handlers that return German natural-language responses.
"""

from __future__ import annotations

import re
import uuid
from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.schemas.voice import VoiceCommandResponse, IntentResponse
from app.services import object_service


# ── Intent constants ──────────────────────────────────────────────────────────

class Intent:
    FIND_OBJECT = "FIND_OBJECT"
    CHECK_OBJECT_VISIBLE = "CHECK_OBJECT_VISIBLE"
    ADD_OBJECT = "ADD_OBJECT"
    NAME_OBJECT = "NAME_OBJECT"
    LIST_OBJECTS = "LIST_OBJECTS"
    SYSTEM_INFO = "SYSTEM_INFO"
    UNKNOWN = "UNKNOWN"


# ── Simple rule-based NLU ─────────────────────────────────────────────────────

_FIND_PATTERNS = [
    re.compile(r"\b(wo (?:ist|sind|liegt|liegen|hab ich|habe ich|sind meine?))\b(.+)", re.I),
    re.compile(r"\b(wo kann ich .+? finden)\b", re.I),
    re.compile(r"\b(such[e]? (?:nach )?(?:mein[em]?|meine|den|die|das)?)\b(.+)", re.I),
    re.compile(r"\b(find[e]? (?:mein[em]?|meine|den|die|das)?)\b(.+)", re.I),
    re.compile(r"\b(zeig mir (?:mein[em]?|meine|den|die|das)?)\b(.+)", re.I),
    re.compile(r"\b(where is|where are|find my|find the|where did i put)\b(.+)", re.I),
]

_VISIBLE_PATTERNS = [
    re.compile(r"\b(ist .+ (?:gerade |jetzt |noch )?(?:sichtbar|da|hier|zu sehen))\b", re.I),
    re.compile(r"\b(siehst du (?:mein[em]?|meine|den|die|das)?)\b(.+)", re.I),
    re.compile(r"\b(kannst du .+ sehen)\b", re.I),
    re.compile(r"\b(is .+ (?:visible|there|in view|on camera))\b", re.I),
]

_ADD_PATTERNS = [
    re.compile(r"\b(füg[e]? .+ (?:hinzu|ein))\b", re.I),
    re.compile(r"\b(registrier[e]? .+)\b", re.I),
    re.compile(r"\b(neues? objekt)\b", re.I),
    re.compile(r"\b(add (?:new )?object)\b", re.I),
    re.compile(r"\b(track (?:my|a|the)?)\b(.+)", re.I),
]

_NAME_PATTERNS = [
    re.compile(r"\bnennen? (?:das|den|die|es|ihn|sie|mein[em]?|meine)? (?:objekt )?(.+?) (?:wird|heißt|ist)\b (.+)", re.I),
    re.compile(r"\bbenenn[e]? (.+?) als (.+)\b", re.I),
    re.compile(r"\bcall (?:this|it|that|the object) (.+)\b", re.I),
    re.compile(r"\bname this (.+)\b", re.I),
]

_LIST_PATTERNS = [
    re.compile(r"\b(zeig? (?:mir )?alle(?: objekte)?)\b", re.I),
    re.compile(r"\b(was trackst du)\b", re.I),
    re.compile(r"\b(list[e]? (?:alle )objekte)\b", re.I),
    re.compile(r"\b(show all|list (?:all )?objects)\b", re.I),
]

_SYSTEM_PATTERNS = [
    re.compile(r"\b(wie (?:geht es dir|läuft es|funktionierst du|sp[aä]t)|hallo|guten (?:morgen|tag|abend))\b", re.I),
    re.compile(r"\b(status|system|uhrzeit|uhr|aktiv|online|bereit)\b", re.I),
    re.compile(r"\b(hello|hi|hey|what time is it|system status|are you active)\b", re.I),
    re.compile(r"wie viel uhr", re.I),
    re.compile(r"bist du (?:aktiv|online|da|bereit)", re.I),
]


def _extract_object_name(text: str) -> Optional[str]:
    """Strip common German/English fillers to get the object name."""
    stopwords = [
        r"\bwo ist\b", r"\bwo sind\b", r"\bwo liegt\b", r"\bwo liegen\b",
        r"\bwo hab ich\b", r"\bwo habe ich\b", r"\bsuche?\b", r"\bfinde?\b",
        r"\bzeig mir\b", r"\bsiehst du\b", r"\bist\b(?= .+ sichtbar)",
        r"\bmein\b", r"\bmeine\b", r"\bmeinen?\b", r"\bmeinem\b",
        r"\bden\b", r"\bdie\b", r"\bdas\b", r"\bein\b", r"\beine\b",
        r"\bwhere is\b", r"\bwhere are\b", r"\bfind my\b", r"\bfind the\b",
        r"\bwhere did i put\b", r"\bwhere did i leave\b",
        r"[?!.,;:]+$",
    ]
    result = text.strip()
    for pattern in stopwords:
        result = re.sub(pattern, "", result, flags=re.I).strip()
    return result if result else None


def parse_intent(text: str) -> IntentResponse:
    """Rule-based intent classification."""
    text_stripped = text.strip()

    for pattern in _FIND_PATTERNS:
        if pattern.search(text_stripped):
            obj_name = _extract_object_name(text_stripped)
            return IntentResponse(
                intent=Intent.FIND_OBJECT,
                confidence=0.85,
                slots={"object_name": obj_name or ""},
            )

    for pattern in _VISIBLE_PATTERNS:
        if pattern.search(text_stripped):
            obj_name = _extract_object_name(text_stripped)
            return IntentResponse(
                intent=Intent.CHECK_OBJECT_VISIBLE,
                confidence=0.80,
                slots={"object_name": obj_name or ""},
            )

    for pattern in _LIST_PATTERNS:
        if pattern.search(text_stripped):
            return IntentResponse(
                intent=Intent.LIST_OBJECTS,
                confidence=0.90,
                slots={},
            )

    for pattern in _ADD_PATTERNS:
        if pattern.search(text_stripped):
            obj_name = _extract_object_name(text_stripped)
            return IntentResponse(
                intent=Intent.ADD_OBJECT,
                confidence=0.75,
                slots={"object_name": obj_name or ""},
            )

    for pattern in _SYSTEM_PATTERNS:
        if pattern.search(text_stripped):
            return IntentResponse(
                intent=Intent.SYSTEM_INFO,
                confidence=0.90,
                slots={},
            )

    return IntentResponse(
        intent=Intent.UNKNOWN,
        confidence=0.0,
        slots={},
    )


# ── Intent handlers ───────────────────────────────────────────────────────────

async def _handle_find_object(
    db: AsyncSession, slots: dict[str, Any]
) -> tuple[str, dict[str, Any]]:
    object_name: str = slots.get("object_name", "").strip()

    if not object_name:
        return (
            "Ich habe keinen Objektnamen in deiner Anfrage erkannt. "
            "Bitte nenne mir den Namen des Objekts, nach dem du suchst.",
            {},
        )

    obj = await object_service.find_object_by_name(db, object_name)
    if obj is None:
        return (
            f"Ich kenne leider kein Objekt namens „{object_name}". "
            "Möchtest du es zu meiner Datenbank hinzufügen?",
            {"found": False, "object_name": object_name},
        )

    last_obs = await object_service.get_last_observation(db, obj.id)
    display_name = obj.user_name or obj.auto_label or "Unbekanntes Objekt"

    if last_obs is None:
        return (
            f"Ich habe „{display_name}" registriert, aber bisher noch nie gesehen.",
            {"found": True, "object_id": str(obj.id), "has_observation": False},
        )

    # Format position
    pos_text = ""
    if last_obs.position_x is not None and last_obs.position_y is not None:
        pos_text = (
            f"Position: {last_obs.position_x:.2f} m, {last_obs.position_y:.2f} m. "
        )

    # Format time delta
    now = datetime.now(timezone.utc)
    delta_sec = int((now - last_obs.timestamp.replace(tzinfo=timezone.utc)).total_seconds())
    if delta_sec < 60:
        time_text = f"vor {delta_sec} Sekunden"
    elif delta_sec < 3600:
        time_text = f"vor {delta_sec // 60} Minuten"
    else:
        time_text = f"vor {delta_sec // 3600} Stunden"

    is_visible = await object_service.is_currently_visible(db, obj.id)
    visibility_text = "Es ist gerade sichtbar." if is_visible else ""

    response = (
        f"„{display_name}" wurde zuletzt {time_text} gesehen. "
        f"{pos_text}{visibility_text}"
    ).strip()

    return response, {
        "found": True,
        "object_id": str(obj.id),
        "display_name": display_name,
        "last_seen_seconds_ago": delta_sec,
        "is_currently_visible": is_visible,
        "position_x": last_obs.position_x,
        "position_y": last_obs.position_y,
        "timestamp": last_obs.timestamp.isoformat(),
    }


async def _handle_check_visible(
    db: AsyncSession, slots: dict[str, Any]
) -> tuple[str, dict[str, Any]]:
    object_name: str = slots.get("object_name", "").strip()

    if not object_name:
        return "Welches Objekt meinst du?", {}

    obj = await object_service.find_object_by_name(db, object_name)
    if obj is None:
        return (
            f"Ich kenne leider kein Objekt namens „{object_name}".",
            {"found": False},
        )

    display_name = obj.user_name or obj.auto_label or "Unbekanntes Objekt"
    is_visible = await object_service.is_currently_visible(db, obj.id)

    if is_visible:
        response = f"Ja, „{display_name}" ist gerade im Bild zu sehen."
    else:
        response = f"Nein, „{display_name}" ist momentan nicht sichtbar."

    return response, {
        "found": True,
        "object_id": str(obj.id),
        "display_name": display_name,
        "is_currently_visible": is_visible,
    }


async def _handle_list_objects(
    db: AsyncSession,
) -> tuple[str, dict[str, Any]]:
    objects, total = await object_service.get_all_objects(db, limit=20)

    if total == 0:
        return "Ich verfolge derzeit keine Objekte.", {"total": 0, "objects": []}

    names = []
    for obj in objects:
        name = obj.user_name or obj.auto_label or str(obj.id)[:8]
        names.append(name)

    name_list = ", ".join(f"„{n}"" for n in names[:10])
    more = f" und {total - 10} weitere" if total > 10 else ""
    response = f"Ich verfolge {total} Objekt{'e' if total != 1 else ''}: {name_list}{more}."

    return response, {
        "total": total,
        "objects": [
            {
                "id": str(obj.id),
                "name": obj.user_name or obj.auto_label,
            }
            for obj in objects
        ],
    }


async def _handle_add_object(
    db: AsyncSession, slots: dict[str, Any]
) -> tuple[str, dict[str, Any]]:
    object_name: str = slots.get("object_name", "").strip()

    if not object_name:
        return (
            "Um ein neues Objekt hinzuzufügen, zeig es bitte der Kamera. "
            "Ich erkenne es automatisch.",
            {},
        )

    # Check if already exists
    existing = await object_service.find_object_by_name(db, object_name)
    if existing:
        display_name = existing.user_name or existing.auto_label or str(existing.id)
        return (
            f"„{display_name}" ist bereits in meiner Datenbank vorhanden.",
            {"already_exists": True, "object_id": str(existing.id)},
        )

    return (
        f"Um „{object_name}" hinzuzufügen, halte es bitte in die Kamera. "
        "Ich werde es dann automatisch erfassen und speichern.",
        {"object_name": object_name, "action_required": "show_to_camera"},
    )


async def _handle_system_info(db: AsyncSession) -> tuple[str, dict[str, Any]]:
    now = datetime.now(timezone.utc)
    _, total = await object_service.get_all_objects(db, limit=1)

    time_str = now.strftime("%H:%M Uhr")
    date_str = now.strftime("%d.%m.%Y")

    response = (
        f"Hallo! Es ist {time_str} am {date_str}. "
        f"Ich verfolge derzeit {total} aktive{'s' if total == 1 else ''} "
        f"Objekt{'' if total == 1 else 'e'}. "
        "Alle Systeme laufen normal."
    )

    return response, {
        "timestamp": now.isoformat(),
        "tracked_objects": total,
        "status": "healthy",
    }


# ── Main dispatcher ───────────────────────────────────────────────────────────

async def process_command(
    db: AsyncSession,
    text: str,
) -> VoiceCommandResponse:
    """
    Parse and handle a raw text command.
    Returns a VoiceCommandResponse with German response text.
    """
    import time
    t0 = time.monotonic()

    intent_result = parse_intent(text)
    intent = intent_result.intent
    slots = intent_result.slots

    try:
        if intent == Intent.FIND_OBJECT:
            response_text, data = await _handle_find_object(db, slots)

        elif intent == Intent.CHECK_OBJECT_VISIBLE:
            response_text, data = await _handle_check_visible(db, slots)

        elif intent == Intent.LIST_OBJECTS:
            response_text, data = await _handle_list_objects(db)

        elif intent == Intent.ADD_OBJECT:
            response_text, data = await _handle_add_object(db, slots)

        elif intent == Intent.SYSTEM_INFO:
            response_text, data = await _handle_system_info(db)

        else:
            response_text = (
                "Das habe ich leider nicht verstanden. "
                "Du kannst mich zum Beispiel fragen: „Wo sind meine Schlüssel?" "
                "oder „Was trackst du gerade?""
            )
            data = {}

        success = True
        error_message = None

    except Exception as exc:  # noqa: BLE001
        response_text = (
            "Es ist ein interner Fehler aufgetreten. Bitte versuche es erneut."
        )
        data = {}
        success = False
        error_message = str(exc)

    elapsed_ms = int((time.monotonic() - t0) * 1000)

    return VoiceCommandResponse(
        response_text=response_text,
        intent=intent,
        slots=slots,
        data=data,
        success=success,
        processing_time_ms=elapsed_ms,
    )


async def process_intent(
    db: AsyncSession,
    intent: str,
    slots: dict[str, Any],
) -> VoiceCommandResponse:
    """
    Lower-level dispatcher used when intent has already been resolved externally.
    """
    import time
    t0 = time.monotonic()

    try:
        if intent == Intent.FIND_OBJECT:
            response_text, data = await _handle_find_object(db, slots)
        elif intent == Intent.CHECK_OBJECT_VISIBLE:
            response_text, data = await _handle_check_visible(db, slots)
        elif intent == Intent.LIST_OBJECTS:
            response_text, data = await _handle_list_objects(db)
        elif intent == Intent.ADD_OBJECT:
            response_text, data = await _handle_add_object(db, slots)
        elif intent == Intent.SYSTEM_INFO:
            response_text, data = await _handle_system_info(db)
        else:
            response_text = (
                "Dieser Befehl wird noch nicht unterstützt."
            )
            data = {}

        success = True
        error_message = None

    except Exception as exc:  # noqa: BLE001
        response_text = "Es ist ein Fehler aufgetreten."
        data = {}
        success = False
        error_message = str(exc)

    elapsed_ms = int((time.monotonic() - t0) * 1000)

    return VoiceCommandResponse(
        response_text=response_text,
        intent=intent,
        slots=slots,
        data=data,
        success=success,
        processing_time_ms=elapsed_ms,
    )
