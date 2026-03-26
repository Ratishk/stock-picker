from __future__ import annotations

from fastapi import APIRouter

from earnings_tone_intelligence.time_utils import utcnow_naive


router = APIRouter(tags=["health"])


@router.get("/health")
def health() -> dict[str, object]:
    return {"status": "ok", "timestamp": utcnow_naive().isoformat()}
