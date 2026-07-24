import json
import logging
from typing import Dict, Any, Optional
from database.connection import DBConnection

class ValidationRepository:
    def __init__(self, db_conn: Optional[DBConnection] = None):
        self.db = db_conn or DBConnection()

    async def get_validation_cache(self, media_url: str, scene_text: str) -> Optional[Dict[str, Any]]:
        """Busca no banco se a mídia já foi validada para esta cena específica."""
        query = """
        SELECT is_approved, score, explanation, tokens_consumed
        FROM media_validations
        WHERE media_url = ? AND scene_text = ?
        """
        rows = await self.db.execute(query, (media_url, scene_text))
        if rows:
            row = rows[0]
            return {
                "approved": bool(row["is_approved"]),
                "score": row["score"],
                "explanation": row["explanation"],
                "tokens_consumed": row["tokens_consumed"]
            }
        return None

    async def save_validation_result(
        self, 
        media_url: str, 
        scene_text: str, 
        is_approved: bool, 
        score: float, 
        explanation: str, 
        tokens_consumed: int = 0
    ):
        """Salva o resultado da validação multimodal por IA no SQLite."""
        import uuid
        val_id = f"val_{uuid.uuid4().hex[:8]}"
        query = """
        INSERT INTO media_validations (id, media_url, scene_text, is_approved, score, explanation, tokens_consumed, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
        """
        await self.db.execute(
            query, 
            (val_id, media_url, scene_text, 1 if is_approved else 0, score, explanation, tokens_consumed)
        )
