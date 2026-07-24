from pydantic import BaseModel

class ChannelContext(BaseModel):
    channel_id: str
    name: str
    niche: str
    language: str = "pt-BR"
    video_format: str = "vertical"  # "horizontal" (16:9) | "vertical" (9:16)
    tts_provider: str = "google"
    tts_voice_id: str = "pt-BR-Wavenet-B"
    llm_provider: str = "gemini"
