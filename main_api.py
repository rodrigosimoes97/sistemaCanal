import json
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel
from typing import Optional, List, Dict, Any
from pathlib import Path

from database.connection import DBConnection
from database.repository import DBRepository
from core.prompt_manager import PromptManager
from providers.llm.gemini import GeminiProvider
from providers.media.pexels import PexelsProvider
from providers.tts.gtts_provider import GTTSProvider
from core.pipeline.orchester import TaskPipeline

import os
import logging
from dotenv import load_dotenv

# Carrega variáveis de ambiente do arquivo .env
load_dotenv()

app = FastAPI(title="AutoVideoDark API Dashboard", version="2.0")

# Habilita CORS para o frontend HTML/JS se comunicar sem impedimentos
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

db_conn = DBConnection("autovideodark.db")
db_repo = DBRepository(db_conn)
logger = logging.getLogger("AutoVideoDarkAPI")

class VideoGenerationRequest(BaseModel):
    channel_id: str
    topic: str
    niche: str
    target_duration_seconds: int = 35
    video_format: str = "horizontal"

@app.get("/api/channels")
async def get_channels():
    """Retorna a lista de canais cadastrados."""
    query = "SELECT * FROM channels"
    rows = await db_conn.execute(query)
    return rows

@app.get("/api/executions")
async def get_executions():
    """Retorna o histórico de execuções de pipelines."""
    query = """
    SELECT pe.*, c.name as channel_name 
    FROM pipeline_executions pe
    JOIN channels c ON pe.channel_id = c.id
    ORDER BY pe.started_at DESC
    """
    rows = await db_conn.execute(query)
    return rows

@app.get("/api/financial-summary")
async def get_financial_summary():
    """Retorna o sumário de custos por provedor e execução."""
    query = """
    SELECT provider_name, COUNT(*) as calls, SUM(tokens_used) as total_tokens, SUM(cost_usd) as total_cost_usd
    FROM financial_costs
    GROUP BY provider_name
    """
    rows = await db_conn.execute(query)
    return rows

@app.get("/api/qa-results/{execution_id}")
async def get_qa_results(execution_id: str):
    """Retorna os resultados de QA de uma execução específica."""
    query = "SELECT * FROM qa_results WHERE pipeline_execution_id = ?"
    rows = await db_conn.execute(query, (execution_id,))
    return rows

@app.post("/api/generate")
async def generate_video(req: VideoGenerationRequest):
    """Gera um vídeo dinamicamente rodando o pipeline integrado."""
    # 1. Garante que o canal está cadastrado no SQLite
    await db_repo.register_channel(
        channel_id=req.channel_id,
        name=f"Canal {req.channel_id.replace('_', ' ').title()}",
        niche=req.niche,
        language="pt-BR",
        format=req.video_format
    )

    prompt_manager = PromptManager()
    gemini_key = os.getenv("GEMINI_API_KEY", "")
    pexels_key = os.getenv("PEXELS_API_KEY", "")

    providers = {
        "llm": GeminiProvider(api_key=gemini_key, prompt_manager=prompt_manager),
        "media": PexelsProvider(api_key=pexels_key),
        "tts": GTTSProvider()
    }

    channel_data = {
        "channel_id": req.channel_id,
        "name": f"Canal {req.channel_id.replace('_', ' ').title()}",
        "niche": req.niche,
        "video_format": req.video_format
    }

    pipeline = TaskPipeline(
        channel_data=channel_data,
        topic=req.topic,
        niche=req.niche,
        target_duration_seconds=req.target_duration_seconds,
        providers=providers,
        db_repo=db_repo,
        logger=logger
    )

    # Executa de forma assíncrona o pipeline completo
    result = await pipeline.execute()
    await providers["media"].close()

    return result

@app.get("/downloads/{format_dir}/{filename}")
def serve_downloaded_media(format_dir: str, filename: str):
    """Serve arquivos locais baixados ou gerados (vídeos, áudios, etc)."""
    file_path = Path(f"./downloads_cache/{format_dir}/{filename}")
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="Arquivo não encontrado.")
    return FileResponse(file_path)

@app.get("/")
def serve_dashboard():
    """Serve a interface gráfica de dashboard."""
    return FileResponse("web_dashboard.html")
