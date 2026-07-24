import os
from pathlib import Path
import jinja2
from typing import Dict, Any, Optional

class PromptManager:
    _instance: Optional['PromptManager'] = None

    def __new__(cls, *args, **kwargs):
        if not cls._instance:
            cls._instance = super(PromptManager, cls).__new__(cls)
        return cls._instance

    def __init__(self, prompts_dir: Optional[Path] = None):
        # Evita reconfigurar na chamada múltipla do Singleton
        if hasattr(self, 'initialized') and self.initialized:
            return
            
        if prompts_dir is None:
            # Caminho padrão no workspace
            self.prompts_dir = Path(__file__).resolve().parent.parent / "prompts"
        else:
            self.prompts_dir = Path(prompts_dir)
            
        self.prompts_dir.mkdir(parents=True, exist_ok=True)
        
        # Configura o carregador de templates Jinja2 para a pasta prompts/
        self.env = jinja2.Environment(
            loader=jinja2.FileSystemLoader(str(self.prompts_dir)),
            autoescape=False,
            trim_blocks=True,
            lstrip_blocks=True
        )
        self.initialized = True

    def get_prompt(self, category: str, name_with_version: str, **variables: Any) -> str:
        """
        Carrega e renderiza um prompt específico usando Jinja2.
        
        Exemplo:
            manager.get_prompt("script", "generate_script_v1.0", topic="Oceano")
        """
        template_name = f"{category}/{name_with_version}.txt"
        
        try:
            template = self.env.get_template(template_name)
        except jinja2.TemplateNotFound:
            # Sistema de Fallback: se não encontrar com versão, tenta o default
            fallback_name = f"{category}/default.txt"
            try:
                template = self.env.get_template(fallback_name)
            except jinja2.TemplateNotFound:
                raise FileNotFoundError(
                    f"Prompt não encontrado em '{template_name}' nem o fallback em '{fallback_name}'."
                )

        return template.render(**variables)
