import sqlite3
import os
from pathlib import Path
import asyncio

class DBConnection:
    def __init__(self, db_path: str = "autovideodark.db"):
        self.db_path = db_path
        self._init_db()

    def _init_db(self):
        """Inicializa o banco de dados e cria as tabelas se não existirem."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        # Criação da tabela de canais
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS channels (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            niche TEXT NOT NULL,
            language TEXT NOT NULL,
            video_format TEXT DEFAULT 'horizontal',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        """)

        # Criação da tabela de execuções de pipeline
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS pipeline_executions (
            id TEXT PRIMARY KEY,
            channel_id TEXT NOT NULL,
            topic TEXT NOT NULL,
            status TEXT NOT NULL, -- 'RUNNING', 'SUCCESS', 'FAILED'
            started_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            completed_at TIMESTAMP,
            FOREIGN KEY (channel_id) REFERENCES channels(id)
        );
        """)

        # Criação da tabela de tarefas do pipeline (para checkpoint)
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS tasks (
            id TEXT PRIMARY KEY,
            pipeline_execution_id TEXT NOT NULL,
            task_name TEXT NOT NULL,
            input_hash TEXT NOT NULL,
            status TEXT NOT NULL, -- 'PENDING', 'RUNNING', 'COMPLETED', 'FAILED'
            output_data TEXT, -- JSON com os dados de retorno da task
            error_message TEXT,
            retry_count INTEGER DEFAULT 0,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (pipeline_execution_id) REFERENCES pipeline_executions(id)
        );
        """)

        # Criação da tabela de cache central
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS cache (
            key_hash TEXT PRIMARY KEY,
            cache_category TEXT NOT NULL,
            data_payload TEXT NOT NULL,
            version TEXT NOT NULL,
            expires_at TIMESTAMP NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        """)

        # Criação da tabela de auditoria de erros
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS pipeline_errors (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            pipeline_execution_id TEXT,
            task_name TEXT,
            exception_class TEXT NOT NULL,
            stacktrace TEXT NOT NULL,
            timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        """)

        # Criação da tabela de resultados de validação de mídia (Módulo 4)
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS media_validations (
            id TEXT PRIMARY KEY,
            media_url TEXT NOT NULL,
            scene_text TEXT NOT NULL,
            is_approved INTEGER NOT NULL,
            score REAL NOT NULL,
            explanation TEXT,
            tokens_consumed INTEGER DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        """)

        # Criação da tabela de custos financeiros (Módulo 12)
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS financial_costs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            pipeline_execution_id TEXT NOT NULL,
            task_name TEXT NOT NULL,
            provider_name TEXT NOT NULL,
            tokens_used INTEGER DEFAULT 0,
            cost_usd REAL DEFAULT 0.0,
            timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (pipeline_execution_id) REFERENCES pipeline_executions(id)
        );
        """)

        # Criação da tabela de resultados de QA (Módulo 9)
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS qa_results (
            id TEXT PRIMARY KEY,
            pipeline_execution_id TEXT NOT NULL,
            checker_name TEXT NOT NULL,
            status TEXT NOT NULL,
            validation_details TEXT,
            checked_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (pipeline_execution_id) REFERENCES pipeline_executions(id)
        );
        """)

        conn.commit()
        conn.close()

    async def execute(self, query: str, params: tuple = ()) -> list:
        """Executa uma query no banco de dados de forma assíncrona thread-safe."""
        def _run():
            conn = sqlite3.connect(self.db_path)
            # Retorna resultados como dicionários para facilidade de uso
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute(query, params)
            
            # Se for uma operação de escrita, faz commit
            if query.strip().upper().startswith(("INSERT", "UPDATE", "DELETE", "REPLACE")):
                conn.commit()
                result = []
            else:
                result = [dict(row) for row in cursor.fetchall()]
                
            conn.close()
            return result

        return await asyncio.to_thread(_run)
