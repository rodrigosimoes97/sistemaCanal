from pydantic import BaseModel, Field
from typing import List

class Scene(BaseModel):
    scene_number: int
    text: str
    estimated_duration: float = Field(..., description="Duração estimada da cena em segundos")
    keywords: List[str] = Field(default_factory=list)
    media_type: str = Field("video", description="video | image")
    emotion: str = Field("neutral", description="Tom emocional da cena")
    narration_text: str

class Script(BaseModel):
    title_suggestion: str
    topic: str
    niche: str
    scenes: List[Scene]
    language: str = "pt-BR"
