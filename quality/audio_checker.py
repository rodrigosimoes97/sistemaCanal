import os
import subprocess
import json
from pathlib import Path
from typing import Dict, Any

class AudioChecker:
    def check(self, video_path: str) -> Dict[str, Any]:
        """
        Valida a presença e as taxas de decibéis da trilha de áudio no arquivo composto:
        - Verifica se a trilha de áudio existe no arquivo.
        - Analisa se há áudio mudo ou volume muito baixo.
        """
        path = Path(video_path)
        if not path.exists():
            return {"status": "FAILED", "error": f"Arquivo {video_path} não existe."}

        try:
            # Comando ffprobe para verificar se existe stream de áudio
            cmd = [
                "ffprobe", "-v", "quiet", "-print_format", "json",
                "-show_streams", str(path)
            ]
            result = subprocess.run(cmd, capture_output=True, text=True, check=True)
            info = json.loads(result.stdout)
            
            audio_stream = next((s for s in info.get("streams", []) if s.get("codec_type") == "audio"), None)
            
            if not audio_stream:
                return {"status": "FAILED", "error": "Nenhuma trilha de áudio encontrada no arquivo composto."}

            codec = audio_stream.get("codec_name", "unknown")
            channels = int(audio_stream.get("channels", 2))
            sample_rate = int(audio_stream.get("sample_rate", 44100))

            # Analisa o volume médio e máximo do áudio usando ffmpeg volumedetect
            cmd_vol = [
                "ffmpeg", "-i", str(path), "-af", "volumedetect", "-f", "null", "-"
            ]
            result_vol = subprocess.run(cmd_vol, capture_output=True, text=True, check=True)
            output_vol = result_vol.stderr

            mean_volume = -91.0
            max_volume = -91.0

            # Extrai valores de decibéis do stderr do ffmpeg
            for line in output_vol.splitlines():
                if "mean_volume:" in line:
                    mean_volume = float(line.split("mean_volume:")[1].split("dB")[0].strip())
                elif "max_volume:" in line:
                    max_volume = float(line.split("max_volume:")[1].split("dB")[0].strip())

            # Se o volume máximo for extremamente baixo (silêncio total ou ruído muito baixo), gera erro
            if max_volume < -40.0:
                return {"status": "FAILED", "error": f"O vídeo parece estar mudo ou com volume extremamente baixo. Max Volume: {max_volume} dB"}

            return {
                "status": "PASSED",
                "metrics": {
                    "codec": codec,
                    "channels": channels,
                    "sample_rate_hz": sample_rate,
                    "mean_volume_db": mean_volume,
                    "max_volume_db": max_volume
                }
            }

        except Exception as e:
            return {"status": "FAILED", "error": f"Falha ao executar verificação de áudio no vídeo: {str(e)}"}
