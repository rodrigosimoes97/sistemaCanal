import json
from typing import Any, Dict
from core.pipeline.base_task import BaseTask
from quality.video_checker import VideoChecker
from quality.audio_checker import AudioChecker
from quality.subtitle_checker import SubtitleChecker
from quality.metadata_checker import MetadataChecker

class QualityAssuranceTask(BaseTask):
    async def run(self) -> Dict[str, Any]:
        """
        Executa as verificações de controle de qualidade final antes do encerramento do pipeline.
        Salva os resultados do QA na tabela qa_results no banco de dados SQLite.
        """
        self.logger.info("[*] Iniciando Verificações de Quality Assurance (Módulo 9)...")
        
        rendered_data = self.context["rendered_data"]
        final_video_path = rendered_data.get("final_video_path")
        srt_path = self.context["subtitles_data"].get("srt_path")
        script_title = self.context["script_data"].get("title_suggestion", "Vídeo Sem Título")
        
        # Mocks para descrição e tags de SEO caso não estejam explicitamente no contexto
        script_description = f"Vídeo incrível sobre {self.context['topic']}. Produzido de forma automatizada pelo AutoVideoDark."
        script_tags = self.context["script_data"].get("scenes", [{}])[0].get("keywords", ["autovideodark", "curiosidades"])

        # 1. Instancia checkers
        video_checker = VideoChecker()
        audio_checker = AudioChecker()
        subtitle_checker = SubtitleChecker()
        metadata_checker = MetadataChecker()

        # 2. Executa validações
        video_res = video_checker.check(final_video_path)
        audio_res = audio_checker.check(final_video_path)
        subtitle_res = subtitle_checker.check(srt_path)
        metadata_res = metadata_checker.check(script_title, script_description, script_tags)

        qa_results = {
            "video_integrity": video_res,
            "audio_track": audio_res,
            "subtitle_sync": subtitle_res,
            "metadata_seo": metadata_res
        }

        # 3. Registra no banco de dados
        import uuid
        for checker_name, res in qa_results.items():
            qa_id = f"qa_{uuid.uuid4().hex[:8]}"
            status = res["status"]
            details = json.dumps(res.get("metrics") or {"error": res.get("error")}, ensure_ascii=False)
            
            query = """
            INSERT INTO qa_results (id, pipeline_execution_id, checker_name, status, validation_details, checked_at)
            VALUES (?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
            """
            await self.db.db.execute(query, (qa_id, self.execution_id, checker_name, status, details))

        # 4. Avalia se o QA Geral passou
        failures = [k for k, v in qa_results.items() if v["status"] == "FAILED"]
        
        if failures:
            self.logger.error(f"[QA FALHOU] Checkers reprovados: {', '.join(failures)}")
            error_details = "; ".join([f"{k}: {qa_results[k].get('error')}" for k in failures])
            raise ValueError(f"Falta de controle de qualidade nos itens: {error_details}")
            
        self.logger.info("[QA APROVADO] Todos os testes de qualidade foram superados com sucesso!")
        return {"qa_results": qa_results}

    async def rollback(self) -> None:
        # Apenas removemos os registros desta execução da tabela qa_results em caso de rollback
        query = "DELETE FROM qa_results WHERE pipeline_execution_id = ?"
        await self.db.db.execute(query, (self.execution_id,))

    def get_inputs_to_hash(self) -> Dict[str, Any]:
        rendered_data = self.context.get("rendered_data") or {}
        subtitles_data = self.context.get("subtitles_data") or {}
        return {
            "final_video_path": rendered_data.get("final_video_path"),
            "srt_path": subtitles_data.get("srt_path")
        }
