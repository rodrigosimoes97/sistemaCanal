from pydantic import BaseModel, HttpUrl
from typing import Optional
from pathlib import Path

class MediaAsset(BaseModel):
    id: str
    provider: str
    url: str
    local_path: Optional[str] = None
    media_type: str  # "image" | "video"
    width: int
    height: int
    license_type: str = "unknown"
    attribution_required: bool = False
    attribution_text: Optional[str] = None
    quality_score: float = 0.0
