"""
Voice router.

Receives transcribed commands, processes them through the dialog manager,
persists logs, and returns German natural-language responses.
"""

from __future__ import annotations

import time

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import select, desc, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models import VoiceCommandLog
from app.schemas.voice import (
    VoiceCommandLogListResponse,
    VoiceCommandLogResponse,
    VoiceCommandRequest,
    VoiceCommandResponse,
)
from app.services import voice_service

router = APIRouter(prefix="/voice", tags=["voice"])


@router.post("/command", response_model=VoiceCommandResponse, status_code=status.HTTP_200_OK)
async def process_voice_command(
    body: VoiceCommandRequest,
    db: AsyncSession = Depends(get_db),
) -> VoiceCommandResponse:
    """
    Process a transcribed voice command through the dialog manager.

    The caller may optionally supply ``audio_base64`` for future speech-to-text
    integration; for now only ``text`` is used.
    """
    t0 = time.monotonic()

    response = await voice_service.process_command(db, body.text)

    # Persist log
    log = VoiceCommandLog(
        raw_text=body.text,
        intent=response.intent,
        slots=response.slots or None,
        response_text=response.response_text,
        success=response.success,
        error_message=None,
        processing_time_ms=response.processing_time_ms,
    )
    db.add(log)
    await db.flush()

    return response


@router.get("/commands/log", response_model=VoiceCommandLogListResponse)
async def get_command_log(
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    intent_filter: str | None = Query(None, max_length=100),
    db: AsyncSession = Depends(get_db),
) -> VoiceCommandLogListResponse:
    """Return recent voice command logs, newest first."""
    conditions = []
    if intent_filter:
        conditions.append(VoiceCommandLog.intent == intent_filter)

    count_stmt = select(func.count()).select_from(VoiceCommandLog)
    if conditions:
        count_stmt = count_stmt.where(*conditions)
    total = (await db.execute(count_stmt)).scalar_one()

    stmt = (
        select(VoiceCommandLog)
        .order_by(desc(VoiceCommandLog.timestamp))
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    if conditions:
        stmt = stmt.where(*conditions)

    result = await db.execute(stmt)
    logs = result.scalars().all()

    return VoiceCommandLogListResponse(
        items=[VoiceCommandLogResponse.model_validate(log) for log in logs],
        total=total,
    )
