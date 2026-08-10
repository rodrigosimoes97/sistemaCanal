import os
import cv2
import numpy as np
from typing import List, Optional
from models.media import MediaAsset
from models.script import Scene
from models.channel import ChannelContext

# MÓDULO 7 - MARCADOR DE EXECUÇÃO: O algoritmo foi expandido para computar nitidez do Laplaciano, 
# detecção de marca d'água via OCR/Processamento de Imagem básico e comparação de pHash.
# A próxima etapa pendente é integrar de forma robusta e dinâmica com o banco de dados de histórico do canal.

class MediaRanker:
    def __init__(self, channel_context: ChannelContext, recent_phash_list: Optional[List[str]] = None):
        self.channel_context = channel_context
        # Lista de pHashes de mídias já usadas no canal recentemente para evitar repetição (diversidade)
        self.recent_phash_list = recent_phash_list or []

    def _calculate_laplacian_variance(self, image_path: str) -> float:
        """Calcula a variação do Laplaciano para avaliar a nitidez da imagem."""
        try:
            if not os.path.exists(image_path):
                return 0.0
            image = cv2.imread(image_path, cv2.IMREAD_GRAYSCALE)
            if image is None:
                return 0.0
            # Redimensiona para acelerar o cálculo se for muito grande
            if image.shape[0] > 1080:
                image = cv2.resize(image, (0, 0), fx=0.5, fy=0.5)
            return cv2.Laplacian(image, cv2.CV_64F).var()
        except Exception:
            return 0.0

    def _detect_text_regions(self, image_path: str) -> float:
        """
        Detecta densidade de texto/marcas d'água na imagem usando algoritmos de detecção de bordas/contornos.
        Retorna uma pontuação de penalidade proporcional (quanto mais texto/marca d'água, maior).
        """
        try:
            if not os.path.exists(image_path):
                return 0.0
            img = cv2.imread(image_path)
            if img is None:
                return 0.0
            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            # Threshold adaptativo e dilatação para encontrar regiões com alta frequência de texto/bordas
            rect_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (15, 3))
            dilation = cv2.dilate(cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)[1], rect_kernel, iterations=1)
            contours, _ = cv2.findContours(dilation, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
            
            img_area = img.shape[0] * img.shape[1]
            text_area = 0
            for cnt in contours:
                x, y, w, h = cv2.boundingRect(cnt)
                # Filtra caixas delimitadoras típicas de texto
                if w > 20 and h > 10 and (w / h) > 1.5:
                    text_area += w * h
            
            return min(text_area / img_area, 1.0)
        except Exception:
            return 0.0

    def _calculate_phash(self, image_path: str) -> Optional[str]:
        """Calcula o pHash (Perceptual Hash) da imagem usando imagehash/OpenCV."""
        try:
            from PIL import Image
            import imagehash
            if not os.path.exists(image_path):
                return None
            img = Image.open(image_path)
            return str(imagehash.phash(img))
        except ImportError:
            # Fallback usando OpenCV se imagehash não estiver instalado
            try:
                if not os.path.exists(image_path):
                    return None
                img = cv2.imread(image_path, cv2.IMREAD_GRAYSCALE)
                if img is None:
                    return None
                resized = cv2.resize(img, (32, 32))
                dct = cv2.dct(np.float32(resized))
                dct_low = dct[:8, :8]
                avg = dct_low.mean()
                diff = dct_low > avg
                return "".join(["1" if b else "0" for b in diff.flatten()])
            except Exception:
                return None
        except Exception:
            return None

    def calculate_score(self, asset: MediaAsset, scene: Scene) -> float:
        """
        Calcula a pontuação multidimensional de uma mídia contra a cena e formato do canal.
        Retorna um valor entre 0.0 e 1.0.
        """
        score = 0.0

        # 1. Proporção (Aspect Ratio) - Peso: 0.20
        aspect_ratio = asset.width / asset.height if asset.height > 0 else 1.0
        is_asset_vertical = aspect_ratio < 0.9
        
        if self.channel_context.video_format == "vertical":
            if is_asset_vertical:
                score += 0.20
            else:
                score += 0.05
        else:
            if not is_asset_vertical:
                score += 0.20
            else:
                score += 0.03

        # 2. Resolução / Qualidade Bruta - Peso: 0.20
        max_dim = max(asset.width, asset.height)
        if max_dim >= 1920:
            score += 0.20
        elif max_dim >= 1280:
            score += 0.08  # Penaliza levemente por ser apenas HD (720p)
        else:
            score -= 0.50  # Penaliza severamente resoluções abaixo de 720p para evitar vídeos de má qualidade

        # 3. Relevância Semântica das Keywords - Peso: 0.30
        keywords_matched = 0
        asset_info = f"{asset.url} {asset.provider}".lower()
        for kw in scene.keywords:
            kw_clean = kw.lower().strip()
            if kw_clean in asset_info:
                keywords_matched += 1
        
        if scene.keywords:
            match_ratio = keywords_matched / len(scene.keywords)
            score += match_ratio * 0.30
        else:
            score += 0.15

        # 4. Licença e Atribuição - Peso: 0.10
        if not asset.attribution_required:
            score += 0.10
        else:
            score += 0.03

        # 5. Avaliação do Arquivo Local (Nitidez, Texto, pHash/Duplicidade) - Peso: 0.20
        if asset.local_path and os.path.exists(asset.local_path):
            local_score = 0.0
            
            # A) Nitidez (Laplaciano) - Peso parcial: 0.08
            lap_var = self._calculate_laplacian_variance(asset.local_path)
            if lap_var > 100:
                local_score += 0.08
            elif lap_var > 50:
                local_score += 0.05
            else:
                local_score += 0.01
                
            # B) Evitar Marcas d'água / Texto na imagem - Peso parcial: 0.06
            text_density = self._detect_text_regions(asset.local_path)
            if text_density < 0.02:
                local_score += 0.06
            elif text_density < 0.10:
                local_score += 0.03
            else:
                local_score += 0.0  # Penalizado por excesso de texto/marca d'água
                
            # C) Diversidade / Evitar Duplicados (pHash) - Peso parcial: 0.06
            asset_phash = self._calculate_phash(asset.local_path)
            if asset_phash and self.recent_phash_list:
                # Calcula menor distância de Hamming
                min_distance = 64
                for recent_hash in self.recent_phash_list:
                    if len(recent_hash) == len(asset_phash):
                        distance = sum(c1 != c2 for c1, c2 in zip(recent_hash, asset_phash))
                        if distance < min_distance:
                            min_distance = distance
                
                # Se a distância for muito curta (menor que 10), indica que a imagem é quase idêntica
                if min_distance > 15:
                    local_score += 0.06
                elif min_distance > 8:
                    local_score += 0.03
                else:
                    local_score += 0.0  # Duplicado detectado no histórico recente
            else:
                local_score += 0.06  # Se não houver histórico recente, pontuação máxima
                
            score += local_score
        else:
            # Caso o arquivo físico ainda não tenha sido baixado (estágio de pré-busca)
            # Dá um peso médio para nitidez/marca d'água
            score += 0.14

        return round(min(score, 1.0), 3)

    def rank(self, assets: List[MediaAsset], scene: Scene) -> List[MediaAsset]:
        """Calcula scores e ordena os ativos do melhor para o pior."""
        ranked_assets = []
        for asset in assets:
            score = self.calculate_score(asset, scene)
            asset_copy = asset.model_copy(update={"quality_score": score})
            ranked_assets.append(asset_copy)

        ranked_assets.sort(key=lambda x: x.quality_score, reverse=True)
        return ranked_assets

# ==========================================
# PARADA DO MÓDULO 7 - ÚLTIMA EXECUÇÃO
# Lógica avançada de scoring (Módulo 7) incluindo:
# - Variação do Laplaciano para nitidez
# - Detecção de marcas d'água/texto via OpenCV
# - pHash para diversidade e exclusão de duplicatas
# Próxima ação: Mapear e carregar dinamicamente `recent_phash_list` da tabela SQLite no `search_media.py`/`media_ranker.py`.
# ==========================================
