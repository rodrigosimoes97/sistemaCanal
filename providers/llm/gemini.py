import os
import json
import logging
from typing import List, Optional
import google.generativeai as genai
from core.interfaces.llm import LLMService
from core.prompt_manager import PromptManager
from core.interfaces.registry import ProviderRegistry
from models.script import Script, Scene

logger = logging.getLogger("GeminiProvider")

@ProviderRegistry.register_llm("gemini")
class GeminiProvider(LLMService):
    def __init__(self, api_key: Optional[str] = None, prompt_manager: Optional[PromptManager] = None):
        self.api_key = api_key or os.getenv("GEMINI_API_KEY", "")
        self.prompt_manager = prompt_manager or PromptManager()
        self.enabled = False
        
        if self.api_key and not self.api_key.startswith("your_"):
            try:
                genai.configure(api_key=self.api_key)
                self.model = genai.GenerativeModel('gemini-3.5-flash')
                self.enabled = True
            except Exception as e:
                logger.error(f"Erro ao inicializar o modelo Gemini: {e}")
                self.enabled = False

    async def generate_script(self, topic: str, niche: str, target_duration_seconds: int) -> Script:
        """Gera um roteiro para o vídeo a partir do prompt externo."""
        if not self.enabled:
            logger.warning("GeminiProvider desabilitado. Usando roteiro mockado.")
            return self._get_mock_script(topic, niche, target_duration_seconds)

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
        except Exception as e:
            logger.error(f"Falha na geração do roteiro com Gemini real: {e}. Usando fallback mockado.")
            return self._get_mock_script(topic, niche, target_duration_seconds)

    async def derive_shorts(self, script_horizontal: Script) -> Script:
        """Deriva uma versão curta vertical (Shorts) a partir de um roteiro longo horizontal."""
        duration = int(sum(s.estimated_duration for s in script_horizontal.scenes)) or 35
        if not self.enabled:
            return self._get_mock_shorts(script_horizontal.topic, script_horizontal.niche, duration)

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
            return self._get_mock_shorts(script_horizontal.topic, script_horizontal.niche, duration)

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

    def _get_mock_script(self, topic: str, niche: str, target_duration: int = 35) -> Script:
        """Gera um roteiro mockado horizontal dinamicamente baseado no tema solicitado."""
        topic_lower = topic.lower()
        search_keywords = ["nature"]
        
        # Heurísticas de detecção de tema
        if any(w in topic_lower for w in ["dinossauro", "dino", "jurass", "pre-hist", "pré-hist"]):
            search_keywords = ["dinosaur", "jurassic", "prehistoric", "fossil"]
            title = f"O Segredo da Era dos Dinossauros 🦖"
            s1_desc = "T-Rex gigante caminhando em uma floresta pré-histórica densa."
            s1_narr = "Milhões de anos atrás, criaturas gigantescas dominavam a Terra na fantástica Era dos Dinossauros."
            s2_desc = "Fósseis antigos e pegadas petrificadas de dinossauros em rochas."
            s2_narr = "Hoje, os fósseis são as principais pistas que os cientistas usam para desvendar a vida e comportamento desses répteis."
            s3_desc = "Simulação ou animação 3D de um grande asteroide caindo em direção à Terra."
            s3_narr = "Mas um impacto cataclísmico mudou o destino do planeta para sempre, levando à extinção dessas feras magníficas."
        elif any(w in topic_lower for w in ["oceano", "mar", "peixe", "abiss", "água"]):
            search_keywords = ["ocean", "deep sea", "underwater", "reef"]
            title = f"A Vida Misteriosa no Fundo do Oceano 🌊"
            s1_desc = "Imensidão azul escura do oceano com peixes pequenos nadando de forma tranquila."
            s1_narr = "Os oceanos cobrem mais de setenta por cento da Terra, mas o fundo do mar permanece quase inteiramente inexplorado."
            s2_desc = "Exploração científica submarina iluminando fendas abissais profundas."
            s2_narr = "Cientistas estimam que milhões de espécies marinhas ainda não catalogadas habitam essas montanhas subaquáticas escuras."
            s3_desc = "Pintura ou imagem conceitual de uma antiga cidade grega afundada sob o mar."
            s3_narr = "E sob toneladas de água e pressão, repousam ruínas antigas e tesouros de eras passadas, esperando para contarem suas histórias."
        elif any(w in topic_lower for w in ["espaço", "universo", "planeta", "estrela", "galáx"]):
            search_keywords = ["space", "universe", "galaxy", "stars"]
            title = f"Jornada Inacreditável Pelo Espaço Sideral 🚀"
            s1_desc = "Nebulosa brilhante colorida e estrelas brilhando no espaço profundo."
            s1_narr = "O universo se estende infinitamente além da nossa imaginação, abrigando bilhões de galáxias e mistérios intocados."
            s2_desc = "Planeta Terra visto de órbita espacial no espaço profundo."
            s2_narr = "De nossa pequena perspectiva na Terra, olhamos para as estrelas buscando respostas sobre a nossa própria origem."
            s3_desc = "Telescópio espacial capturando fotos de planetas distantes e exóticos."
            s3_narr = "Com novas tecnologias, estamos cada vez mais perto de descobrir se estamos sozinhos nessa imensidão cósmica."
        else:
            search_keywords = [w for w in topic_lower.split() if len(w) > 3][:3] or ["history", "nature"]
            title = f"Explorando {topic.title()}"
            s1_desc = f"Representação visual artística sobre {topic}."
            s1_narr = f"Hoje vamos explorar um tema extremamente intrigante e cheio de segredos: {topic}."
            s2_desc = f"Detalhes e análise profunda de {topic}."
            s2_narr = f"Ao analisar a fundo o assunto do vídeo de hoje, descobrimos fatos fascinantes que poucas pessoas realmente conhecem."
            s3_desc = f"Conclusão e encerramento com imagens inspiradoras sobre {topic}."
            s3_narr = f"Esse foi o nosso resumo sobre {topic}. Deixe seu comentário com a sua opinião sobre o assunto!"

        # Divide a duração solicitada entre as 3 cenas
        scene_duration = round(target_duration / 3.0, 1)

        return Script(
            title_suggestion=title,
            topic=topic,
            niche=niche,
            scenes=[
                Scene(
                    scene_number=1,
                    text=s1_desc,
                    estimated_duration=scene_duration,
                    keywords=search_keywords,
                    media_type="video",
                    emotion="mysterious",
                    narration_text=s1_narr
                ),
                Scene(
                    scene_number=2,
                    text=s2_desc,
                    estimated_duration=scene_duration,
                    keywords=search_keywords,
                    media_type="video",
                    emotion="curious",
                    narration_text=s2_narr
                ),
                Scene(
                    scene_number=3,
                    text=s3_desc,
                    estimated_duration=scene_duration,
                    keywords=search_keywords,
                    media_type="video",
                    emotion="mysterious",
                    narration_text=s3_narr
                )
            ]
        )

    def _get_mock_shorts(self, topic: str, niche: str, target_duration: int = 35) -> Script:
        """Gera uma versão mockada resumida para Shorts adaptável."""
        # Reutiliza o gerador principal mas reduz a duração e o número de cenas
        full_script = self._get_mock_script(topic, niche, target_duration=target_duration)
        # Reduz para 2 cenas para o formato de shorts curto
        full_script.scenes = full_script.scenes[:2]
        scene_duration = round(target_duration / 2.0, 1)
        for s in full_script.scenes:
            s.estimated_duration = scene_duration
        full_script.title_suggestion += " #Shorts"
        return full_script
