import os
import subprocess
from pathlib import Path
from typing import Dict, Any, List

class VideoEditor:
    def __init__(self, ffmpeg_path: str = r"C:\ffmpeg\ffmpeg\bin\ffmpeg.exe"):
        self.ffmpeg_path = ffmpeg_path

    async def render_scene_clip(
        self, 
        media_path: str, 
        audio_path: str, 
        duration: float, 
        output_clip_path: str, 
        video_format: str = "horizontal"
    ) -> bool:
        """
        Gera um clipe de vídeo individual de uma cena unindo a imagem/vídeo de entrada
        ao áudio da narração, definindo a duração exata do clipe com base na duração do áudio.
        Aplica também o redimensionamento proporcional (16:9 ou 9:16).
        """
        # Dimensões do vídeo final
        width, height = (1920, 1080) if video_format == "horizontal" else (1080, 1920)
        
        is_image = media_path.lower().endswith((".jpg", ".jpeg", ".png"))
        
        if is_image:
            # Zoom pan sutil para imagens (Efeito Ken Burns) para aumentar dinamismo
            vf_filter = (
                f"scale={width*1.5:.0f}:{height*1.5:.0f}:force_original_aspect_ratio=increase,"
                f"crop={width*1.5:.0f}:{height*1.5:.0f},"
                f"zoompan=z='min(zoom+0.0008,1.2)':d={duration}*25:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s={width}x{height}"
            )
        else:
            # Filtros FFmpeg para ajustar escala e fazer crop centralizado (preenchendo a tela inteira)
            vf_filter = (
                f"scale={width}:{height}:force_original_aspect_ratio=increase,"
                f"crop={width}:{height}"
            )

        # Adiciona transição suave de fade (0.4s fade-in e fade-out de vídeo) e vinheta cinemática
        vf_filter += f",fade=t=in:st=0:d=0.4,fade=t=out:st={duration-0.4}:d=0.4,vignette='angle=pi/5'"

        cmd = [self.ffmpeg_path, "-y"]

        if is_image:
            # Entrada de Imagem: força a duração e lê em loop
            cmd.extend([
                "-loop", "1",
                "-i", media_path
            ])
        else:
            # Entrada de Vídeo: lê em loop caso o vídeo seja menor que o áudio da narração
            cmd.extend([
                "-stream_loop", "-1",
                "-i", media_path
            ])

        # Entrada de Áudio (Narração) com fade-in e fade-out de áudio de 0.3s
        cmd.extend([
            "-i", audio_path,
            "-map", "0:v",
            "-map", "1:a",
            "-vf", vf_filter,
            "-af", f"afade=t=in:st=0:d=0.3,afade=t=out:st={duration-0.3}:d=0.3",
            "-c:v", "libx264",
            "-tune", "stillimage" if is_image else "film",
            "-pix_fmt", "yuv420p",
            "-c:a", "aac",
            "-b:a", "192k",
            "-t", str(duration),  # Garante duração máxima exata da narração
            output_clip_path
        ])

        # Executa o comando de forma síncrona/thread-safe
        try:
            # Redireciona stdout e stderr para evitar poluir o console ou travar buffers do processo
            result = subprocess.run(
                cmd, 
                stdout=subprocess.DEVNULL, 
                stderr=subprocess.PIPE, 
                text=True, 
                check=True
            )
            return True
        except subprocess.CalledProcessError as e:
            print(f"[FFmpeg Error] Falha ao renderizar clipe da cena: {e.stderr}")
            return False

    async def concatenate_clips(self, clip_paths: List[str], output_video_path: str) -> bool:
        """
        Concatena múltiplos clipes de vídeo individuais (.mp4) em um único vídeo contínuo.
        """
        # Cria um arquivo temporário txt listando todos os arquivos
        list_file_path = Path(output_video_path).parent / "concat_list.txt"
        
        try:
            with open(list_file_path, "w", encoding="utf-8") as f:
                for path in clip_paths:
                    # O FFmpeg no Windows aceita barras normais ou invertidas duplicadas
                    clean_path = str(Path(path).resolve()).replace("\\", "/")
                    f.write(f"file '{clean_path}'\n")

            cmd = [
                self.ffmpeg_path, "-y",
                "-f", "concat",
                "-safe", "0",
                "-i", str(list_file_path),
                "-c", "copy",  # Copia streams sem re-encodar (rápido e sem perda)
                output_video_path
            ]

            subprocess.run(
                cmd, 
                stdout=subprocess.DEVNULL, 
                stderr=subprocess.PIPE, 
                text=True, 
                check=True
            )
            return True
        except subprocess.CalledProcessError as e:
            print(f"[FFmpeg Error] Falha na concatenação dos clipes: {e.stderr}")
            return False
        finally:
            if list_file_path.exists():
                os.remove(list_file_path)

    async def burn_subtitles(self, input_video_path: str, srt_path: str, output_video_path: str) -> bool:
        """
        Aplica a legenda SRT de forma fixa (hardsub) na imagem do vídeo e opcionalmente
        mistura uma música de fundo (background_music.mp3) caso esteja na raiz do projeto.
        """
        # O filtro de legendas do FFmpeg no Windows exige formatação especial do caminho do SRT.
        clean_srt_path = str(Path(srt_path).resolve()).replace("\\", "/")
        clean_srt_path = clean_srt_path.replace(":", "\\:")

        # Filtro de legendas com estilização premium (Estilo Shorts/TikTok: Amarelo bold, contorno preto espesso, centralizado na parte inferior)
        vf_filter = f"subtitles='{clean_srt_path}':force_style='Fontname=Arial Black,Fontsize=18,PrimaryColour=&H00FFFF,OutlineColour=&H000000,Outline=2.5,BorderStyle=1,Alignment=2,MarginV=25'"

        # Verifica se o arquivo de música de fundo existe
        bg_music_path = Path("background_music.mp3")
        
        cmd = [self.ffmpeg_path, "-y", "-i", input_video_path]
        
        if bg_music_path.exists():
            # Se houver música de fundo, adiciona como entrada em loop infinito
            cmd.extend(["-stream_loop", "-1", "-i", str(bg_music_path)])
            
            # Mistura os áudios: voz (100% volume) + música (8% volume para som de fundo sutil)
            filter_complex = "[0:a]volume=1.0[a1];[1:a]volume=0.08[a2];[a1][a2]amix=inputs=2:duration=first[a]"
            
            cmd.extend([
                "-filter_complex", filter_complex,
                "-map", "0:v",
                "-map", "[a]"
            ])
        else:
            # Caso contrário, apenas copia o áudio da narração original
            cmd.extend([
                "-map", "0:v",
                "-map", "0:a",
                "-c:a", "copy"
            ])

        cmd.extend([
            "-vf", vf_filter,
            "-c:v", "libx264",
            "-pix_fmt", "yuv420p",
            output_video_path
        ])

        try:
            subprocess.run(
                cmd, 
                stdout=subprocess.DEVNULL, 
                stderr=subprocess.PIPE, 
                text=True, 
                check=True
            )
            return True
        except subprocess.CalledProcessError as e:
            print(f"[FFmpeg Error] Falha ao embutir legendas/mixar música no vídeo: {e.stderr}")
            return False
