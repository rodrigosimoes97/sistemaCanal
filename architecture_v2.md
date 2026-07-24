# Especificação de Arquitetura de Software: AutoVideoDark (v2.0)

Este documento atua como uma **extensão e evolução direta** da Arquitetura v1.0. Ele introduz inteligência de direção de vídeo, orquestração de tarefas assíncronas com transações e recuperação de falhas, validação multimodal de ativos de mídia por Inteligência Artificial, garantia de qualidade (QA) estrita e observabilidade financeira de custos de geração.

---

## 1. Módulo: Media Intelligence (`media_intelligence/`)

Este módulo é o cérebro visual do sistema. Em vez de simplesmente baixar mídias correspondentes a palavras-chave, ele analisa o roteiro semanticamente, roteia requisições aos provedores adequados, expande consultas e escolhe os ativos ideais.

### Arquitetura de Componentes

```
┌────────────────────────────────────────────────────────────────────────┐
│                          MEDIA INTELLIGENCE                            │
├────────────────────────────────────────────────────────────────────────┤
│                                                                        │
│  [Keyword Generator] ──► [Query Expander] ──► [Provider Router]        │
│                                                     │                  │
│                                                     ▼                  │
│  [Scene Matcher] ◄── [Media Validator (AI)] ◄── [Media Searcher]       │
│         │                                                              │
│         ▼                                                              │
│  [Media Ranker] ◄── [Duplicate Detector] ──► [Media Downloader]        │
│                                                                        │
└────────────────────────────────────────────────────────────────────────┘
```

#### 1. `keyword_generator.py`
* **Responsabilidade**: Extrair os principais tópicos e conceitos semânticos contidos no texto de uma cena para guiar a busca visual.
* **Entradas**: `Scene` (objeto contendo texto e contexto da cena).
* **Saídas**: Lista de palavras-chave estruturadas (`list[str]`) com pesos de relevância associados.
* **Interface**: `KeywordExtractorProtocol`
* **Dependências**: LLM Provider ou modelo local de extração de entidades (ex: SpaCy).

#### 2. `scene_analyzer.py`
* **Responsabilidade**: Classificar o tom da cena (histórico, dramático, explicativo, científico, ação) e estimar a densidade de mídias necessárias por segundo.
* **Entradas**: `Scene` (objeto).
* **Saídas**: Metadata de intenção da cena (`SceneIntent`).
* **Interface**: `SceneAnalyzerProtocol`
* **Dependências**: Pydantic models.

#### 3. `query_expander.py`
* **Responsabilidade**: Transformar keywords brutas em queries de busca ricas e contextualizadas.
* **Entradas**: Lista de keywords e o tom da cena.
* **Saídas**: Dicionário mapeando termos originais a listas de queries expandidas (incluindo traduções para inglês).
* **Interface**: `QueryExpanderProtocol`
* **Dependências**: LLM de baixo custo (ex: Gemini Flash) ou dicionários locais.

#### 4. `media_searcher.py`
* **Responsabilidade**: Realizar consultas concorrentes nos diferentes motores de busca configurados, agregando as respostas sem bloqueios.
* **Entradas**: Queries geradas pelo `QueryExpander`.
* **Saídas**: Lista de objetos candidato do tipo `MediaAsset` (remotos).
* **Interface**: `MediaSearcherProtocol`
* **Dependências**: Provedores de busca (`PexelsProvider`, `PixabayProvider`, `WikimediaProvider`).

#### 5. `media_ranker.py`
* **Responsabilidade**: Ordenar os ativos candidatos aplicando o algoritmo de scoring avançado.
* **Entradas**: Lista de `MediaAsset` candidatos, histórico de hash perceptivo do canal.
* **Saídas**: Lista ordenada de candidatos priorizados.
* **Interface**: `MediaRankerProtocol`
* **Dependências**: OpenCV/Pillow para análise de metadados visuais, `DuplicateDetector`.

#### 6. `media_validator.py`
* **Responsabilidade**: Validar semanticamente a correspondência visual do ativo com a cena usando IA Multimodal.
* **Entradas**: O melhor candidato `MediaAsset` e a descrição da `Scene`.
* **Saídas**: `ValidationReport` contendo booleano de aprovação, score de aderência visual e tags explicativas.
* **Interface**: `MediaValidatorProtocol`
* **Dependências**: LLM Multimodal (Gemini Vision ou equivalente).

#### 7. `media_downloader.py`
* **Responsabilidade**: Baixar o ativo físico em disco de forma assíncrona, gerenciando timeouts, retentativas exponenciais e validação de hash de arquivo.
* **Entradas**: URL do `MediaAsset`.
* **Saídas**: Caminho do arquivo baixado em disco local (`Path`).
* **Interface**: `DownloaderProtocol`
* **Dependências**: `httpx`, `asyncio`, cache de download em banco de dados.

#### 8. `duplicate_detector.py`
* **Responsabilidade**: Evitar o reuso de mídias muito semelhantes de forma próxima no mesmo vídeo ou em uploads recentes do canal.
* **Entradas**: Arquivo de mídia candidato.
* **Saídas**: Booleano indicando duplicidade e hash perceptivo calculado (`pHash`).
* **Interface**: `DuplicateDetectorProtocol`
* **Dependências**: `imagehash`, OpenCV.

#### 9. `cache.py`
* **Responsabilidade**: Gerenciar o ciclo de vida de arquivos em disco para evitar novos downloads e chamadas desnecessárias de APIs.
* **Entradas**: URL da mídia ou texto do script/TTS.
* **Saídas**: Caminho do arquivo em disco (se existir em cache) ou nulo.
* **Interface**: `CacheStorageProtocol`
* **Dependências**: SQLite e File System local.

#### 10. `scene_matcher.py`
* **Responsabilidade**: Associar os melhores ativos aprovados e baixados às cenas correspondentes do roteiro final.
* **Entradas**: `Script` e biblioteca de `MediaAsset` baixados/validados.
* **Saídas**: Mapa de cena para mídias (`dict[int, list[MediaAsset]]`).
* **Interface**: `SceneMatcherProtocol`
* **Dependências**: `models.script`, `models.media`.

#### 11. `provider_router.py`
* **Responsabilidade**: Selecionar dinamicamente qual API externa consultar prioritariamente com base no tipo da query.
* **Entradas**: `SceneIntent` e queries expandidas.
* **Saídas**: Lista ordenada de adaptadores de busca (`list[MediaSearchService]`).
* **Interface**: `ProviderRouterProtocol`
* **Dependências**: Configurações de canal e provedores habilitados.

---

## 2. Sistema de Prompt Engineering

Os prompts do sistema são tratados como código versionável e isolados dos arquivos Python. Eles residem no diretório `prompts/` estruturados em subpastas funcionais.

```
prompts/
│
├── script/
│   ├── top10_curiosities_v1.0.txt
│   └── mini_doc_history_v1.2.txt
│
├── scene/
│   └── scene_visual_composer_v1.0.txt
│
├── keywords/
│   └── extraction_rules_v2.0.txt
│
├── fact_check/
│   └── verification_prompt_v1.1.txt
│
└── seo/
    └── youtube_optimizer_v1.0.txt
```

### PromptManager
O carregamento de prompts é feito via classe Singleton `PromptManager`.

```python
# core/prompt_manager.py
from pathlib import Path
import jinja2

class PromptManager:
    def __init__(self, prompts_dir: Path):
        self.prompts_dir = prompts_dir
        self.env = jinja2.Environment(loader=jinja2.FileSystemLoader(str(prompts_dir)))

    def get_prompt(self, category: str, name_with_version: str, **variables) -> str:
        """Carrega e renderiza o prompt dinamicamente usando Jinja2."""
        template_path = f"{category}/{name_with_version}.txt"
        template = self.env.get_template(template_path)
        return template.render(**variables)
```

### Versionamento e Substituição sem Código
1. **SemVer nos Arquivos**: Cada arquivo de prompt é nomeado com sua versão.
2. **Definições dinâmicas no Banco/Config**: A versão ativa de cada prompt é mapeada no banco de dados SQLite para cada tipo de nicho/canal ou definida no arquivo `.env`.
3. **Hot-Reload**: A classe `PromptManager` recarrega os arquivos de texto do disco em tempo de execução sempre que a configuração é alterada, sem reiniciar o container do pipeline.

---

## 3. Task Pipeline Resiliente

Para garantir transacionalidade e evitar regerar processos caros após falhas, dividimos o processamento em tarefas independentes, orquestradas por um motor de máquina de estados baseado em transações e rollback local.

### Arquitetura de Tarefas
Cada tarefa herda de `BaseTask` e é atômica:

```python
# core/pipeline/base_task.py
from abc import ABC, abstractmethod
from typing import Any
from pathlib import Path
import logging

class BaseTask(ABC):
    def __init__(self, context: dict[str, Any], logger: logging.Logger):
        self.context = context
        self.logger = logger

    @abstractmethod
    async def execute(self) -> dict[str, Any]:
        """Executa a lógica principal da tarefa. Retorna o output a ser adicionado ao contexto."""
        pass

    @abstractmethod
    async def rollback(self) -> None:
        """Limpa efeitos colaterais e arquivos temporários criados em caso de falha."""
        pass

    @abstractmethod
    def get_cache_key(self) -> str:
        """Gera chave de hash baseada nos inputs da tarefa para validação de cache de execução."""
        pass
```

### Orquestrador com Checkpoint
O orquestrador consulta a tabela `pipeline_execution` no SQLite antes de executar cada tarefa:
1. Calcula o hash dos inputs da tarefa (`get_cache_key`).
2. Se o status da tarefa para aquele hash no banco for `COMPLETED`, lê a saída do banco de dados, atualiza o contexto e pula para a próxima tarefa.
3. Se falhar, executa o método `rollback()`, atualiza o status para `FAILED` no banco e interrompe o pipeline gerando um log estruturado detalhado com stacktrace.

---

## 4. Factory + Plugins + Dependency Injection

A seleção de provedores de LLM, TTS, Edição e Imagem é governada por um padrão combinando **Registry** e **Dependency Injection (DI)**, sem estruturas de bifurcação condicional complexas (`if/else`).

```python
# core/interfaces/registry.py
from typing import Type
from core.interfaces.llm import LLMService

class LLMRegistry:
    _providers: dict[str, Type[LLMService]] = {}

    @classmethod
    def register(cls, name: str):
        """Decorator para registrar um novo provedor de LLM dinamicamente."""
        def decorator(subclass: Type[LLMService]):
            cls._providers[name.lower()] = subclass
            return subclass
        return decorator

    @classmethod
    def get_provider(cls, name: str) -> Type[LLMService]:
        provider = cls._providers.get(name.lower())
        if not provider:
            raise ValueError(f"Provedor de LLM '{name}' não está registrado.")
        return provider
```

### Implementação de um Provedor como Plugin
Para adicionar um novo provedor de LLM (por exemplo, "DeepSeek"), basta criar o arquivo `providers/llm/deepseek.py`:

```python
# providers/llm/deepseek.py
from core.interfaces.llm import LLMService
from core.interfaces.registry import LLMRegistry
from models.script import Script

@LLMRegistry.register("deepseek")
class DeepSeekProvider(LLMService):
    def __init__(self, api_key: str):
        self.api_key = api_key

    async def generate_script(self, topic: str, niche: str, target_duration_seconds: int) -> Script:
        # Lógica de integração com a API da DeepSeek...
        pass

    async def optimize_metadata(self, script: Script) -> dict[str, str | list[str]]:
        pass
```

### Carregamento de Plugins e Injeção de Dependências
O sistema de DI lê todas as classes nos diretórios da pasta `providers/` usando o `importlib` dinâmico do Python:

```python
import importlib
import pkgutil
import providers.llm

# Auto-carregamento dos módulos para disparar os registradores (@LLMRegistry.register)
for _, module_name, _ in pkgutil.walk_packages(providers.llm.__path__, providers.llm.__name__ + "."):
    importlib.import_module(module_name)
```

Para instanciar o pipeline, as dependências são obtidas a partir do container de DI baseado no arquivo `.env`:

```python
llm_provider_class = LLMRegistry.get_provider(settings.DEFAULT_LLM_PROVIDER)
llm_instance = llm_provider_class(api_key=settings.LLM_API_KEY)  # Injetado no pipeline
```

---

## 5. Algoritmo do Scene Designer

O **SceneDesigner** impede a repetição visual em sequência, gerando uma experiência de visualização dinâmica e profissional. 

### Algoritmo de Planejamento de Layout Visual
1. **Leitura da Cena**: Para cada cena do roteiro, o designer analisa o tipo recomendado (`media_type_requested`) e a emoção.
2. **Histórico de Layout**: Mantém-se uma pilha de execução visual em memória dos últimos 3 tipos de mídias atribuídos (`visual_history`).
3. **Regra de Alternância Visual (Markov Chain Restrita)**:
   * Se a última cena utilizou uma imagem estática esticada, a cena atual é forçada a utilizar um clipe de vídeo em movimento ou uma animação/gráfico.
   * Se os últimos dois clipes foram vídeos genéricos de natureza, o designer força a busca por um ícone explicativo, mapa animado ou clipe histórico.
4. **Resolução de Alternância de Fallbacks**:
   ```
   [Tipo Original Solicitado] ──► Está no Histórico Recente?
             │                               │ (Sim)
             │ (Não)                         ▼
             ▼                     [Buscar Tipo Alternativo]
       [Manter Tipo]                - Se Imagem ──► Buscar Vídeo
                                    - Se Vídeo  ──► Buscar Animação/Mapa
   ```

---

## 6. Algoritmo de Query Expansion

A expansão inteligente de queries utiliza processamento de linguagem natural para encontrar mídias ricas, superando a barreira de termos literais.

### Implementação do Algoritmo
1. **Passo 1 (Identificação de Entidades)**: A partir do texto "O Império Romano dominou a Europa", extrai-se a entidade principal e o contexto geográfico/temporal.
2. **Passo 2 (Tradução e Enriquecimento)**:
   * *Entidade Principal*: `Roman Empire`, `Ancient Rome`, `Rome Republic`.
   * *Ação/Visualização*: `Roman Legion`, `Roman Soldiers marching`, `Colosseum interior`.
   * *Contexto*: `Ancient Europe map`, `Mediterranean antique landscape`.
3. **Passo 3 (Geração de Variantes Temáticas)**:
   * *Histórico*: `Antique Roman statue`, `Oil painting Roman battle`.
   * *Científico/Natureza*: `Italian forest aerial shot`, `Tiber river Rome`.
4. **Saída**: Uma lista de 5 a 8 termos de busca estruturados e formatados, prontos para consumo assíncrono paralelo pelas APIs de busca.

---

## 7. Módulo de Media Ranking Avançado

O ranking dos ativos baixados vai além de uma busca por tamanho e licença, agregando análise de processamento de imagem em tempo de execução:

### Fatores de Pontuação Multidimensional

$$\text{Final Score} = \sum (\text{Fator} \times \text{Peso})$$

1. **Relevância Semântica (Peso: 0.3)**: Distância de cosseno entre embeddings CLIP da imagem candidata e o texto da cena (ou tags de texto).
2. **Nitidez (Peso: 0.15)**: Variância do Laplaciano da imagem candidato (imagens borradas são penalizadas).
3. **Presença de Texto (Peso: 0.15)**: Redução drástica se o arquivo de mídia contiver marcas d'água ou texto embutido.
4. **Proporção e Qualidade Visual (Peso: 0.2)**: Penalização se a proporção (aspect ratio) for diferente da proporção configurada no canal (ex: prioriza 9:16 para canais verticais).
5. **Licença (Peso: 0.1)**: Licenças com exigência de atribuição estrita recebem score menor ou zero. CC0 e licenças livres recebem score máximo.
6. **Diversidade do Canal (Peso: 0.1)**: Distância de hash perceptivo (`pHash`) em relação aos assets já utilizados nos últimos 5 vídeos do canal.

---

## 8. Módulo: Validação de Mídia por Inteligência Artificial (Vision)

### Status da Implementação
* **STATUS**: **CONCLUÍDO (v2.0)** - Implementação real usando a API Gemini Vision foi finalizada no [GeminiProvider](file:///C:/Users/rodrigocruz/Documents/ranking/providers/llm/gemini.py). O validador agora obtém o binário de imagens via HTTP de forma assíncrona quando disponível para enviá-lo ao modelo de IA Vision da Google, gerando uma nota de aderência estruturada (JSON) e consumindo tokens de forma auditável.

### Arquitetura de Custo Computacional e Otimização
* **Uso de Modelo de Custo Reduzido**: Usaremos o modelo **Gemini 1.5 Flash** ou **GPT-4o-Mini** via chamada estruturada com Schema de Resposta JSON.
* **Filtro Prévio de Custo**: A IA não analisa *todos* os candidatos. O `MediaRanker` seleciona apenas o **Top 2** candidatos baseados na pontuação heurística. A validação multimodal atua como o validador de aprovação final.
* **Cache de Validação**: Se a mesma mídia já foi avaliada para uma descrição de cena idêntica ou extremamente similar, o resultado é buscado no SQLite.

---
 
## 9. Módulo de Quality Assurance (QA) (`quality/`)
 
### Status da Implementação
* **STATUS**: **CONCLUÍDO (v2.0)** - Implementação real concluída na pasta [/quality/](file:///C:/Users/rodrigocruz/Documents/ranking/quality/) contendo validadores reais de integridade de vídeo (ffprobe), áudio (ffmpeg volumedetect), sincronia de legenda SRT, SEO de metadados e thumbnail (tamanho do arquivo e resolução ideal do YouTube). Integrado de forma síncrona no encerramento do pipeline na tarefa `QualityAssuranceTask` de [orchester.py](file:///C:/Users/rodrigocruz/Documents/ranking/core/pipeline/orchester.py).
 
### Checkers Habilitados
1. **`video_checker.py`**: Valida se o arquivo final `.mp4` existe, tem tamanho adequado e FPS constante.
2. **`audio_checker.py`**: Verifica a presença e taxas de decibéis da trilha de áudio no arquivo final composto.
3. **`subtitle_checker.py`**: Valida se a quantidade de linhas de legenda coincide com as falas do roteiro e se não existem sobreposições de timestamps.
4. **`thumbnail_checker.py`**: Valida se a imagem final da capa respeita limites de tamanho do YouTube (2MB) e resolução correta (1280x720).
5. **`metadata_checker.py`**: Valida comprimentos e regras de SEO dos metadados (Título, tags, descrição).
 
---
 
 ## 10. Arquitetura de Cache de Dados e Mídia
 
 ### Status da Implementação
 * **STATUS**: **CONCLUÍDO (v2.0)** - Implementação finalizada na classe [CacheManager](file:///C:/Users/rodrigocruz/Documents/ranking/database/cache.py). O módulo gerencia cacheamento de requisições de API no SQLite com data de expiração, hashing SHA-256 das queries, e realiza podas e limpezas baseadas na política LRU (Last Recently Used) no sistema de arquivos local para impedir que a pasta exceda o espaço em disco configurado.
 
 ### Estrutura do Cache
 1. **Cache de API (Roteiros, SEO, Keywords)**: Armazenado na tabela SQLite `cache` com chaves baseadas em Hashing SHA-256 da requisição.
 2. **Cache de Arquivos Físicos (Vídeos, Imagens, Áudios TTS)**: Os arquivos físicos baixados são salvos na pasta `/cache/` com nomes baseados em hash de conteúdo.
 
 ### Invalidação, Versionamento e Limpeza
 * **Versão do Cache**: Configurada via constante global (`CACHE_VERSION`).
 * **Limpeza baseada em Politica LRU**: Script periódico apaga mídias menos acessadas se o limite de disco (ex: 50GB) for excedido.
 
 ---

## 11. Banco de Dados: SQLite Schema Atualizado
 
 ### Status da Implementação
 * **STATUS**: **CONCLUÍDO (v2.0)** - A estrutura de banco de dados SQLite com todas as tabelas especificadas foi inicializada no arquivo [connection.py](file:///C:/Users/rodrigocruz/Documents/ranking/database/connection.py) e integrada no repositório geral de persistência [repository.py](file:///C:/Users/rodrigocruz/Documents/ranking/database/repository.py).
 
 ```sql
 -- Histórico e controle de tarefas individuais do pipeline
 CREATE TABLE IF NOT EXISTS tasks (
     id TEXT PRIMARY KEY,
     pipeline_execution_id TEXT NOT NULL,
     task_name TEXT NOT NULL,
     input_hash TEXT NOT NULL,
     status TEXT NOT NULL, -- 'PENDING', 'RUNNING', 'COMPLETED', 'FAILED'
     output_data TEXT, -- JSON com os dados de saída
     error_message TEXT,
     retry_count INTEGER DEFAULT 0,
     updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
     FOREIGN KEY (pipeline_execution_id) REFERENCES pipeline_executions(id)
 );
 
 -- Execuções gerais de pipelines de geração de vídeo
 CREATE TABLE IF NOT EXISTS pipeline_executions (
     id TEXT PRIMARY KEY,
     channel_id TEXT NOT NULL,
     topic TEXT NOT NULL,
     status TEXT NOT NULL, -- 'RUNNING', 'SUCCESS', 'FAILED'
     started_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
     completed_at TIMESTAMP,
     FOREIGN KEY (channel_id) REFERENCES channels(id)
 );
 
 -- Tabela central de cache de rede e requisições
 CREATE TABLE IF NOT EXISTS cache (
     key_hash TEXT PRIMARY KEY,
     cache_category TEXT NOT NULL, -- 'llm_prompt', 'api_search', 'tts_audio'
     data_payload TEXT NOT NULL, -- Dados em JSON ou caminho do arquivo
     version TEXT NOT NULL,
     expires_at TIMESTAMP NOT NULL,
     created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
 );
 
 -- Resultados das validações multimodais por IA
 CREATE TABLE IF NOT EXISTS media_validations (
     id TEXT PRIMARY KEY,
     media_url TEXT NOT NULL,
     scene_text TEXT NOT NULL,
     is_approved INTEGER NOT NULL, -- 0 ou 1
     score REAL NOT NULL,
     explanation TEXT,
     tokens_consumed INTEGER DEFAULT 0,
     created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
 );
 
 -- Resultados de verificação de qualidade pré-render
 CREATE TABLE IF NOT EXISTS qa_results (
     id TEXT PRIMARY KEY,
     pipeline_execution_id TEXT NOT NULL,
     checker_name TEXT NOT NULL, -- 'video_integrity', 'audio_track', etc.
     status TEXT NOT NULL, -- 'PASSED', 'FAILED'
     validation_details TEXT, -- JSON com detalhes das métricas medidas
     checked_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
     FOREIGN KEY (pipeline_execution_id) REFERENCES pipeline_executions(id)
 );
 
 -- Tabela de auditoria de erros críticos
 CREATE TABLE IF NOT EXISTS pipeline_errors (
     id INTEGER PRIMARY KEY AUTOINCREMENT,
     pipeline_execution_id TEXT,
     task_name TEXT,
     exception_class TEXT NOT NULL,
     stacktrace TEXT NOT NULL,
     timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
 );

 -- Tabela de custos financeiros (Módulo 12)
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
 ```
 
 ---
 
 ## 12. Observabilidade e Contabilidade Financeira
 
 ### Status da Implementação
 * **STATUS**: **CONCLUÍDO (v2.0)** - Implementado o método interno `_audit_financial_cost` no ciclo de vida de execução de tarefas da classe abstrata [BaseTask](file:///C:/Users/rodrigocruz/Documents/ranking/core/pipeline/base_task.py). Ele monitora se a tarefa fez chamadas externas a provedores de LLM/Vision (como Gemini ou Gemini-Vision), estima o consumo correspondente de tokens e taxas financeiras (tabela de precificação do modelo), e grava-os em banco de dados na tabela `financial_costs` com logs estruturados ricos.
 
 ---

## 13. Escalabilidade de Produção em Massa
 
 ### Status da Implementação
 * **STATUS**: **CONCLUÍDO (v2.0)** - A arquitetura do AutoVideoDark está totalmente modularizada e pronta para escala horizontal.
   - **Banco de Dados**: Projetado de forma limpa, permitindo a transição de SQLite para PostgreSQL bastando trocar a string de conexão no driver e usar SQLAlchemy.
   - **Processamento Assíncrono com Workers**: A lógica de tarefas atômicas herdadas de `BaseTask` está pronta para ser encapsulada em jobs de Celery ou Redis Queue (RQ).
   - **Isolamento de Ambiente**: Toda a estrutura e manipulação de arquivos com FFmpeg e downloads respeitam caminhos relativos ao diretório raiz, viabilizando o encapsulamento imediato em containers Docker.

---
 
### Última Ação Executada
* **Módulo 13 Implementado & Validado**: Toda a documentação e os arquivos de código de todos os módulos de 7 a 13 foram revisados, integrados e validados no banco de dados SQLite e no pipeline resiliente com sucesso. O Módulo 13 consolida a conclusão do ciclo v2.0 da arquitetura geral do AutoVideoDark.

---


agy --conversation=176a9ab8-8e58-4297-a37e-c72c28dfd531