from typing import Dict, Any, Optional
import logging
from core.interfaces.llm import LLMService
from core.interfaces.media_validator import MediaValidatorProtocol
from models.media import MediaAsset
from models.script import Scene
from database.validation_repository import ValidationRepository

class MediaValidator(MediaValidatorProtocol):
    def __init__(self, llm_service: LLMService, val_repo: Optional[ValidationRepository] = None, logger: Optional[logging.Logger] = None):
        self.llm = llm_service
        self.repo = val_repo or ValidationRepository()
        self.logger = logger or logging.getLogger("MediaValidator")

    async def validate(self, asset: MediaAsset, scene: Scene) -> Dict[str, Any]:
        """
        Valida se o asset de mídia bate com o texto da cena usando IA.
        Primeiro tenta buscar do cache de validação no SQLite.
        """
        # 1. Verifica cache no banco de dados
        try:
            cached = await self.repo.get_validation_cache(asset.url, scene.text)
            if cached:
                self.logger.info(f"[Vision Cache] Usando resultado cacheado para a mídia {asset.id}")
                return cached
        except Exception as e:
            self.logger.warning(f"Erro ao ler cache de validação: {e}")

        # 2. Chama o serviço de LLM
        self.logger.info(f"[Vision LLM] Validando mídia {asset.id} para cena {scene.scene_number} via LLM...")
        
        # Se for um asset mockado ou offline, o validate_media do GeminiProvider tratará graciosamente
        response = await self.llm.validate_media(
            media_url=asset.url,
            media_type=asset.media_type,
            scene_text=scene.text
        )

        approved = response.get("approved", True)
        score = response.get("score", 0.8)
        explanation = response.get("explanation", "Validação efetuada.")
        tokens_consumed = response.get("tokens_consumed", 0)

        # 3. Salva no banco de dados
        try:
            await self.repo.save_validation_result(
                media_url=asset.url,
                scene_text=scene.text,
                is_approved=approved,
                score=score,
                explanation=explanation,
                tokens_consumed=tokens_consumed
            )
        except Exception as e:
            self.logger.warning(f"Erro ao salvar cache de validação: {e}")

        return {
            "approved": approved,
            "score": score,
            "explanation": explanation,
            "tokens_consumed": tokens_consumed
        }
