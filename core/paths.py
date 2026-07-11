"""Rutas estándar usadas por la app: Música, Videos y almacenamiento de playlists."""
from pathlib import Path


def get_music_dir() -> Path:
    path = Path.home() / "Music"
    path.mkdir(parents=True, exist_ok=True)
    return path


def get_videos_dir() -> Path:
    path = Path.home() / "Videos"
    path.mkdir(parents=True, exist_ok=True)
    return path


def get_playlists_dir() -> Path:
    path = Path.home() / "Documents" / "Descarga Dorada" / "Playlists"
    path.mkdir(parents=True, exist_ok=True)
    return path


def safe_folder_name(name: str) -> str:
    invalid = '<>:"/\\|?*'
    cleaned = "".join(c for c in name if c not in invalid).strip()
    return cleaned or "playlist"
