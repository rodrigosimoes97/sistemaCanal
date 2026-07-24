from typing import Protocol, Dict, Any
from models.media import MediaAsset
from models.script import Scene

class MediaValidatorProtocol(Protocol):
    async def validate(self, asset: MediaAsset, scene: Scene) -> Dict[str, Any]:
        """Valida a correspondência visual e semântica de um asset com o texto e contexto da cena."""
        ...
