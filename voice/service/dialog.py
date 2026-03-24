from __future__ import annotations

import httpx
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, Optional
from loguru import logger

from .nlu import NLUService, Intent


@dataclass
class DialogResponse:
    response_text: str
    intent: str
    data: Dict[str, Any] = field(default_factory=dict)
    success: bool = True


class DialogManager:
    """Orchestrates NLU → backend API → natural-language response generation."""

    def __init__(self, backend_url: str):
        self.backend_url = backend_url.rstrip("/")
        self._nlu = NLUService()
        self._http = httpx.AsyncClient(timeout=5.0)

    async def handle_command(self, text: str) -> DialogResponse:
        """Process a text command and return a DialogResponse."""
        nlu_result = self._nlu.parse(text)
        intent = nlu_result.intent
        slots = nlu_result.slots
        logger.debug(f"NLU: intent={intent}, slots={slots}, confidence={nlu_result.confidence}")

        try:
            if intent == Intent.FIND_OBJECT:
                return await self._handle_find_object(slots)

            if intent == Intent.CHECK_OBJECT_VISIBLE:
                return await self._handle_check_visible(slots)

            if intent == Intent.ADD_OBJECT:
                return await self._handle_add_object(slots, text)

            if intent == Intent.SYSTEM_INFO:
                return self._handle_system_info()

        except httpx.RequestError as exc:
            logger.error(f"Backend request error: {exc}")
            return DialogResponse(
                response_text="Entschuldigung, ich konnte keine Verbindung zum Server herstellen.",
                intent=intent.value,
                success=False,
            )

        # UNKNOWN fallback
        return DialogResponse(
            response_text=(
                "Das habe ich leider nicht verstanden. "
                "Du kannst fragen: 'Wo ist mein Schlüssel?' "
                "oder 'Siehst du gerade meinen Teller?'"
            ),
            intent=Intent.UNKNOWN.value,
            success=False,
        )

    # ------------------------------------------------------------------
    # Intent handlers
    # ------------------------------------------------------------------

    async def _handle_find_object(self, slots: Dict[str, str]) -> DialogResponse:
        object_name = slots.get("object_name", "")
        if not object_name:
            return DialogResponse(
                response_text="Welches Objekt suchst du? Bitte nenne den Namen.",
                intent=Intent.FIND_OBJECT.value,
                success=False,
            )

        # Search objects
        resp = await self._http.get(
            f"{self.backend_url}/objects",
            params={"search": object_name},
        )
        resp.raise_for_status()
        objects = resp.json()

        if not objects:
            return DialogResponse(
                response_text=f"Ich konnte '{object_name}' nicht in meiner Datenbank finden.",
                intent=Intent.FIND_OBJECT.value,
                data={"query": object_name},
                success=False,
            )

        obj = objects[0]
        obj_id = obj.get("id")
        display_name = obj.get("user_name") or obj.get("auto_label") or object_name

        # Get last observation
        obs_resp = await self._http.get(
            f"{self.backend_url}/objects/{obj_id}/observations",
            params={"page_size": 1},
        )
        observations_data = obs_resp.json() if obs_resp.status_code == 200 else {}
        observations = observations_data.get("items", []) if isinstance(observations_data, dict) else []

        if observations:
            obs = observations[0]
            last_seen_raw = obs.get("timestamp") or obs.get("created_at", "")
            try:
                dt = datetime.fromisoformat(last_seen_raw.replace("Z", "+00:00"))
                time_str = dt.strftime("%H:%M Uhr")
            except (ValueError, AttributeError):
                time_str = last_seen_raw or "unbekannt"

            bbox = obs.get("bounding_box") or obs.get("bbox") or {}
            x = bbox.get("x", 0.0)
            y = bbox.get("y", 0.0)

            response_text = (
                f"Dein {display_name} wurde zuletzt um {time_str} "
                f"bei Position ({x:.1f}m, {y:.1f}m) gesehen."
            )
        else:
            response_text = (
                f"Ich habe '{display_name}' in der Datenbank gefunden, "
                "aber es liegen keine aktuellen Positions­daten vor."
            )

        return DialogResponse(
            response_text=response_text,
            intent=Intent.FIND_OBJECT.value,
            data={"object": obj, "observations": observations},
        )

    async def _handle_check_visible(self, slots: Dict[str, str]) -> DialogResponse:
        object_name = slots.get("object_name", "")
        if not object_name:
            return DialogResponse(
                response_text="Welches Objekt soll ich suchen? Bitte nenne den Namen.",
                intent=Intent.CHECK_OBJECT_VISIBLE.value,
                success=False,
            )

        # Resolve object id
        resp = await self._http.get(
            f"{self.backend_url}/objects",
            params={"search": object_name},
        )
        resp.raise_for_status()
        objects = resp.json()

        if not objects:
            return DialogResponse(
                response_text=f"Ich kenne kein Objekt namens '{object_name}'.",
                intent=Intent.CHECK_OBJECT_VISIBLE.value,
                success=False,
            )

        obj = objects[0]
        obj_id = obj.get("id")
        display_name = obj.get("user_name") or obj.get("auto_label") or object_name

        vis_resp = await self._http.get(f"{self.backend_url}/objects/{obj_id}/visible")
        vis_resp.raise_for_status()
        vis_data = vis_resp.json()
        is_visible = vis_data.get("is_currently_visible", False)

        if is_visible:
            response_text = f"Ja, ich sehe {display_name} gerade."
        else:
            response_text = f"Nein, {display_name} ist momentan nicht in Sichtweite."

        return DialogResponse(
            response_text=response_text,
            intent=Intent.CHECK_OBJECT_VISIBLE.value,
            data={"object": obj, "visible": is_visible},
        )

    async def _handle_add_object(self, slots: Dict[str, str], raw_text: str) -> DialogResponse:
        object_name = slots.get("object_name", "")
        if not object_name:
            return DialogResponse(
                response_text="Wie soll das Objekt heißen? Bitte nenne den Namen.",
                intent=Intent.ADD_OBJECT.value,
                success=False,
            )

        return DialogResponse(
            response_text=(
                f"Verstanden. Ich merke mir den Namen '{object_name}'. "
                "Bitte zeige das Objekt der Kamera, damit ich es speichern kann."
            ),
            intent=Intent.ADD_OBJECT.value,
            data={"object_name": object_name},
        )

    def _handle_system_info(self) -> DialogResponse:
        now = datetime.now()
        time_str = now.strftime("%H:%M Uhr")
        date_str = now.strftime("%A, %d. %B %Y")
        response_text = f"Es ist {time_str}, {date_str}. Das System ist aktiv und betriebsbereit."
        return DialogResponse(
            response_text=response_text,
            intent=Intent.SYSTEM_INFO.value,
            data={"time": now.isoformat()},
        )

    async def close(self):
        await self._http.aclose()
