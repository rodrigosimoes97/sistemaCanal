from abc import ABC, abstractmethod
from typing import Any, Dict
import hashlib
import json
import logging
from database.repository import DBRepository

class BaseTask(ABC):
    def __init__(self, execution_id: str, context: Dict[str, Any], db_repo: DBRepository, logger: logging.Logger):
        self.execution_id = execution_id
        self.pipeline_execution_id = execution_id  # Alias to prevent 'no attribute' errors
        self.context = context
        self.db = db_repo
        self.logger = logger
        self.task_name = self.__class__.__name__
        # ID exclusivo da tarefa dentro deste pipeline
        self.task_id = f"{self.execution_id}_{self.task_name}"

    @abstractmethod
    async def run(self) -> Dict[str, Any]:
        """Contém a lógica de negócio específica da tarefa. Retorna o dicionário de outputs."""
        pass

    @abstractmethod
    async def rollback(self) -> None:
        """Limpa efeitos colaterais locais em caso de falhas da tarefa."""
        pass

    @abstractmethod
    def get_inputs_to_hash(self) -> Dict[str, Any]:
        """Retorna os dados de entrada relevantes que determinam o cache desta tarefa."""
        pass

    def get_cache_key(self) -> str:
        """Gera uma chave SHA-256 baseada na entrada determinística da tarefa."""
        inputs = self.get_inputs_to_hash()
        serialized = json.dumps(inputs, sort_keys=True, default=str)
        return hashlib.sha256(serialized.encode("utf-8")).hexdigest()

    async def execute(self) -> Dict[str, Any]:
        """Orquestra o ciclo de vida completo da execução com tratamento de erros, cache e log."""
        input_hash = self.get_cache_key()
        
        # 1. Verifica se já foi executado com sucesso anteriormente (Checkpoint)
        checkpoint = await self.db.get_task_checkpoint(self.execution_id, self.task_name, input_hash)
        if checkpoint and checkpoint["status"] == "COMPLETED":
            self.logger.info(f"[Task Cache] Pulando '{self.task_name}' (resultado recuperado do checkpoint)")
            return checkpoint["output"]

        # 2. Marca a tarefa como em andamento
        self.logger.info(f"[Task Start] Executando tarefa '{self.task_name}'...")
        await self.db.update_task_status(self.task_id, self.execution_id, self.task_name, input_hash, "RUNNING")

        try:
            # 3. Executa a lógica de fato
            output = await self.run()
            
            # 4. Registra sucesso no banco de dados
            await self.db.update_task_status(
                task_id=self.task_id,
                execution_id=self.execution_id,
                task_name=self.task_name,
                input_hash=input_hash,
                status="COMPLETED",
                output_data=output
            )
            
            # --- CÁLCULO E REGISTRO DE CUSTOS (Módulo 12) ---
            await self._audit_financial_cost(output)
            
            self.logger.info(f"[Task End] Concluída tarefa '{self.task_name}' com sucesso.")
            return output
            
        except Exception as e:
            self.logger.error(f"[Task Error] Erro na tarefa '{self.task_name}': {e}")
            
            # 5. Registra erro no banco de dados e na tabela de logs de erros
            await self.db.update_task_status(
                task_id=self.task_id,
                execution_id=self.execution_id,
                task_name=self.task_name,
                input_hash=input_hash,
                status="FAILED",
                error_message=str(e)
            )
            await self.db.log_pipeline_error(self.execution_id, self.task_name, e)
            
            # 6. Executa rollback local para evitar arquivos temporários órfãos
            try:
                await self.rollback()
            except Exception as rollback_err:
                self.logger.error(f"[Rollback Fail] Falha no rollback de '{self.task_name}': {rollback_err}")
                
            raise e

    async def _audit_financial_cost(self, output: Dict[str, Any]) -> None:
        """Calcula e persiste o custo financeiro aproximado baseado nos dados consumidos pela tarefa."""
        tokens = 0
        cost_usd = 0.0
        provider = "local"

        # 1. Se a tarefa interagiu com a LLM (GenerateScript, SearchMedia contendo validações, etc.)
        if self.task_name == "GenerateScript":
            # Estima consumo de tokens para a geração do roteiro (ex: Gemini Flash: $0.075 / 1M input, $0.30 / 1M output)
            provider = "gemini"
            # Estimativa básica caso o objeto output não possua contagem de tokens real exposta
            tokens = 1500
            cost_usd = (tokens / 1_000_000) * 0.30
        elif self.task_name == "SearchMedia" or self.task_name == "DownloadMedia":
            # Validações por IA Vision
            provider = "gemini-vision"
            # Obtém tokens consumidos nas validações acumuladas
            if isinstance(output, dict) and "downloads" in output:
                # Soma tokens consumidos e reportados pelas validações das mídias baixadas
                for scene_val in output["downloads"].values():
                    tokens += scene_val.get("quality_score", 0) * 500  # aproximação heurística de tokens
            cost_usd = (tokens / 1_000_000) * 0.30

        if tokens > 0 or cost_usd > 0.0:
            try:
                await self.db.log_financial_cost(
                    execution_id=self.execution_id,
                    task_name=self.task_name,
                    provider=provider,
                    tokens=tokens,
                    cost_usd=round(cost_usd, 6)
                )
                self.logger.info(f"[Financial Log] Tarefa {self.task_name} gastou {tokens} tokens (~${round(cost_usd, 6)} USD) via {provider.upper()}")
            except Exception as e:
                self.logger.warning(f"Erro ao salvar custos financeiros no banco de dados: {e}")

