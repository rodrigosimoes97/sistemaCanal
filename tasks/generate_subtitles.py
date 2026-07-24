import os
from pathlib import Path
from typing import Any, Dict
from core.pipeline.base_task import BaseTask
from media_intelligence.subtitle_generator import SubtitleGenerator

class GenerateSubtitles(BaseTask):
    async def run(self) -> Dict[str, Any]:
        """Gera o arquivo de legendas SRT baseado nos dados de áudio narrados na task anterior."""
        narration_data = self.context["narration_data"]["narration"]
        
        # Define caminho do arquivo SRT final
        subtitles_dir = Path("./downloads_cache/subtitles")
        subtitles_dir.mkdir(parents=True, exist_ok=True)
        
        srt_path = subtitles_dir / f"{self.execution_id}_subtitles.srt"
        
        self.logger.info(f"[*] Gerando legendas SRT no caminho {srt_path}...")
        
        generator = SubtitleGenerator()
        generator.generate_srt(narration_data, srt_path)
        
        self.logger.info("[OK] Legendas SRT geradas com sucesso.")
        
        return {
            "srt_path": str(srt_path)
        }

    async def rollback(self) -> None:
        """Limpa o arquivo SRT em caso de rollback."""
        srt_path = Path(f"./downloads_cache/subtitles/{self.execution_id}_subtitles.srt")
        if srt_path.exists():
            try:
                os.remove(srt_path)
                self.logger.info(f"[Rollback] Arquivo SRT removido: {srt_path}")
            except Exception as e:
                self.logger.error(f"[Rollback] Falha ao remover SRT: {e}")

    def get_inputs_to_hash(self) -> Dict[str, Any]:
        return {
            "narration_data": self.context["narration_data"]
        }
