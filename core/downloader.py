"""Motor de descarga basado en yt-dlp.

Nota de uso responsable: esta app está pensada para descargar contenido propio,
de dominio público o con licencia libre. Descargar contenido con derechos de
autor de plataformas de streaming sin permiso puede infringir sus términos de
servicio; el usuario es responsable de qué descarga.
"""
import shutil
from pathlib import Path
from typing import Callable, Optional

import yt_dlp

ProgressCallback = Callable[[dict], None]


def _winget_ffmpeg_fallback() -> Optional[Path]:
    """Busca ffmpeg dentro de la carpeta de paquetes de winget.

    winget instala Gyan.FFmpeg ahí sin agregarlo al PATH del proceso actual
    (los cambios de PATH via registro no llegan a procesos ya abiertos), así
    que shutil.which no alcanza para detectarlo justo después de instalarlo.
    """
    packages_dir = Path.home() / "AppData" / "Local" / "Microsoft" / "WinGet" / "Packages"
    if not packages_dir.exists():
        return None
    matches = sorted(packages_dir.glob("Gyan.FFmpeg*/**/ffmpeg.exe"))
    return matches[0] if matches else None


def find_ffmpeg() -> Optional[Path]:
    """Ubica el ejecutable de ffmpeg: primero en el PATH, si no en winget."""
    which = shutil.which("ffmpeg")
    if which:
        return Path(which)
    return _winget_ffmpeg_fallback()


def ffmpeg_available() -> bool:
    return find_ffmpeg() is not None


def _hook_wrapper(progress_callback: Optional[ProgressCallback]):
    def hook(d: dict):
        if progress_callback:
            progress_callback(d)
    return hook


def _ffmpeg_opts() -> dict:
    ffmpeg_path = find_ffmpeg()
    return {"ffmpeg_location": str(ffmpeg_path)} if ffmpeg_path else {}


def download_audio(url: str, output_dir: Path, progress_callback: Optional[ProgressCallback] = None) -> Path:
    """Descarga y extrae el audio de una URL como MP3."""
    ydl_opts = {
        "format": "bestaudio/best",
        "outtmpl": str(output_dir / "%(title)s.%(ext)s"),
        "noplaylist": True,
        "postprocessors": [{
            "key": "FFmpegExtractAudio",
            "preferredcodec": "mp3",
            "preferredquality": "192",
        }],
        "progress_hooks": [_hook_wrapper(progress_callback)],
        "quiet": True,
        "no_warnings": True,
        **_ffmpeg_opts(),
    }
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(url, download=True)
        base = Path(ydl.prepare_filename(info))
        return base.with_suffix(".mp3")


def download_video(url: str, output_dir: Path, progress_callback: Optional[ProgressCallback] = None) -> Path:
    """Descarga un video en la mejor calidad disponible, en MP4."""
    ydl_opts = {
        "format": "bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best",
        "outtmpl": str(output_dir / "%(title)s.%(ext)s"),
        "noplaylist": True,
        "merge_output_format": "mp4",
        "progress_hooks": [_hook_wrapper(progress_callback)],
        "quiet": True,
        "no_warnings": True,
        **_ffmpeg_opts(),
    }
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(url, download=True)
        return Path(ydl.prepare_filename(info))


def fetch_title(url: str) -> str:
    """Obtiene el título de un video sin descargarlo, para previsualizar en playlists."""
    ydl_opts = {"quiet": True, "no_warnings": True, "skip_download": True, "noplaylist": True}
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(url, download=False)
        return info.get("title", url)
