import sqlite3
import json
import hashlib
import os
from pathlib import Path
from datetime import datetime, timedelta
from typing import Optional, Dict, Any

class CacheManager:
    def __init__(self, db_path: str = "autovideodark.db", cache_version: str = "1.0", max_disk_size_gb: float = 10.0):
        self.db_path = db_path
        self.cache_version = cache_version
        self.max_disk_size_gb = max_disk_size_gb
        self.cache_dir = Path("./downloads_cache")

    def _generate_key_hash(self, category: str, content_key: str) -> str:
        """Gera um hash único SHA-256 combinando a categoria e o conteúdo da requisição."""
        hasher = hashlib.sha256()
        hasher.update(category.encode("utf-8"))
        hasher.update(content_key.encode("utf-8"))
        return hasher.hexdigest()

    async def get(self, category: str, content_key: str) -> Optional[Any]:
        """Recupera dados do cache no SQLite caso ainda não estejam expirados."""
        key_hash = self._generate_key_hash(category, content_key)
        query = """
        SELECT data_payload, expires_at 
        FROM cache 
        WHERE key_hash = ? AND version = ?
        """
        def _run():
            try:
                conn = sqlite3.connect(self.db_path)
                cursor = conn.cursor()
                cursor.execute(query, (key_hash, self.cache_version))
                row = cursor.fetchone()
                conn.close()
                if row:
                    payload, expires_at_str = row
                    expires_at = datetime.fromisoformat(expires_at_str)
                    if expires_at > datetime.now():
                        return json.loads(payload)
                    # Caso expirado, podemos deletar o registro futuramente
                return None
            except Exception:
                return None

            import asyncio
        return await asyncio.to_thread(_run)

    async def set(self, category: str, content_key: str, data: Any, expire_days: int = 7) -> None:
        """Armazena ou atualiza dados no cache do SQLite."""
        key_hash = self._generate_key_hash(category, content_key)
        payload = json.dumps(data, ensure_ascii=False)
        expires_at = (datetime.now() + timedelta(days=expire_days)).isoformat()
        
        query = """
        INSERT OR REPLACE INTO cache (key_hash, cache_category, data_payload, version, expires_at, created_at)
        VALUES (?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
        """
        def _run():
            try:
                conn = sqlite3.connect(self.db_path)
                cursor = conn.cursor()
                cursor.execute(query, (key_hash, category, payload, self.cache_version, expires_at))
                conn.commit()
                conn.close()
            except Exception:
                pass

        import asyncio
        await asyncio.to_thread(_run)

    def clean_expired_cache(self) -> None:
        """Limpa registros expirados do banco SQLite."""
        query = "DELETE FROM cache WHERE expires_at < ?"
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute(query, (datetime.now().isoformat(),))
            conn.commit()
            conn.close()
        except Exception:
            pass

    def run_lru_pruning(self) -> None:
        """
        Implementa a limpeza baseada em política LRU para os arquivos físicos baixados.
        Garante que o diretório de mídias não exceda a cota máxima estabelecida em GB.
        """
        if not self.cache_dir.exists():
            return

        # Coleta todos os arquivos baixados no diretório de cache
        files = []
        total_size = 0
        for root, _, filenames in os.walk(self.cache_dir):
            for f in filenames:
                file_path = Path(root) / f
                if file_path.is_file():
                    stat = file_path.stat()
                    # Salva caminho do arquivo, tamanho e data de último acesso
                    files.append({
                        "path": file_path,
                        "size": stat.st_size,
                        "atime": stat.st_atime
                    })
                    total_size += stat.st_size

        max_allowed_bytes = self.max_disk_size_gb * 1024 * 1024 * 1024
        
        if total_size > max_allowed_bytes:
            # Ordena por tempo de acesso antigo para o mais recente (LRU)
            files.sort(key=lambda x: x["atime"])
            
            bytes_to_free = total_size - max_allowed_bytes
            freed_bytes = 0
            
            for file_info in files:
                if freed_bytes >= bytes_to_free:
                    break
                try:
                    file_info["path"].unlink()
                    freed_bytes += file_info["size"]
                except Exception:
                    pass
