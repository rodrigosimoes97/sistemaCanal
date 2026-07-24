from typing import Any, Dict
from core.pipeline.base_task import BaseTask
from providers.llm.gemini import GeminiProvider

class GenerateScript(BaseTask):
    async def run(self) -> Dict[str, Any]:
        """Gera o roteiro estruturado utilizando a API de LLM."""
        topic = self.context["topic"]
        niche = self.context["niche"]
        duration = self.context.get("target_duration_seconds", 45)
        
        # Recupera o provedor de LLM instanciado no bootstrap/contexto
        llm: GeminiProvider = self.context["llm_provider"]
        
        # Gera o roteiro
        script_obj = await llm.generate_script(topic, niche, duration)
        
        # Retorna o dicionário de dados (será salvo em output_data no banco)
        return script_obj.model_dump()

    async def rollback(self) -> None:
        # Nenhuma ação física é necessária para desfazer geração de roteiro
        pass

    def get_inputs_to_hash(self) -> Dict[str, Any]:
        return {
            "topic": self.context["topic"],
            "niche": self.context["niche"],
            "target_duration_seconds": self.context.get("target_duration_seconds", 45)
        }
