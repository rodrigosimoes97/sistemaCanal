import os
from pathlib import Path
from typing import Any, Dict, List
from core.pipeline.base_task import BaseTask
from models.script import Script
from media_intelligence.video_editor import VideoEditor

class RenderVideo(BaseTask):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.temp_clips: List[Path] = []
        self.output_files: List[Path] = []

    async def run(self) -> Dict[str, Any]:
        """Orquestra a geração de clipes, concatenação e aplicação de legendas via FFmpeg."""
        script_data = self.context["script_data"]
        script = Script(**script_data)
        
        downloads_data = self.context["downloads_data"]["downloads"]
        narration_data = self.context["narration_data"]["narration"]
        subtitles_data = self.context["subtitles_data"]
        srt_path = subtitles_data["srt_path"]
        
        video_format = self.context["channel_data"].get("video_format", "horizontal")
        
        # Pasta de saída para os arquivos renderizados
        output_dir = Path("./downloads_cache/rendered_videos")
        output_dir.mkdir(parents=True, exist_ok=True)
        
        editor = VideoEditor()
        self.temp_clips.clear()
        self.output_files.clear()
        
        # 1. Renderiza clipes individuais de cada cena unindo mídia + áudio
        sorted_scenes = sorted(downloads_data.keys(), key=int)
        for scene_key in sorted_scenes:
            media_asset = downloads_data[scene_key]
            narr_data = narration_data[scene_key]
            
            media_path = media_asset["local_path"]
            audio_path = narr_data["local_path"]
            duration = narr_data["duration"]
            
            clip_path = output_dir / f"{self.execution_id}_scene_{scene_key}_clip.mp4"
            self.logger.info(f"[*] Renderizando Clipe Temporário para Cena {scene_key}...")
            
            success = await editor.render_scene_clip(
                media_path=media_path,
                audio_path=audio_path,
                duration=duration,
                output_clip_path=str(clip_path),
                video_format=video_format
            )
            
            if not success:
                raise RuntimeError(f"Falha ao gerar clipe de vídeo para a cena {scene_key}.")
                
            self.temp_clips.append(clip_path)

        # 2. Concatena todos os clipes individuais em um vídeo sem legenda
        raw_video_path = output_dir / f"{self.execution_id}_raw_video.mp4"
        self.logger.info("[*] Concatenando clipes de vídeo das cenas...")
        
        success = await editor.concatenate_clips(
            clip_paths=[str(p) for p in self.temp_clips],
            output_video_path=str(raw_video_path)
        )
        if not success:
            raise RuntimeError("Falha na concatenação dos clipes do vídeo.")
        self.output_files.append(raw_video_path)

        # 3. Queima as legendas SRT no vídeo final (hardsub)
        final_video_path = output_dir / f"{self.execution_id}_final_video.mp4"
        self.logger.info("[*] Embutindo legendas no vídeo final...")
        
        success = await editor.burn_subtitles(
            input_video_path=str(raw_video_path),
            srt_path=srt_path,
            output_video_path=str(final_video_path)
        )
        if not success:
            raise RuntimeError("Falha ao embutir legendas no vídeo final.")
        self.output_files.append(final_video_path)

        # Limpa clipes temporários das cenas para não gastar espaço em disco
        self._cleanup_temp_clips()

        return {
            "raw_video_path": str(raw_video_path),
            "final_video_path": str(final_video_path)
        }

    async def rollback(self) -> None:
        """Limpa qualquer arquivo gerado na tarefa em caso de falhas."""
        self._cleanup_temp_clips()
        self.logger.warning(f"[Rollback] Removendo arquivos de vídeo gerados...")
        for path in self.output_files:
            if path.exists():
                try:
                    os.remove(path)
                    self.logger.info(f"   [OK] Removido: {path}")
                except Exception as e:
                    self.logger.error(f"   [Falha] Não foi possível remover {path}: {e}")

    def _cleanup_temp_clips(self):
        """Método auxiliar de limpeza dos arquivos temporários de cenas."""
        if self.temp_clips:
            self.logger.info("[*] Removendo clipes temporários de cena...")
            for clip_path in self.temp_clips:
                if clip_path.exists():
                    try:
                        os.remove(clip_path)
                    except Exception:
                        pass
            self.temp_clips.clear()

    def get_inputs_to_hash(self) -> Dict[str, Any]:
        return {
            "downloads_data": self.context["downloads_data"],
            "narration_data": self.context["narration_data"],
            "subtitles_data": self.context["subtitles_data"],
            "video_format": self.context["channel_data"].get("video_format")
        }
