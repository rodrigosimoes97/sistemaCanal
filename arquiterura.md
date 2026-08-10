Os principais arquivos que controlam a geração de vídeos no projeto estão organizados por responsabilidade. Aqui está a estrutura 
  dos principais arquivos do sistema:                                                                                               
                                                                                                                                    
  ### 1. Interface e Porta de Entrada (API)                                                                                         
                                                                                                                                    
  • main_api.py: O servidor FastAPI que inicializa a aplicação, carrega as configurações do .env e expõe a rota /api/generate usada 
  pelo painel.                                                                                                                      
  • web_dashboard.html: O painel web onde você digita o tema, escolhe o formato, a duração e acompanha o progresso e os custos em   
  tempo real.                                                                                                                       
                                                                                                                                    
  ### 2. Orquestração do Pipeline                                                                                                   
                                                                                                                                    
  • orchester.py: O coração do sistema (TaskPipeline). Ele define a ordem exata de execução das tarefas (Módulos 1 a 9) e passa os  
  dados processados de uma tarefa para outra.                                                                                       
  • base_task.py: A classe base (BaseTask) que todas as tarefas herdam. Controla o banco de dados (checkpoints para continuar de    
  onde parou em caso de erro), logs, rollback automático de arquivos e auditoria de custos de IA.                                   
                                                                                                                                    
  ### 3. Etapas Sequenciais (Tarefas na pasta tasks/)                                                                               
                                                                                                                                    
  Cada arquivo abaixo representa uma etapa isolada do pipeline:                                                                     
                                                                                                                                    
  • generate_script.py: Envia o prompt de criação ao Gemini para gerar o roteiro estruturado com cenas.                             
  • search_media.py: Extrai termos importantes do roteiro, traduz e busca concorrentes de vídeos/imagens no Pexels.                 
  • download_media.py: Filtra semanticamente as melhores mídias usando IA de visão e faz o download físico delas.                   
  • generate_narration.py: Converte o texto das cenas em áudio MP3 falado usando o serviço de voz (TTS).                            
  • generate_subtitles.py: Cria o arquivo de legendas sincronizado .srt.                                                            
  • render_video.py: Monta o vídeo final chamando o editor de vídeo para colar mídias, áudio e legendas.                            
  • quality_assurance.py: Realiza verificações de integridade de áudio, vídeo e metadados antes de aprovar o encerramento.          
                                                                                                                                    
  ### 4. Motores de Inteligência e Edição (media_intelligence/)                                                                     
                                                                                                                                    
  • video_editor.py: O editor de vídeo que orquestra os comandos do FFmpeg para aplicar o efeito Ken Burns, fades de transição,     
  mixagem de trilha sonora e estilo da legenda.                                                                                     
  • subtitle_generator.py: O gerador de legendas que quebra o texto longo em frases dinâmicas de 4 palavras.                        
  • query_expander.py: Expande as palavras-chave para o inglês e cuida da tradução de fallbacks de busca.