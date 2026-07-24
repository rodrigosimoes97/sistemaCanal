import os
from typing import Any, Dict, List
from pathlib import Path
from core.pipeline.base_task import BaseTask
from models.script import Script
from models.media import MediaAsset
from media_intelligence.scene_matcher import SceneMatcher
from media_intelligence.media_downloader import MediaDownloader
from media_intelligence.media_validator import MediaValidator
from database.validation_repository import ValidationRepository

class DownloadMedia(BaseTask):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.downloaded_files: List[Path] = []

    async def run(self) -> Dict[str, Any]:
        """Faz o matching final das mídias e executa downloads físicos."""
        script_data = self.context["script_data"]
        script = Script(**script_data)
        
        candidates_data = self.context["candidates_data"]["candidates"]
        
        # Deserializa candidatos
        candidates_by_scene = {}
        for k, v in candidates_data.items():
            candidates_by_scene[int(k)] = [MediaAsset(**asset) for asset in v]

        # 1. Matching com IA Validadora (Módulo 4: Vision Validation)
        llm = self.context["llm_provider"]
        val_repo = ValidationRepository(self.db.db)
        media_validator = MediaValidator(llm_service=llm, val_repo=val_repo, logger=self.logger)
        
        scene_matcher = SceneMatcher(media_validator=media_validator)
        matched = await scene_matcher.match_scenes(script, candidates_by_scene)

        # 2. Downloads
        format_dir = self.context["channel_data"].get("video_format", "horizontal")
        downloader = MediaDownloader(download_dir=Path(f"./downloads_cache/{format_dir}"))
        
        downloads_report = {}
        self.downloaded_files.clear()

        for scene_num, asset in matched.items():
            filename = f"scene_{scene_num}_{asset.provider}_{asset.id}.{'jpg' if asset.media_type == 'image' else 'mp4'}"
            self.logger.info(f"[*] Baixando mídia da Cena {scene_num}: {asset.url}...")
            
            local_path = await downloader.download(asset.url, filename)
            if local_path:
                self.downloaded_files.append(local_path)
                asset.local_path = str(local_path)
                downloads_report[str(scene_num)] = asset.model_dump()
                self.logger.info(f"   [OK] Download concluído para Cena {scene_num}.")
            else:
                self.logger.error(f"   [Falha] Erro ao baixar mídia para Cena {scene_num}.")
                raise IOError(f"Falha crítica ao baixar mídia para a cena {scene_num}.")

        return {"downloads": downloads_report}

    async def rollback(self) -> None:
        """Apaga todos os arquivos físicos baixados nesta tarefa em caso de falha."""
        self.logger.warning(f"[Rollback] Removendo {len(self.downloaded_files)} arquivos baixados parcialmente...")
        for file_path in self.downloaded_files:
            if file_path.exists():
                try:
                    os.remove(file_path)
                    self.logger.info(f"   [OK] Arquivo removido: {file_path}")
                except Exception as e:
                    self.logger.error(f"   [Falha] Não foi possível remover {file_path}: {e}")

    def get_inputs_to_hash(self) -> Dict[str, Any]:
        return {
            "candidates_data": self.context["candidates_data"]
        }
