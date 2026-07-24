import os
import sys
import io
import asyncio
from pathlib import Path
from dotenv import load_dotenv

# Garante suporte a UTF-8 no terminal Windows para evitar UnicodeEncodeError com emojis
if sys.platform.startswith("win"):
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')

# Carrega configurações do .env se existir
load_dotenv()

# Importações dos modelos e componentes locais
from models.channel import ChannelContext
from models.script import Script
from media_intelligence.keyword_generator import KeywordGenerator
from media_intelligence.query_expander import QueryExpander
from media_intelligence.media_searcher import MediaSearcher
from media_intelligence.media_ranker import MediaRanker
from media_intelligence.media_downloader import MediaDownloader
from media_intelligence.scene_matcher import SceneMatcher
from providers.llm.gemini import GeminiProvider
from providers.media.pexels import PexelsProvider
from core.prompt_manager import PromptManager

async def run_scene_processing(script: Script, channel: ChannelContext, llm_service: GeminiProvider, pexels_provider: PexelsProvider, output_subdir: str):
    """Executa a extração, busca, ranking e download de mídias para um roteiro específico."""
    keyword_gen = KeywordGenerator(llm_service=llm_service)
    query_expander = QueryExpander(llm_service=llm_service)
    media_searcher = MediaSearcher(providers=[pexels_provider])
    media_ranker = MediaRanker(channel_context=channel)
    scene_matcher = SceneMatcher()
    downloader = MediaDownloader(download_dir=Path(f"./downloads_cache/{output_subdir}"))

    candidates_by_scene = {}
    matched_media = {}

    print(f"\n[*] Processando mídias para formato {channel.video_format.upper()}...")
    for scene in script.scenes:
        # A) Extração de Keywords
        keywords = await keyword_gen.generate(scene)
        scene.keywords = keywords

        # B) Expansão de Queries
        expanded_queries = await query_expander.expand(keywords, scene.text)

        # C) Busca nos Provedores
        assets = await media_searcher.search(expanded_queries, media_type=scene.media_type, limit_per_query=2)

        # D) Ranqueamento e Pontuação Multidimensional (sensível a horizontal/vertical)
        ranked_assets = media_ranker.rank(assets, scene)
        candidates_by_scene[scene.scene_number] = ranked_assets

    # Matching
    matched_media = await scene_matcher.match_scenes(script, candidates_by_scene)

    # Downloads
    for scene_num, asset in matched_media.items():
        filename = f"scene_{scene_num}_{asset.provider}_{asset.id}.{'jpg' if asset.media_type == 'image' else 'mp4'}"
        local_path = await downloader.download(asset.url, filename)
        if local_path:
            asset.local_path = str(local_path)
            
    return matched_media

async def run_prototype():
    print("=" * 60)
    print("  AUTOVIDEODARK - MÓDULO 2: PROMPT ENGINEERING & MULTI-FORMATO  ")
    print("            PROTÓTIPO: VÍDEO LONGO ──► DERIVADO SHORTS           ")
    print("=" * 60)

    # 1. Instanciação do PromptManager (Módulo 2)
    prompt_manager = PromptManager()
    print("[+] PromptManager inicializado com sucesso. Templates externos carregados.")

    # 2. Inicialização dos Provedores
    gemini_api_key = os.getenv("GEMINI_API_KEY", "")
    pexels_api_key = os.getenv("PEXELS_API_KEY", "")

    if not gemini_api_key:
        print("[!] GEMINI_API_KEY vazia no .env. Executando em modo SIMULADO.")
    if not pexels_api_key:
        print("[!] PEXELS_API_KEY vazia no .env. Executando em modo SIMULADO.")

    llm_service = GeminiProvider(api_key=gemini_api_key, prompt_manager=prompt_manager)
    pexels_provider = PexelsProvider(api_key=pexels_api_key)

    # ========================================================
    # ETAPA 1: PIPELINE HORIZONTAL (VÍDEO LONGO PRINCIPAL)
    # ========================================================
    print("\n" + "#" * 40)
    print(" ETAPA 1: PIPELINE HORIZONTAL (16:9)")
    print("#" * 40)
    
    channel_long = ChannelContext(
        channel_id="channel_long",
        name="Canal Horizontal Principal",
        niche="História e Ciência",
        video_format="horizontal", # FORMATO LONGO
        tts_provider="google",
        llm_provider="gemini"
    )

    topic = "3 Mistérios profundos do oceano"
    print(f"[*] Gerando roteiro horizontal de documentário para o tema: '{topic}'...")
    
    # Chama o LLM que usará o prompt do prompt_manager (generate_script_v1.0)
    script_horizontal = await llm_service.generate_script(
        topic=topic,
        niche=channel_long.niche,
        target_duration_seconds=45
    )

    print(f"\n[+] Roteiro Longo Gerado: \"{script_horizontal.title_suggestion}\"")
    for scene in script_horizontal.scenes:
        print(f"    Cena {scene.scene_number} ({scene.estimated_duration}s) | Fala: \"{scene.narration_text[:60]}...\"")

    # Executa a busca e download de mídias com score focado em HORIZONTAL (16:9)
    matched_horizontal = await run_scene_processing(
        script=script_horizontal,
        channel=channel_long,
        llm_service=llm_service,
        pexels_provider=pexels_provider,
        output_subdir="horizontal"
    )

    # ========================================================
    # ETAPA 2: DERIVAÇÃO VERTICAL (SHORTS/TIKTOK - 9:16)
    # ========================================================
    print("\n" + "#" * 40)
    print(" ETAPA 2: DERIVAÇÃO VERTICAL (9:16 - SHORTS)")
    print("#" * 40)

    channel_shorts = ChannelContext(
        channel_id="channel_shorts",
        name="Canal Shorts Derivado",
        niche="Curiosidades Rápidas",
        video_format="vertical", # FORMATO SHORTS VERTICAL
        tts_provider="google",
        llm_provider="gemini"
    )

    print("[*] Acionando prompt de derivação (derive_shorts_v1.0) no LLM...")
    script_vertical = await llm_service.derive_shorts(script_horizontal)

    print(f"\n[+] Roteiro Shorts Derivado: \"{script_vertical.title_suggestion}\"")
    for scene in script_vertical.scenes:
        print(f"    Cena {scene.scene_number} ({scene.estimated_duration}s) | Fala: \"{scene.narration_text[:60]}...\"")

    # Executa a busca e download com score focado em VERTICAL (9:16)
    matched_vertical = await run_scene_processing(
        script=script_vertical,
        channel=channel_shorts,
        llm_service=llm_service,
        pexels_provider=pexels_provider,
        output_subdir="vertical"
    )

    # ========================================================
    # RELATÓRIO COMPARATIVO FINAL DE FORMATOS
    # ========================================================
    print("\n" + "=" * 60)
    print("            RELATÓRIO COMPARATIVO DE COMPOSIÇÃO DE FORMATOS       ")
    print("=" * 60)
    
    print("\n>>> FORMATO HORIZONTAL (16:9):")
    for scene in script_horizontal.scenes:
        asset = matched_horizontal.get(scene.scene_number)
        if asset:
            aspect = round(asset.width / asset.height, 2) if asset.height > 0 else 1.0
            print(f"  Cena {scene.scene_number} -> Mídia: {asset.media_type.upper()} | Resolução: {asset.width}x{asset.height} (Aspect: {aspect}) | Score: {asset.quality_score} | Local: {asset.local_path}")
        else:
            print(f"  Cena {scene.scene_number} -> Nenhuma mídia associada")

    print("\n>>> FORMATO VERTICAL DERIVADO (9:16 - SHORTS):")
    for scene in script_vertical.scenes:
        asset = matched_vertical.get(scene.scene_number)
        if asset:
            aspect = round(asset.width / asset.height, 2) if asset.height > 0 else 1.0
            print(f"  Cena {scene.scene_number} -> Mídia: {asset.media_type.upper()} | Resolução: {asset.width}x{asset.height} (Aspect: {aspect}) | Score: {asset.quality_score} | Local: {asset.local_path}")
        else:
            print(f"  Cena {scene.scene_number} -> Nenhuma mídia associada")
    print("=" * 60)

    # Fechamento de conexões
    await pexels_provider.close()

if __name__ == "__main__":
    asyncio.run(run_prototype())
