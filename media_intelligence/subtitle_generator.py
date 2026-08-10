import json
from pathlib import Path
from typing import Dict, Any

class SubtitleGenerator:
    def __init__(self):
        pass

    def generate_srt(self, narration_data: Dict[str, Any], output_srt_path: Path) -> Path:
        """
        Gera um arquivo SRT (legenda formatada) a partir dos dados das narrações e suas durações.
        """
        srt_lines = []
        current_time = 0.0

        # As chaves vêm em string ("1", "2", "3") devido à serialização JSON no banco
        sorted_scenes = sorted(narration_data.keys(), key=int)

        for scene_key in sorted_scenes:
            scene_data = narration_data[scene_key]
            text = scene_data["text"]
            duration = scene_data["duration"]

            # Divide o texto em blocos pequenos (ex: a cada 4 palavras) para manter a legenda dinâmica
            words = text.split()
            words_per_chunk = 4
            chunks = [" ".join(words[j:j+words_per_chunk]) for j in range(0, len(words), words_per_chunk)]
            
            if not chunks:
                chunks = [text]

            chunk_duration = duration / len(chunks)

            for chunk in chunks:
                start_time = current_time
                end_time = current_time + chunk_duration

                # Formata os tempos para o formato SRT: HH:MM:SS,mmm
                start_str = self._format_timestamp(start_time)
                end_str = self._format_timestamp(end_time)

                # Gera o número do bloco atual de legenda
                index = len(srt_lines) // 4 + 1

                srt_lines.append(str(index))
                srt_lines.append(f"{start_str} --> {end_str}")
                srt_lines.append(chunk.upper().strip())  # Força caixa alta para impacto
                srt_lines.append("")  # Linha em branco para separação

                current_time = end_time

        with open(output_srt_path, "w", encoding="utf-8") as f:
            f.write("\n".join(srt_lines))

        return output_srt_path

    def _format_timestamp(self, seconds: float) -> str:
        """Auxiliar para converter segundos decimais no formato HH:MM:SS,mmm do padrão SRT."""
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        secs = int(seconds % 60)
        millis = int((seconds % 1) * 1000)
        return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"
