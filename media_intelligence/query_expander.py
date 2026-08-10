from typing import List, Optional
from core.interfaces.llm import LLMService

class QueryExpander:
    def __init__(self, llm_service: Optional[LLMService] = None):
        self.llm_service = llm_service
        # Dicionário simples de fallback para testes offline de curiosidades
        self.offline_translation_dict = {
            "império romano": ["roman empire", "ancient rome", "roman soldier", "gladiator"],
            "roma": ["rome city", "colosseum", "roman ruins"],
            "oceano": ["ocean depths", "deep sea", "underwater", "abyss"],
            "ciência": ["science experiment", "laboratory", "physics", "chemistry"],
            "espaço": ["outer space", "universe", "galaxy", "nebula", "astronaut"],
            "planeta": ["planets", "solar system", "space telescope"],
            "curiosidade": ["amazing facts", "curiosities", "mystery", "secrets"],
            "natureza": ["wilderness", "forest", "mountains", "aerial nature"],
            "história": ["historical archive", "ancient history", "old manuscript"],
            "tecnologia": ["future technology", "cyberpunk", "artificial intelligence", "coding"],
            "computador": ["computer technology", "servers", "hacker screen"],
            "dinossauro": ["dinosaur cgi", "dinosaur museum", "prehistoric landscape", "jurassic forest", "dinosaur skeleton"],
            "dino": ["dinosaur cgi", "dinosaur museum", "prehistoric landscape", "jurassic forest", "dinosaur skeleton"],
            "pre-hist": ["prehistoric landscape", "ancient volcano", "dinosaur era", "primeval forest"],
            "pré-hist": ["prehistoric landscape", "ancient volcano", "dinosaur era", "primeval forest"]
        }

    async def expand(self, keywords: List[str], scene_text: str) -> List[str]:
        """Expande as palavras-chave para gerar termos de busca enriquecidos em inglês."""
        if self.llm_service:
            try:
                expanded = await self.llm_service.expand_queries(keywords, scene_text)
                if expanded:
                    return expanded
            except Exception as e:
                # Log ou fallback silencioso
                pass
        
        # Fallback Heurístico Local
        expanded_queries = []
        for kw in keywords:
            kw_lower = kw.lower().strip()
            # 1. Verifica se temos no dicionário offline
            found = False
            for key, translations in self.offline_translation_dict.items():
                if key in kw_lower or kw_lower in key:
                    expanded_queries.extend(translations)
                    found = True
            
            if not found:
                # Se não encontrou, apenas adiciona o termo original
                # (Idealmente as APIs lidam melhor com inglês, mas é um fallback aceitável)
                expanded_queries.append(kw_lower)
        
        # Remove duplicados mantendo a ordem
        final_queries = list(dict.fromkeys(expanded_queries))
        return final_queries[:8]
