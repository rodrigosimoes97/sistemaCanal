import uuid
import logging
from typing import Dict, Any, List
from database.repository import DBRepository
from core.pipeline.base_task import BaseTask
from tasks.generate_script import GenerateScript
from tasks.search_media import SearchMedia
from tasks.download_media import DownloadMedia
from tasks.generate_narration import GenerateNarration
from tasks.generate_subtitles import GenerateSubtitles
from tasks.render_video import RenderVideo

class TaskPipeline:
    def __init__(
        self, 
        channel_data: Dict[str, Any], 
        topic: str, 
        niche: str, 
        target_duration_seconds: int,
        providers: Dict[str, Any],
        db_repo: DBRepository,
        logger: logging.Logger
    ):
        self.channel_data = channel_data
        self.topic = topic
        self.niche = niche
        self.target_duration_seconds = target_duration_seconds
        self.providers = providers
        self.db = db_repo
        self.logger = logger
        
        # ID exclusivo de execução do pipeline
        self.execution_id = f"exec_{uuid.uuid4().hex[:8]}"
        
        # Contexto de execução compartilhado entre as tasks
        self.context = {
            "topic": self.topic,
            "niche": self.niche,
            "target_duration_seconds": self.target_duration_seconds,
            "channel_data": self.channel_data,
            "llm_provider": self.providers["llm"],
            "pexels_provider": self.providers["media"],
            "tts_provider": self.providers.get("tts"),
            # Outputs das tarefas serão guardados aqui
            "script_data": None,
            "candidates_data": None,
            "downloads_data": None,
            "narration_data": None,
            "subtitles_data": None,
            "rendered_data": None
        }

    async def execute(self) -> Dict[str, Any]:
        """Orquestra a execução sequencial do pipeline com suporte a rollback e checkpoint."""
        self.logger.info(f"[*] Iniciando Pipeline de Geração. ID Execução: {self.execution_id}")
        
        # Registra a execução no banco de dados
        await self.db.create_pipeline_execution(
            execution_id=self.execution_id,
            channel_id=self.channel_data["channel_id"],
            topic=self.topic
        )

        try:
            # --- TAREFA 1: Geração de Roteiro ---
            task_script = GenerateScript(self.execution_id, self.context, self.db, self.logger)
            script_output = await task_script.execute()
            self.context["script_data"] = script_output

            # --- TAREFA 2: Busca de Mídias Candidatas ---
            task_search = SearchMedia(self.execution_id, self.context, self.db, self.logger)
            search_output = await task_search.execute()
            self.context["candidates_data"] = search_output

            # --- TAREFA 3: Download de Mídias ---
            task_download = DownloadMedia(self.execution_id, self.context, self.db, self.logger)
            download_output = await task_download.execute()
            self.context["downloads_data"] = download_output

            # --- TAREFA 4: Geração de Narração TTS (Módulo 5) ---
            task_narration = GenerateNarration(self.execution_id, self.context, self.db, self.logger)
            narration_output = await task_narration.execute()
            self.context["narration_data"] = narration_output

            # --- TAREFA 5: Geração de Legendas SRT (Módulo 5) ---
            task_subtitles = GenerateSubtitles(self.execution_id, self.context, self.db, self.logger)
            subtitles_output = await task_subtitles.execute()
            self.context["subtitles_data"] = subtitles_output

            # --- TAREFA 6: Renderização do Vídeo Final (Módulo 6) ---
            task_render = RenderVideo(self.execution_id, self.context, self.db, self.logger)
            render_output = await task_render.execute()
            self.context["rendered_data"] = render_output

            # --- TAREFA 7: Quality Assurance (Módulo 9) ---
            from tasks.quality_assurance import QualityAssuranceTask
            task_qa = QualityAssuranceTask(self.execution_id, self.context, self.db, self.logger)
            qa_output = await task_qa.execute()
            self.context["qa_data"] = qa_output

            # Se chegou até aqui sem erros, finaliza com sucesso no banco
            await self.db.update_pipeline_execution_status(self.execution_id, "SUCCESS")
            self.logger.info(f"[+] Pipeline de Geração {self.execution_id} concluído com SUCESSO!")
            
            return {
                "execution_id": self.execution_id,
                "status": "SUCCESS",
                "script": self.context["script_data"],
                "downloads": self.context["downloads_data"],
                "narration": self.context["narration_data"],
                "subtitles": self.context["subtitles_data"],
                "rendered": self.context["rendered_data"],
                "qa": self.context["qa_data"]
            }

        except Exception as e:
            # Em caso de erro em qualquer task, marca o pipeline como FAILED
            self.logger.error(f"[!] Falha no Pipeline {self.execution_id}: {e}")
            await self.db.update_pipeline_execution_status(self.execution_id, "FAILED")
            
            return {
                "execution_id": self.execution_id,
                "status": "FAILED",
                "error": str(e)
            }
