import json
import traceback
from typing import Optional, Dict, Any
from database.connection import DBConnection

class DBRepository:
    def __init__(self, db_conn: Optional[DBConnection] = None):
        self.db = db_conn or DBConnection()

    async def register_channel(self, channel_id: str, name: str, niche: str, language: str, format: str):
        """Cadastra ou atualiza as configurações de um canal."""
        query = """
        INSERT OR REPLACE INTO channels (id, name, niche, language, video_format)
        VALUES (?, ?, ?, ?, ?)
        """
        await self.db.execute(query, (channel_id, name, niche, language, format))

    async def create_pipeline_execution(self, execution_id: str, channel_id: str, topic: str):
        """Registra o início da execução de um pipeline de vídeo (ignora se já existir para suporte a checkpoint)."""
        query = """
        INSERT OR IGNORE INTO pipeline_executions (id, channel_id, topic, status)
        VALUES (?, ?, ?, 'RUNNING')
        """
        await self.db.execute(query, (execution_id, channel_id, topic))

    async def update_pipeline_execution_status(self, execution_id: str, status: str):
        """Atualiza o status de conclusão do pipeline."""
        query = """
        UPDATE pipeline_executions 
        SET status = ?, completed_at = CURRENT_TIMESTAMP
        WHERE id = ?
        """
        await self.db.execute(query, (status, execution_id))

    async def get_task_checkpoint(self, execution_id: str, task_name: str, input_hash: str) -> Optional[Dict[str, Any]]:
        """Busca o status e outputs salvos de uma tarefa para saber se pode pular (checkpoint)."""
        query = """
        SELECT status, output_data, error_message 
        FROM tasks 
        WHERE pipeline_execution_id = ? AND task_name = ? AND input_hash = ?
        """
        rows = await self.db.execute(query, (execution_id, task_name, input_hash))
        if rows:
            row = rows[0]
            # Se a tarefa foi concluída com sucesso, retorna os dados de saída desserializados
            if row["status"] == "COMPLETED" and row["output_data"]:
                return {
                    "status": "COMPLETED",
                    "output": json.loads(row["output_data"])
                }
            return {
                "status": row["status"],
                "error": row["error_message"]
            }
        return None

    async def update_task_status(
        self, 
        task_id: str,
        execution_id: str, 
        task_name: str, 
        input_hash: str, 
        status: str, 
        output_data: Optional[Dict[str, Any]] = None, 
        error_message: Optional[str] = None
    ):
        """Insere ou atualiza o status de execução de uma tarefa."""
        output_json = json.dumps(output_data, ensure_ascii=False) if output_data is not None else None
        
        query = """
        INSERT INTO tasks (id, pipeline_execution_id, task_name, input_hash, status, output_data, error_message, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
        ON CONFLICT(id) DO UPDATE SET
            status = excluded.status,
            output_data = excluded.output_data,
            error_message = excluded.error_message,
            updated_at = CURRENT_TIMESTAMP
        """
        await self.db.execute(query, (task_id, execution_id, task_name, input_hash, status, output_json, error_message))

    async def log_pipeline_error(self, execution_id: str, task_name: str, exception: Exception):
        """Registra logs de erros e stacktraces no banco de dados para observabilidade."""
        exc_class = exception.__class__.__name__
        stacktrace = "".join(traceback.format_exception(type(exception), exception, exception.__traceback__))
        
        query = """
        INSERT INTO pipeline_errors (pipeline_execution_id, task_name, exception_class, stacktrace)
        VALUES (?, ?, ?, ?)
        """
        await self.db.execute(query, (execution_id, task_name, exc_class, stacktrace))

    async def log_financial_cost(self, execution_id: str, task_name: str, provider: str, tokens: int, cost_usd: float):
        """Registra o custo financeiro consumido por uma tarefa no SQLite."""
        query = """
        INSERT INTO financial_costs (pipeline_execution_id, task_name, provider_name, tokens_used, cost_usd)
        VALUES (?, ?, ?, ?, ?)
        """
        await self.db.execute(query, (execution_id, task_name, provider, tokens, cost_usd))
