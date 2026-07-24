import os
from pathlib import Path
from typing import Any, Dict, List
from core.pipeline.base_task import BaseTask
from models.script import Script
from providers.tts.gtts_provider import GTTSProvider

class GenerateNarration(BaseTask):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.generated_audios: List[Path] = []

    async def run(self) -> Dict[str, Any]:
        """Gera a locução/narração em áudio (MP3) para cada uma das cenas do roteiro."""
        script_data = self.context["script_data"]
        script = Script(**script_data)
        
        # Recupera ou inicializa o provedor de TTS do contexto
        tts: GTTSProvider = self.context.get("tts_provider")
        if not tts:
            tts = GTTSProvider()
            self.context["tts_provider"] = tts

        # Pasta para salvar os arquivos físicos de áudio da execução atual
        exec_audio_dir = Path(f"./downloads_cache/narration/{self.execution_id}")
        exec_audio_dir.mkdir(parents=True, exist_ok=True)
        
        narration_report = {}
        self.generated_audios.clear()

        # Itera por todas as cenas e sintetiza a fala
        for scene in script.scenes:
            audio_filename = f"scene_{scene.scene_number}_narration.mp3"
            output_path = exec_audio_dir / audio_filename
            
            self.logger.info(f"[*] Sintetizando áudio para Cena {scene.scene_number}...")
            
            # Executa a síntese de áudio
            duration = await tts.synthesize(
                text=scene.narration_text,
                output_path=str(output_path),
                lang=script.language
            )
            
            self.generated_audios.append(output_path)
            
            # Salva o relatório do áudio gerado
            narration_report[str(scene.scene_number)] = {
                "local_path": str(output_path),
                "duration": round(duration, 2),
                "text": scene.narration_text
            }
            
            self.logger.info(f"   [OK] Áudio gerado. Duração: {round(duration, 2)}s.")

        return {"narration": narration_report}

    async def rollback(self) -> None:
        """Remove todos os arquivos físicos de áudio gerados em caso de falha."""
        self.logger.warning(f"[Rollback] Removendo {len(self.generated_audios)} arquivos de áudio gerados...")
        for audio_path in self.generated_audios:
            if audio_path.exists():
                try:
                    os.remove(audio_path)
                    self.logger.info(f"   [OK] Arquivo removido: {audio_path}")
                except Exception as e:
                    self.logger.error(f"   [Falha] Não foi possível remover {audio_path}: {e}")

    def get_inputs_to_hash(self) -> Dict[str, Any]:
        # O cache da narração depende diretamente do texto narrado de cada cena
        script_data = self.context["script_data"]
        return {
            "narration_texts": [scene["narration_text"] for scene in script_data["scenes"]],
            "language": script_data.get("language", "pt-BR")
        }
