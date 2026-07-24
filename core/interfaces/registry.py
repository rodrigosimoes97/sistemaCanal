from typing import Dict, Type, Any

class ProviderRegistry:
    _llm_providers: Dict[str, Type[Any]] = {}
    _tts_providers: Dict[str, Type[Any]] = {}
    _media_providers: Dict[str, Type[Any]] = {}

    @classmethod
    def register_llm(cls, name: str):
        def decorator(subclass: Type[Any]):
            cls._llm_providers[name.lower()] = subclass
            return subclass
        return decorator

    @classmethod
    def register_tts(cls, name: str):
        def decorator(subclass: Type[Any]):
            cls._tts_providers[name.lower()] = subclass
            return subclass
        return decorator

    @classmethod
    def register_media(cls, name: str):
        def decorator(subclass: Type[Any]):
            cls._media_providers[name.lower()] = subclass
            return subclass
        return decorator

    @classmethod
    def get_llm(cls, name: str) -> Type[Any]:
        provider = cls._llm_providers.get(name.lower())
        if not provider:
            raise ValueError(f"Provedor de LLM '{name}' não registrado.")
        return provider

    @classmethod
    def get_tts(cls, name: str) -> Type[Any]:
        provider = cls._tts_providers.get(name.lower())
        if not provider:
            raise ValueError(f"Provedor de TTS '{name}' não registrado.")
        return provider

    @classmethod
    def get_media(cls, name: str) -> Type[Any]:
        provider = cls._media_providers.get(name.lower())
        if not provider:
            raise ValueError(f"Provedor de Mídia '{name}' não registrado.")
        return provider
