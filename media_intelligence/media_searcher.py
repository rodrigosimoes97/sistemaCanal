import asyncio
from typing import List
from core.interfaces.media_search import MediaSearchService
from models.media import MediaAsset

class MediaSearcher:
    def __init__(self, providers: List[MediaSearchService]):
        self.providers = providers

    async def search(self, queries: List[str], media_type: str = "video", limit_per_query: int = 3) -> List[MediaAsset]:
        """Realiza buscas concorrentes nos provedores configurados para a lista de queries."""
        if not self.providers:
            return []

        tasks = []
        for provider in self.providers:
            for query in queries:
                if media_type == "video":
                    tasks.append(provider.search_videos(query, limit=limit_per_query))
                else:
                    tasks.append(provider.search_images(query, limit=limit_per_query))

        # Executa todas as buscas concorrentemente
        results = await asyncio.gather(*tasks, return_exceptions=True)

        all_assets = []
        for res in results:
            if isinstance(res, list):
                all_assets.extend(res)
            elif isinstance(res, Exception):
                # Captura erros de API sem quebrar as outras requisições
                pass

        # Remover duplicatas por URL ou ID do provedor para garantir assets únicos
        seen_ids = set()
        unique_assets = []
        for asset in all_assets:
            unique_key = f"{asset.provider}_{asset.id}"
            if unique_key not in seen_ids:
                seen_ids.add(unique_key)
                unique_assets.append(asset)

        return unique_assets
