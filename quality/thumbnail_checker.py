import os
from pathlib import Path
from typing import Dict, Any

class ThumbnailChecker:
    def check(self, thumbnail_path: str) -> Dict[str, Any]:
        """
        Valida a integridade física da imagem de capa/thumbnail:
        - Verifica se a imagem existe e se o tamanho do arquivo respeita o limite do YouTube (2MB).
        - Verifica a resolução correta da imagem se o OpenCV estiver disponível (ideal: 1280x720).
        """
        path = Path(thumbnail_path)
        if not path.exists():
            return {"status": "FAILED", "error": f"Arquivo de thumbnail {thumbnail_path} não existe."}

        file_size_bytes = path.stat().st_size
        file_size_mb = file_size_bytes / (1024 * 1024)

        # YouTube limita capas em 2MB
        if file_size_mb > 2.0:
            return {
                "status": "FAILED",
                "error": f"Tamanho da thumbnail excedeu o limite máximo do YouTube (2MB). Atual: {round(file_size_mb, 2)} MB"
            }

        if file_size_bytes == 0:
            return {"status": "FAILED", "error": "Arquivo da thumbnail está vazio (0 bytes)."}

        # Validação de resolução via OpenCV
        try:
            import cv2
            img = cv2.imread(str(path))
            if img is None:
                return {"status": "FAILED", "error": "Não foi possível carregar a imagem da thumbnail (imagem corrompida)."}
                
            height, width = img.shape[:2]
            
            # YouTube recomenda 1280x720 de resolução
            if width < 640 or height < 360:
                return {
                    "status": "FAILED", 
                    "error": f"Resolução de thumbnail muito baixa para o YouTube: {width}x{height} (Mínimo: 640x360)."
                }
                
            return {
                "status": "PASSED",
                "metrics": {
                    "width": width,
                    "height": height,
                    "file_size_mb": round(file_size_mb, 3),
                    "recommended_aspect_ratio_16_9": round(width / height, 2) == 1.78
                }
            }
        except ImportError:
            # Fallback se o PIL estiver disponível
            try:
                from PIL import Image
                with Image.open(path) as img:
                    width, height = img.size
                return {
                    "status": "PASSED",
                    "metrics": {
                        "width": width,
                        "height": height,
                        "file_size_mb": round(file_size_mb, 3)
                    }
                }
            except Exception as e:
                return {"status": "FAILED", "error": f"Não foi possível abrir a imagem usando PIL: {str(e)}"}
        except Exception as e:
            return {"status": "FAILED", "error": f"Erro de processamento de imagem na thumbnail: {str(e)}"}
