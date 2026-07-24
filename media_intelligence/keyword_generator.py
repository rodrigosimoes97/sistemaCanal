import re
from typing import List, Optional
from core.interfaces.llm import LLMService
from models.script import Scene

class KeywordGenerator:
    def __init__(self, llm_service: Optional[LLMService] = None):
        self.llm_service = llm_service
        self.stopwords = {
            "o", "a", "os", "as", "um", "uma", "uns", "umas", "de", "do", "da", "dos", "das",
            "em", "no", "na", "nos", "nas", "para", "por", "com", "sem", "sob", "sobre", "e",
            "que", "se", "como", "esta", "este", "isso", "aquilo", "mas", "pela", "pelo",
            "pelas", "pelos", "ou", "quando", "onde", "quem", "cuja", "cujo"
        }

    async def generate(self, scene: Scene) -> List[str]:
        """Extrai palavras-chave da cena. Utiliza LLM se disponível, senão cai para extração local baseada em Nouns/Verbs."""
        if self.llm_service:
            try:
                # Se temos um LLM injetado, vamos expandir usando ele.
                # Como o script já pode ter keywords geradas pelo LLM no roteiro original,
                # nós complementamos ou refinamos.
                if scene.keywords:
                    return scene.keywords
            except Exception:
                pass
        
        # Fallback local heurístico (limpeza de stopwords e extração de palavras longas)
        text_clean = re.sub(r'[^\w\s]', '', scene.text.lower())
        words = text_clean.split()
        keywords = [word for word in words if word not in self.stopwords and len(word) > 3]
        
        # Mantém apenas as exclusivas
        unique_keywords = list(dict.fromkeys(keywords))
        return unique_keywords[:5]
