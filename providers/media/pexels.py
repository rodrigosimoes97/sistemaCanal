import httpx
from typing import List, Optional
from core.interfaces.media_search import MediaSearchService
from models.media import MediaAsset

class PexelsProvider(MediaSearchService):
    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key
        self.headers = {"Authorization": api_key} if api_key else {}
        self.client = httpx.AsyncClient(timeout=15.0)

    async def search_images(self, query: str, limit: int = 5) -> List[MediaAsset]:
        """Busca imagens na API do Pexels. Se a API_KEY não for fornecida, gera respostas mockadas de alta qualidade."""
        if not self.api_key or self.api_key.startswith("your_") or self.api_key == "":
            return self._get_mock_assets(query, "image", limit)

        url = "https://api.pexels.com/v1/search"
        params = {"query": query, "per_page": limit}
        
        try:
            response = await self.client.get(url, params=params, headers=self.headers)
            if response.status_code != 200:
                return self._get_mock_assets(query, "image", limit)
            
            data = response.json()
            assets = []
            for photo in data.get("photos", []):
                # O Pexels fornece vários tamanhos de imagem (large2x, original, portrait, landscape, etc.)
                # Para formato vertical, o link "portrait" é ótimo!
                image_url = photo.get("src", {}).get("portrait", photo.get("src", {}).get("large"))
                assets.append(MediaAsset(
                    id=str(photo.get("id")),
                    provider="pexels",
                    url=image_url,
                    media_type="image",
                    width=photo.get("width", 0),
                    height=photo.get("height", 0),
                    license_type="Pexels License",
                    attribution_required=False,
                    attribution_text=f"Photo by {photo.get('photographer')} on Pexels"
                ))
            return assets
        except Exception:
            return self._get_mock_assets(query, "image", limit)

    async def search_videos(self, query: str, limit: int = 5) -> List[MediaAsset]:
        """Busca vídeos na API do Pexels. Se a API_KEY não for fornecida, gera respostas mockadas de alta qualidade."""
        if not self.api_key or self.api_key.startswith("your_") or self.api_key == "":
            return self._get_mock_assets(query, "video", limit)

        url = "https://api.pexels.com/videos/search"
        params = {"query": query, "per_page": limit}
        
        try:
            response = await self.client.get(url, params=params, headers=self.headers)
            if response.status_code != 200:
                return self._get_mock_assets(query, "video", limit)
            
            data = response.json()
            assets = []
            for video in data.get("videos", []):
                # Seleciona o melhor arquivo de vídeo (procura por mp4 e preferencialmente resoluções HD/FullHD)
                video_files = video.get("video_files", [])
                # Filtra arquivos mp4
                mp4_files = [f for f in video_files if f.get("file_type") == "video/mp4" or "mp4" in f.get("link", "")]
                if not mp4_files:
                    continue
                
                # Escolhe um arquivo com boa resolução intermediária (HD / FullHD)
                selected_file = mp4_files[0]
                for f in mp4_files:
                    if f.get("width", 0) >= 1080 or f.get("height", 0) >= 1080:
                        selected_file = f
                        break

                assets.append(MediaAsset(
                    id=str(video.get("id")),
                    provider="pexels",
                    url=selected_file.get("link"),
                    media_type="video",
                    width=selected_file.get("width", video.get("width", 0)),
                    height=selected_file.get("height", video.get("height", 0)),
                    license_type="Pexels License",
                    attribution_required=False,
                    attribution_text=f"Video by {video.get('user', {}).get('name', 'Pexels User')} on Pexels"
                ))
            return assets
        except Exception:
            return self._get_mock_assets(query, "video", limit)

    def _get_mock_assets(self, query: str, media_type: str, limit: int) -> List[MediaAsset]:
        """Gera mídias de simulação contendo links reais e funcionais da internet (imagens e vídeos livres)."""
        assets = []
        
        # URLs de alta qualidade públicas de teste (Unsplash para fotos verticais, Pexels CDN para vídeos)
        mock_images = [
            # Espaço/Ciência (Vertical)
            {"id": "mock_img_1", "url": "https://images.unsplash.com/photo-1506318137071-a8e063b4bec0?w=1080&auto=format&fit=crop", "width": 1080, "height": 1920, "author": "NASA"},
            # Natureza/Oceano (Vertical)
            {"id": "mock_img_2", "url": "https://images.unsplash.com/photo-1518837695005-2083093ee35b?w=1080&auto=format&fit=crop", "width": 1080, "height": 1920, "author": "Oceanist"},
            # História/Ruínas (Vertical)
            {"id": "mock_img_3", "url": "https://images.unsplash.com/photo-1552832230-c0197dd311b5?w=1080&auto=format&fit=crop", "width": 1080, "height": 1440, "author": "RomeTraveler"},
            # Curiosidade Geral
            {"id": "mock_img_4", "url": "https://images.unsplash.com/photo-1507525428034-b723cf961d3e?w=1080&auto=format&fit=crop", "width": 1080, "height": 1920, "author": "NatureLover"}
        ]

        mock_videos = [
            # Vídeo 1 de teste (Bunnies)
            {"id": "mock_vid_1", "url": "https://www.w3schools.com/html/mov_bbb.mp4", "width": 320, "height": 176, "author": "W3Schools"},
            # Vídeo 2 de teste (Bear)
            {"id": "mock_vid_2", "url": "https://www.w3schools.com/html/movie.mp4", "width": 320, "height": 240, "author": "W3Schools"},
            # Fallback
            {"id": "mock_vid_3", "url": "https://www.w3schools.com/html/mov_bbb.mp4", "width": 320, "height": 176, "author": "W3Schools"}
        ]

        sources = mock_images if media_type == "image" else mock_videos
        
        for i in range(min(limit, len(sources))):
            src = sources[i]
            assets.append(MediaAsset(
                id=src["id"],
                provider="pexels_mock",
                url=src["url"],
                media_type=media_type,
                width=src["width"],
                height=src["height"],
                license_type="Mock Creative Commons",
                attribution_required=False,
                attribution_text=f"Mock asset by {src['author']} for query '{query}'"
            ))
        return assets
    
    async def close(self):
        await self.client.aclose()
        
    def __del__(self):
        try:
            # Tenta fechar o client se não tiver sido fechado
            import asyncio
            loop = asyncio.get_event_loop()
            if loop.is_running():
                loop.create_task(self.client.aclose())
        except Exception:
            pass
