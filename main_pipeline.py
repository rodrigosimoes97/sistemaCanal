import os
import sys
import io
import asyncio
import logging
from dotenv import load_dotenv

# Configura o terminal Windows para UTF-8 para exibição correta de emojis
if sys.platform.startswith("win"):
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')

# Carrega o arquivo .env contendo chaves reais configuradas
load_dotenv()

# Importações dos módulos do sistema
from database.connection import DBConnection
from database.repository import DBRepository
from core.prompt_manager import PromptManager
from providers.llm.gemini import GeminiProvider
from providers.media.pexels import PexelsProvider
from core.pipeline.orchester import TaskPipeline

# Configuração simples de logging no terminal
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)]
)
logger = logging.getLogger("AutoVideoDark")

async def run_pipeline_test():
    print("=" * 60)
    print("        AUTOVIDEODARK - MÓDULO 3: TASK PIPELINE & CHECKPOINT ")
    print("=" * 60)

    # 1. Inicializa o banco de dados SQLite e o repositório
    db_conn = DBConnection("autovideodark.db")
    db_repo = DBRepository(db_conn)
    print("[+] Conectado ao banco de dados SQLite 'autovideodark.db'.")

    # 2. Registra o Canal no banco de dados
    channel_id = "channel_doc_horizontal"
    await db_repo.register_channel(
        channel_id=channel_id,
        name="Mistérios do Mundo",
        niche="História e Ciência",
        language="pt-BR",
        format="horizontal" # Formato horizontal longo
    )
    print("[+] Canal 'Mistérios do Mundo' cadastrado no SQLite.")

    # 3. Inicializa os provedores e PromptManager (Módulo 2)
    prompt_manager = PromptManager()
    gemini_key = os.getenv("GEMINI_API_KEY", "")
    pexels_key = os.getenv("PEXELS_API_KEY", "")

    from providers.tts.gtts_provider import GTTSProvider
    providers = {
        "llm": GeminiProvider(api_key=gemini_key, prompt_manager=prompt_manager),
        "media": PexelsProvider(api_key=pexels_key),
        "tts": GTTSProvider()
    }

    # Instancia o Pipeline
    channel_data = {
        "channel_id": channel_id,
        "name": "Mistérios do Mundo",
        "niche": "História e Ciência",
        "video_format": "horizontal"
    }
    
    pipeline = TaskPipeline(
        channel_data=channel_data,
        topic="A Era dos Dinossauros",
        niche="Ciência e Pré-História",
        target_duration_seconds=35,
        providers=providers,
        db_repo=db_repo,
        logger=logger
    )

    # ========================================================
    # PASSO A: EXECUÇÃO 1 - FORÇANDO FALHA
    # ========================================================
    print("\n" + "#" * 50)
    print(" PASSO A: EXECUÇÃO 1 - FORÇANDO FALHA NO DOWNLOAD")
    print("#" * 50)

    # Injeta falha física forçada: adiciona caracteres inválidos para criação do diretório de downloads no Windows
    pipeline.channel_data["video_format"] = "invalid|format?path"
    pipeline.context["channel_data"]["video_format"] = "invalid|format?path"
    
    result_1 = await pipeline.execute()
    print(f"\n[!] Resultado da Execução 1: Status = {result_1['status']}")
    if result_1.get("error"):
        print(f"    Erro registrado: {result_1['error']}")

    # ========================================================
    # PASSO B: EXECUÇÃO 2 - RECUPERANDO DO CHECKPOINT (SUCESSO)
    # ========================================================
    print("\n" + "#" * 50)
    print(" PASSO B: EXECUÇÃO 2 - RECUPERANDO DO CHECKPOINT (SUCESSO)")
    print("#" * 50)

    # Agora, restauramos a proporção correta configurada no canal
    channel_data["video_format"] = "horizontal"

    # Criamos um novo orquestrador usando a MESMA EXECUÇÃO_ID e CONTEXTO do script/busca já salvos
    # Isso simula o pipeline reiniciando de onde parou.
    pipeline_recovery = TaskPipeline(
        channel_data=channel_data,
        topic="A Era dos Dinossauros",
        niche="Ciência e Pré-História",
        target_duration_seconds=35,
        providers=providers,
        db_repo=db_repo,
        logger=logger
    )
    # Sobrescreve o ID de execução para continuar a mesma transação
    pipeline_recovery.execution_id = pipeline.execution_id
    # Restaura o contexto das tarefas anteriores para passar para a tarefa 3
    pipeline_recovery.context["script_data"] = pipeline.context["script_data"]
    pipeline_recovery.context["candidates_data"] = pipeline.context["candidates_data"]

    # Executa a segunda vez. O log deve indicar que pulou GenerateScript e SearchMedia do cache.
    result_2 = await pipeline_recovery.execute()
    print(f"\n[+] Resultado da Execução 2: Status = {result_2['status']}")
    
    if result_2["status"] == "SUCCESS":
        print("\n[OK] O pipeline recuperou do checkpoint e terminou com sucesso!")
        print(f"     Vídeos/Imagens baixados no formato {channel_data['video_format'].upper()}:")
        downloads = result_2["downloads"]["downloads"]
        for scene_num, asset in downloads.items():
            print(f"     - Cena {scene_num} -> Salvo em: {asset['local_path']}")
            
        print("\n[OK] Áudios de Narração (TTS) gerados:")
        narration = result_2["narration"]["narration"]
        for scene_num, data in narration.items():
            print(f"     - Cena {scene_num} -> Salvo em: {data['local_path']} (Duração: {data['duration']}s)")

        print(f"\n[OK] Legendas SRT salvas em:")
        print(f"     - {result_2['subtitles']['srt_path']}")

        print(f"\n[OK] Vídeos Renderizados com FFmpeg (Módulo 6):")
        print(f"     - Vídeo Bruto: {result_2['rendered']['raw_video_path']}")
        print(f"     - Vídeo Final (Legendado): {result_2['rendered']['final_video_path']}")
    else:
        print(f"\n[!] Falha na recuperação: {result_2.get('error')}")

    # Fecha conexões
    await providers["media"].close()

if __name__ == "__main__":
    asyncio.run(run_pipeline_test())
