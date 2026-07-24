from typing import List, Optional
from models.script import Script, Scene

class SceneDesigner:
    def __init__(self):
        pass

    def design_layouts(self, script: Script) -> Script:
        """
        Aplica regras de Markov Chain e alternância visual para evitar repetição excessiva
        de layouts ou tipos de mídia seguidos (ex: 2 imagens seguidas ou 3 vídeos idênticos).
        """
        visual_history: List[str] = []
        
        for i, scene in enumerate(script.scenes):
            original_type = scene.media_type  # "video" ou "image"
            
            # Se o histórico tiver pelo menos 1 item e o item anterior for igual ao atual
            # Nós tentamos alternar para dar dinamismo se for uma imagem.
            if len(visual_history) >= 1:
                # Regra: Evitar duas imagens seguidas.
                if original_type == "image" and visual_history[-1] == "image":
                    # Altera para vídeo se puder
                    scene.media_type = "video"
                    
                # Regra: Se os últimos dois foram vídeos, e este também é vídeo, mas a emoção
                # pede algo dramático ou explicativo, e a cena aceita imagem como alternativa,
                # nós mantemos, mas poderíamos forçar imagem.
                # No entanto, priorizamos vídeo. Se forçado, garantimos alternância.
                elif original_type == "video" and len(visual_history) >= 2 and visual_history[-1] == "video" and visual_history[-2] == "video":
                    # Força imagem como alternativa de layout dinâmico caso a emoção combine
                    if scene.emotion in ["mysterious", "historical", "dramatic"]:
                        scene.media_type = "image"
            
            visual_history.append(scene.media_type)
            
        return script
