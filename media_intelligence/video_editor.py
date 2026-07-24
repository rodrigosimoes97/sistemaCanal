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
        
        # Filtros FFmpeg para ajustar escala e fazer crop centralizado (preenchendo a tela inteira)
        # O filtro abaixo redimensiona preservando proporções e depois corta o excesso.
        vf_filter = (
            f"scale={width}:{height}:force_original_aspect_ratio=increase,"
            f"crop={width}:{height}"
        )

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

        # Entrada de Áudio (Narração)
        cmd.extend([
            "-i", audio_path,
            "-vf", vf_filter,
            "-c:v", "libx264",
            "-tune", "stillimage" if is_image else "film",
            "-pix_fmt", "yuv420p",
            "-c:a", "aac",
            "-b:a", "192k",
            "-shortest",  # Corta a renderização na menor duração das pistas (que será definida pela narração)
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
        Aplica a legenda SRT de forma fixa (hardsub) na imagem do vídeo.
        """
        # O filtro de legendas do FFmpeg no Windows exige formatação especial do caminho do SRT.
        # Ex: "subtitles='C\\:/caminho/com/barras/invertidas/legenda.srt'"
        clean_srt_path = str(Path(srt_path).resolve()).replace("\\", "/")
        # Escapa os dois pontos do drive do Windows para compatibilidade com o parser de filtros do FFmpeg
        clean_srt_path = clean_srt_path.replace(":", "\\:")

        # Filtro de legendas
        vf_filter = f"subtitles='{clean_srt_path}'"

        cmd = [
            self.ffmpeg_path, "-y",
            "-i", input_video_path,
            "-vf", vf_filter,
            "-c:v", "libx264",
            "-pix_fmt", "yuv420p",
            "-c:a", "copy",  # Mantém o áudio intocado
            output_video_path
        ]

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
            print(f"[FFmpeg Error] Falha ao embutir legendas no vídeo: {e.stderr}")
            return False
