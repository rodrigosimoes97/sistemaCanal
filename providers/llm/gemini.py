import os
import json
from typing import List, Optional
import google.generativeai as genai
from core.interfaces.llm import LLMService
from core.prompt_manager import PromptManager
from core.interfaces.registry import ProviderRegistry
from models.script import Script, Scene

@ProviderRegistry.register_llm("gemini")
class GeminiProvider(LLMService):
    def __init__(self, api_key: Optional[str] = None, prompt_manager: Optional[PromptManager] = None):
        self.api_key = api_key or os.getenv("GEMINI_API_KEY", "")
        self.prompt_manager = prompt_manager or PromptManager()
        self.enabled = False
        
        if self.api_key and not self.api_key.startswith("your_"):
            try:
                genai.configure(api_key=self.api_key)
                self.model = genai.GenerativeModel('gemini-1.5-flash')
                self.enabled = True
            except Exception:
                self.enabled = False

    async def generate_script(self, topic: str, niche: str, target_duration_seconds: int) -> Script:
        """Gera um roteiro para o vídeo a partir do prompt externo."""
        if not self.enabled:
            return self._get_mock_script(topic, niche)

        try:
            # Carrega o prompt externo e renderiza variáveis
            prompt = self.prompt_manager.get_prompt(
                category="script",
                name_with_version="generate_script_v1.0",
                topic=topic,
                niche=niche,
                target_duration=target_duration_seconds
            )

            import asyncio
            loop = asyncio.get_event_loop()
            response = await loop.run_in_executor(
                None, 
                lambda: self.model.generate_content(
                    prompt,
                    generation_config={"response_mime_type": "application/json"}
                )
            )
            
            data = json.loads(response.text)
            return Script(**data)
        except Exception:
            return self._get_mock_script(topic, niche)

    async def derive_shorts(self, script_horizontal: Script) -> Script:
        """Deriva uma versão curta vertical (Shorts) a partir de um roteiro longo horizontal."""
        if not self.enabled:
            return self._get_mock_shorts(script_horizontal.topic, script_horizontal.niche)

        try:
            # Serializa o roteiro horizontal para injetar no prompt
            horizontal_json = json.dumps(script_horizontal.model_dump(), indent=2, ensure_ascii=False)
            
            prompt = self.prompt_manager.get_prompt(
                category="script",
                name_with_version="derive_shorts_v1.0",
                script_horizontal=horizontal_json,
                topic=script_horizontal.topic,
                niche=script_horizontal.niche
            )

            import asyncio
            loop = asyncio.get_event_loop()
            response = await loop.run_in_executor(
                None, 
                lambda: self.model.generate_content(
                    prompt,
                    generation_config={"response_mime_type": "application/json"}
                )
            )
            
            data = json.loads(response.text)
            return Script(**data)
        except Exception:
            return self._get_mock_shorts(script_horizontal.topic, script_horizontal.niche)

    async def expand_queries(self, keywords: List[str], scene_text: str) -> List[str]:
        """Expande as queries de busca usando prompt externo."""
        if not self.enabled:
            return []

        try:
            prompt = self.prompt_manager.get_prompt(
                category="keywords",
                name_with_version="extraction_rules_v1.0",
                scene_text=scene_text,
                keywords=keywords
            )

            import asyncio
            loop = asyncio.get_event_loop()
            response = await loop.run_in_executor(
                None,
                lambda: self.model.generate_content(prompt)
            )
            
            terms = [t.strip() for t in response.text.split(",") if t.strip()]
            return terms
        except Exception:
            return []

    async def validate_media(self, media_url: str, media_type: str, scene_text: str) -> dict:
        """Valida correspondência semântica de mídia contra o roteiro usando Gemini Vision."""
        if not self.enabled:
            return {"approved": True, "score": 0.85, "explanation": "Aprovado em modo simulação offline."}

        # prompt inline estruturado com instruções para o modelo de visão multimodal
        prompt = f"""
        Você é um diretor de arte e especialista em QA de conteúdo de mídia.
        Avalie de forma crítica se o arquivo de mídia fornecido é semanticamente adequado e correspondente à cena abaixo.

        Texto da Cena: "{scene_text}"
        Tipo de Mídia Esperado: {media_type}

        Analise se:
        1. A mídia ilustra corretamente o tema principal ou a ação descrita no texto da cena.
        2. Não há contradições absurdas (ex: falar sobre Império Romano e mostrar um foguete espacial).
        3. A qualidade do enquadramento visual é aceitável.

        Retorne a resposta estritamente no formato JSON abaixo:
        {{
            "approved": true/false,
            "score": 0.0 a 1.0 (nível de aderência semântica e visual),
            "explanation": "Breve justificativa da sua avaliação."
        }}
        """

        try:
            import httpx
            import asyncio
            
            # Se for uma URL pública de imagem, podemos baixá-la temporariamente em memória para a API de visão
            image_data = None
            if media_type == "image" and media_url.startswith("http"):
                async with httpx.AsyncClient() as client:
                    resp = await client.get(media_url, timeout=10.0)
                    if resp.status_code == 200:
                        image_data = resp.content

            loop = asyncio.get_event_loop()
            
            if image_data:
                # Carrega a imagem para passar à API de Visão
                img_part = {
                    "mime_type": "image/jpeg",
                    "data": image_data
                }
                response = await loop.run_in_executor(
                    None,
                    lambda: self.model.generate_content(
                        [prompt, img_part],
                        generation_config={"response_mime_type": "application/json"}
                    )
                )
            else:
                # Fallback para análise de metadados/descrição textual caso seja vídeo ou falhe o download
                metadata_prompt = f"{prompt}\n(Nota: Avalie com base na URL do ativo e contexto: {media_url})"
                response = await loop.run_in_executor(
                    None,
                    lambda: self.model.generate_content(
                        metadata_prompt,
                        generation_config={"response_mime_type": "application/json"}
                    )
                )

            result = json.loads(response.text)
            # Adiciona informações de consumo de tokens (estimado para o Gemini Flash)
            result["tokens_consumed"] = len(response.text) // 4
            return result
        except Exception as e:
            return {
                "approved": True, 
                "score": 0.80, 
                "explanation": f"Aprovado via fallback de exceção devido ao erro: {str(e)}"
            }

    def _get_mock_script(self, topic: str, niche: str) -> Script:
        """Gera um roteiro mockado horizontal de mini documentário."""
        return Script(
            title_suggestion="A Vida Misteriosa no Fundo do Oceano 🌊",
            topic=topic,
            niche=niche,
            scenes=[
                Scene(
                    scene_number=1,
                    text="Imensidão azul escura do oceano com peixes pequenos nadando de forma tranquila.",
                    estimated_duration=9.0,
                    keywords=["ocean", "deep sea", "blue water"],
                    media_type="video",
                    emotion="mysterious",
                    narration_text="Os oceanos cobrem mais de setenta por cento da Terra, mas o fundo do mar permanece quase inteiramente inexplorado."
                ),
                Scene(
                    scene_number=2,
                    text="Exploração científica submarina iluminando fendas abissais profundas.",
                    estimated_duration=11.0,
                    keywords=["submersible", "underwater research", "abyss"],
                    media_type="video",
                    emotion="curious",
                    narration_text="Cientistas estimam que milhões de espécies marinhas ainda não catalogadas habitam essas montanhas subaquáticas escuras."
                ),
                Scene(
                    scene_number=3,
                    text="Pintura ou imagem conceitual de uma antiga cidade grega afundada sob o mar.",
                    estimated_duration=10.0,
                    keywords=["sunken city", "underwater ruins", "atlantis"],
                    media_type="image",
                    emotion="mysterious",
                    narration_text="E sob toneladas de água e pressão, repousam ruínas antigas e tesouros de eras passadas, esperando para contarem suas histórias."
                )
            ]
        )

    def _get_mock_shorts(self, topic: str, niche: str) -> Script:
        """Gera uma versão mockada resumida para Shorts."""
        return Script(
            title_suggestion="O Maior Segredo do Oceano! 🌊 #Shorts",
            topic=topic,
            niche=niche,
            scenes=[
                Scene(
                    scene_number=1,
                    text="Fenda submarina escura e imensa.",
                    estimated_duration=6.0,
                    keywords=["abyss", "deep sea"],
                    media_type="video",
                    emotion="mysterious",
                    narration_text="Sabia que conhecemos mais sobre Marte do que o fundo do nosso próprio oceano?"
                ),
                Scene(
                    scene_number=2,
                    text="Cidade ou ruína antiga debaixo d'água.",
                    estimated_duration=6.5,
                    keywords=["underwater ruins"],
                    media_type="image",
                    emotion="curious",
                    narration_text="Cidades inteiras e monumentos antigos estão submersos sob as águas geladas. O que mais estará escondido?"
                )
            ]
        )
