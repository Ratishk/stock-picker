from __future__ import annotations

from fastapi import APIRouter

from earnings_tone_intelligence.config import get_settings

router = APIRouter(tags=["system"])
_settings = get_settings()


@router.get("/")
def root() -> dict[str, str]:
    return {
        "service": _settings.app_name,
        "health": f"{_settings.api_prefix}/health",
        "docs": "/docs",
    }
