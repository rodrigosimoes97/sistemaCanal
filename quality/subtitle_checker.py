import os
import re
from pathlib import Path
from typing import Dict, Any

class SubtitleChecker:
    def check(self, srt_path: str, narration_text: str = "") -> Dict[str, Any]:
        """
        Valida a integridade do arquivo de legenda SRT:
        - Verifica se o arquivo existe e tem tamanho > 0.
        - Analisa a formatação padrão do SRT (número, timestamp, texto).
        - Verifica sobreposição de tempos (se o tempo de início for maior ou igual ao de fim).
        """
        path = Path(srt_path)
        if not path.exists():
            return {"status": "FAILED", "error": f"Arquivo de legenda SRT {srt_path} não existe."}

        if path.stat().st_size == 0:
            return {"status": "FAILED", "error": "O arquivo SRT está vazio."}

        try:
            with open(path, "r", encoding="utf-8") as f:
                content = f.read().strip()

            # Divide as legendas pelos blocos de quebras de linha duplas
            blocks = re.split(r'\n\n+', content)
            total_blocks = len(blocks)
            
            if total_blocks == 0 or not blocks[0]:
                return {"status": "FAILED", "error": "Nenhum bloco de legenda válido foi detectado no arquivo SRT."}

            last_end_time_ms = -1
            overlapping_blocks = 0
            empty_text_blocks = 0
            
            # Formato de tempo SRT: 00:00:00,000 --> 00:00:00,000
            time_pattern = re.compile(r'(\d{2}):(\d{2}):(\d{2}),(\d{3})\s*-->\s*(\d{2}):(\d{2}):(\d{2}),(\d{3})')

            for idx, block in enumerate(blocks):
                lines = [l.strip() for l in block.splitlines() if l.strip()]
                if len(lines) < 2:
                    return {"status": "FAILED", "error": f"Bloco de legenda {idx+1} mal formatado."}
                
                # O segundo elemento deve conter os timestamps
                time_match = time_pattern.match(lines[1])
                if not time_match:
                    return {"status": "FAILED", "error": f"Timestamps do bloco {idx+1} inválidos ou mal formatados: '{lines[1]}'"}

                # Converte tempos para milissegundos para checar ordem cronológica e sobreposição
                def to_ms(groups):
                    h, m, s, ms = map(int, groups)
                    return h * 3600000 + m * 60000 + s * 1000 + ms

                start_ms = to_ms(time_match.groups()[:4])
                end_ms = to_ms(time_match.groups()[4:])

                if start_ms >= end_ms:
                    overlapping_blocks += 1
                    return {"status": "FAILED", "error": f"Bloco {idx+1} possui tempo de início posterior ou igual ao de conclusão."}

                if start_ms < last_end_time_ms:
                    overlapping_blocks += 1

                last_end_time_ms = end_ms
                
                # Verifica se há texto da legenda
                if len(lines) < 3:
                    empty_text_blocks += 1

            if empty_text_blocks > 0:
                return {"status": "FAILED", "error": f"Foram encontrados {empty_text_blocks} blocos sem texto de legenda."}

            return {
                "status": "PASSED",
                "metrics": {
                    "total_subtitle_blocks": total_blocks,
                    "overlapping_blocks": overlapping_blocks,
                    "empty_text_blocks": empty_text_blocks
                }
            }

        except Exception as e:
            return {"status": "FAILED", "error": f"Erro durante a validação do arquivo SRT: {str(e)}"}
