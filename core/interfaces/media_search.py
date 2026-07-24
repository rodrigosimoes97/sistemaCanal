from typing import Protocol, List
from models.media import MediaAsset

class MediaSearchService(Protocol):
    async def search_images(self, query: str, limit: int = 5) -> List[MediaAsset]:
        """Realiza busca de imagens de acordo com a query fornecida."""
        ...

    async def search_videos(self, query: str, limit: int = 5) -> List[MediaAsset]:
        """Realiza busca de vídeos de acordo com a query fornecida."""
        ...
