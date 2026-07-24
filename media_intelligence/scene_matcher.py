from typing import List, Dict, Optional, Any
from models.script import Script, Scene
from models.media import MediaAsset

class SceneMatcher:
    def __init__(self, media_validator: Optional[Any] = None):
        self.media_validator = media_validator

    async def match_scenes(
        self, 
        script: Script, 
        candidates_by_scene: Dict[int, List[MediaAsset]]
    ) -> Dict[int, MediaAsset]:
        """
        Associa a melhor mídia aprovada para cada cena do roteiro.
        Se um validador de IA estiver disponível, ele é consultado.
        """
        matched_media: Dict[int, MediaAsset] = {}

        for scene in script.scenes:
            candidates = candidates_by_scene.get(scene.scene_number, [])
            if not candidates:
                continue

            matched_asset: Optional[MediaAsset] = None

            # Percorre os candidatos ordenados por score (gerado pelo MediaRanker)
            for candidate in candidates:
                if self.media_validator:
                    try:
                        # Roda a validação por IA
                        report = await self.media_validator.validate(candidate, scene)
                        if report.get("approved", True):
                            matched_asset = candidate
                            # Adiciona os dados do report para fins de log/estatísticas
                            matched_asset.quality_score = report.get("score", candidate.quality_score)
                            break
                    except Exception:
                        # Fallback se a IA falhar (aceita o candidato pelo score do ranker)
                        matched_asset = candidate
                        break
                else:
                    # Sem validador de IA, aceita o primeiro da lista (que tem maior score heurístico)
                    matched_asset = candidate
                    break

            if matched_asset:
                matched_media[scene.scene_number] = matched_asset

        return matched_media
