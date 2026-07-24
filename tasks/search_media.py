from typing import Any, Dict, List
from core.pipeline.base_task import BaseTask
from models.script import Script
from models.channel import ChannelContext
from media_intelligence.keyword_generator import KeywordGenerator
from media_intelligence.query_expander import QueryExpander
from media_intelligence.media_searcher import MediaSearcher
from media_intelligence.media_ranker import MediaRanker
from media_intelligence.scene_designer import SceneDesigner
from providers.media.pexels import PexelsProvider
from providers.llm.gemini import GeminiProvider

class SearchMedia(BaseTask):
    async def run(self) -> Dict[str, Any]:
        """Extrai, expande e busca mídias concorrentes para todas as cenas."""
        # 1. Carrega o Roteiro gerado no passo anterior
        script_data = self.context["script_data"]
        script = Script(**script_data)
        
        # --- NOVO NO MÓDULO 4: SceneDesigner (Layouts & Markov Chain) ---
        designer = SceneDesigner()
        script = designer.design_layouts(script)
        # Atualiza o script no contexto com as possíveis alterações de mídia
        self.context["script_data"] = script.model_dump()
        
        # 2. Carrega configurações do canal do contexto
        channel_data = self.context["channel_data"]
        channel = ChannelContext(**channel_data)
        
        # Provedores
        llm: GeminiProvider = self.context["llm_provider"]
        pexels: PexelsProvider = self.context["pexels_provider"]
        
        keyword_gen = KeywordGenerator(llm_service=llm)
        query_expander = QueryExpander(llm_service=llm)
        media_searcher = MediaSearcher(providers=[pexels])
        media_ranker = MediaRanker(channel_context=channel)

        candidates_json = {}

        for scene in script.scenes:
            self.logger.info(f"[*] Processando busca de mídia para cena {scene.scene_number} ({scene.media_type})...")
            
            # A) Keywords
            keywords = await keyword_gen.generate(scene)
            scene.keywords = keywords
            
            # B) Expansão
            expanded = await query_expander.expand(keywords, scene.text)
            
            # C) Busca
            assets = await media_searcher.search(expanded, media_type=scene.media_type, limit_per_query=2)
            
            # D) Ranking
            ranked = media_ranker.rank(assets, scene)
            
            # Serializa mídias ranqueadas para salvar no dicionário
            candidates_json[str(scene.scene_number)] = [asset.model_dump() for asset in ranked]

        return {"candidates": candidates_json}

    async def rollback(self) -> None:
        pass

    def get_inputs_to_hash(self) -> Dict[str, Any]:
        # O cache depende do roteiro gerado e do formato do canal
        return {
            "script_data": self.context["script_data"],
            "video_format": self.context["channel_data"].get("video_format")
        }
