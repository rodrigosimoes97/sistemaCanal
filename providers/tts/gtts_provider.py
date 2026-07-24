import os
import asyncio
from gtts import gTTS
from core.interfaces.tts import TTSService
from core.interfaces.registry import ProviderRegistry
from mutagen.mp3 import MP3

@ProviderRegistry.register_tts("gtts")
class GTTSProvider(TTSService):
    def __init__(self):
        pass

    async def synthesize(self, text: str, output_path: str, lang: str = "pt") -> float:
        """
        Sintetiza texto em fala de forma assíncrona usando gTTS (Google TTS gratuito).
        Salva o arquivo MP3 e retorna sua duração real em segundos.
        """
        def _generate():
            # A biblioteca gtts aceita 'pt' para português
            lang_code = "pt" if lang.startswith("pt") else lang
            tts = gTTS(text=text, lang=lang_code, slow=False)
            tts.save(output_path)
            
            # Obtém a duração real do MP3 usando mutagen
            try:
                audio = MP3(output_path)
                return float(audio.info.length)
            except Exception:
                # Fallback aproximado se mutagen falhar (estimativa: ~130 palavras por minuto)
                words = len(text.split())
                return max(2.0, (words / 130.0) * 60.0)

        # Executa em thread pool para não bloquear o event loop assíncrono
        return await asyncio.to_thread(_generate)
