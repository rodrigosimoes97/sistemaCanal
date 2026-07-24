import os
import subprocess
import json
from pathlib import Path
from typing import Dict, Any

class VideoChecker:
    def __init__(self, target_fps: float = 24.0):
        self.target_fps = target_fps

    def check(self, video_path: str) -> Dict[str, Any]:
        """
        Valida a integridade física do vídeo final:
        - Verifica se o arquivo existe e tem tamanho > 0.
        - Usa ffprobe para coletar dados do container (duração, FPS, resolução, decodificador).
        """
        path = Path(video_path)
        if not path.exists():
            return {"status": "FAILED", "error": f"Arquivo de vídeo {video_path} não existe."}
            
        file_size_mb = path.stat().st_size / (1024 * 1024)
        if file_size_mb == 0:
            return {"status": "FAILED", "error": "Arquivo de vídeo está vazio (0 bytes)."}

        try:
            # Comando ffprobe para extrair metadados do vídeo em formato JSON
            cmd = [
                "ffprobe", "-v", "quiet", "-print_format", "json",
                "-show_format", "-show_streams", str(path)
            ]
            result = subprocess.run(cmd, capture_output=True, text=True, check=True)
            info = json.loads(result.stdout)
            
            video_stream = next((s for s in info.get("streams", []) if s.get("codec_type") == "video"), None)
            
            if not video_stream:
                return {"status": "FAILED", "error": "Nenhuma trilha de vídeo foi encontrada no arquivo composto."}
                
            width = int(video_stream.get("width", 0))
            height = int(video_stream.get("height", 0))
            codec = video_stream.get("codec_name", "unknown")
            duration = float(info.get("format", {}).get("duration", 0.0))
            
            # FPS parser
            r_frame_rate = video_stream.get("r_frame_rate", "30/1")
            if "/" in r_frame_rate:
                num, den = map(int, r_frame_rate.split("/"))
                fps = num / den if den > 0 else 0.0
            else:
                fps = float(r_frame_rate)

            # Validações básicas de QA do vídeo composto
            if width == 0 or height == 0:
                return {"status": "FAILED", "error": f"Resolução inválida: {width}x{height}"}
            if duration < 1.0:
                return {"status": "FAILED", "error": f"Duração do vídeo curta demais: {duration}s"}

            return {
                "status": "PASSED",
                "metrics": {
                    "width": width,
                    "height": height,
                    "codec": codec,
                    "fps": round(fps, 2),
                    "duration_seconds": round(duration, 2),
                    "file_size_mb": round(file_size_mb, 2)
                }
            }

        except Exception as e:
            return {"status": "FAILED", "error": f"Falha ao executar ffprobe no vídeo: {str(e)}"}
