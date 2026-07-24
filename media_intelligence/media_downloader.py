import os
import httpx
from pathlib import Path
from typing import Optional

class MediaDownloader:
    def __init__(self, download_dir: Path):
        self.download_dir = download_dir
        self.download_dir.mkdir(parents=True, exist_ok=True)

    async def download(self, url: str, filename: str) -> Optional[Path]:
        """Faz o download assíncrono de um arquivo a partir da URL e o salva no diretório configurado."""
        target_path = self.download_dir / filename
        
        # Se já existe o arquivo, retorna o caminho (evita baixar novamente - cache simples)
        if target_path.exists() and target_path.stat().st_size > 0:
            return target_path

        try:
            headers = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
            }
            async with httpx.AsyncClient(timeout=60.0, follow_redirects=True, headers=headers) as client:
                async with client.stream("GET", url) as response:
                    if response.status_code != 200:
                        print(f"      [Erro HTTP] Status: {response.status_code} na URL: {url}")
                        return None
                    
                    # Salva em blocos de 8192 bytes (chunking)
                    with open(target_path, "wb") as f:
                        async for chunk in response.aiter_bytes(chunk_size=8192):
                            f.write(chunk)
                            
            return target_path
        except Exception as e:
            print(f"      [Erro Conexão] Detalhes: {e}")
            # Em caso de falha de conexão ou timeout, remove arquivo parcial se criado
            if target_path.exists():
                try:
                    os.remove(target_path)
                except Exception:
                    pass
            return None
