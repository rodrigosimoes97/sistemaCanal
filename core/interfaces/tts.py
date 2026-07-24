from typing import Protocol

class TTSService(Protocol):
    async def synthesize(self, text: str, output_path: str, lang: str = "pt-BR") -> float:
        """
        Sintetiza texto em áudio e salva no arquivo especificado.
        Retorna a duração do arquivo de áudio gerado em segundos (float).
        """
        ...
