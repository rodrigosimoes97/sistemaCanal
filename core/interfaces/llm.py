from typing import Protocol, List
from models.script import Script, Scene
from models.media import MediaAsset

class LLMService(Protocol):
    async def generate_script(self, topic: str, niche: str, target_duration_seconds: int) -> Script:
        """Gera um roteiro baseado no tema, nicho e duração desejada."""
        ...

    async def expand_queries(self, keywords: List[str], scene_text: str) -> List[str]:
        """Expande palavras-chave brutas em consultas de busca visual mais ricas em inglês."""
        ...

    async def validate_media(self, media_url: str, media_type: str, scene_text: str) -> dict:
        """Valida o match semântico entre a mídia e o texto da cena."""
        ...

    async def design_scene_layouts(self, script: Script, visual_history: List[str]) -> List[str]:
        """Define o layout visual / tipo de mídia alternando conforme Markov Chain e histórico recente."""
        ...
