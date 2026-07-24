from typing import Dict, Any, List

class MetadataChecker:
    def check(self, title: str, description: str, tags: List[str]) -> Dict[str, Any]:
        """
        Valida comprimentos e regras de SEO dos metadados para postagem no YouTube:
        - Título: Recomendado < 100 caracteres. Idealmente entre 20 e 70 para SEO móvel.
        - Descrição: Máximo de 5000 caracteres.
        - Tags: Máximo de 500 caracteres totais acumulados.
        """
        errors = []
        
        # 1. Validação de Título
        title_len = len(title.strip())
        if title_len == 0:
            errors.append("O título do vídeo não pode estar em branco.")
        elif title_len > 100:
            errors.append(f"O título do vídeo excedeu o limite máximo do YouTube (100 caracteres). Atual: {title_len}")

        # 2. Validação de Descrição
        desc_len = len(description.strip())
        if desc_len > 5000:
            errors.append(f"A descrição do vídeo excedeu o limite de 5000 caracteres. Atual: {desc_len}")

        # 3. Validação de Tags
        total_tags_len = sum(len(tag.strip()) for tag in tags) + len(tags) - 1 if tags else 0
        if total_tags_len > 500:
            errors.append(f"O tamanho total das tags excedeu o limite de 500 caracteres do YouTube. Atual: {total_tags_len}")

        if errors:
            return {
                "status": "FAILED",
                "error": "; ".join(errors),
                "metrics": {
                    "title_length": title_len,
                    "description_length": desc_len,
                    "tags_length": total_tags_len,
                    "tags_count": len(tags)
                }
            }

        return {
            "status": "PASSED",
            "metrics": {
                "title_length": title_len,
                "description_length": desc_len,
                "tags_length": total_tags_len,
                "tags_count": len(tags)
            }
        }
