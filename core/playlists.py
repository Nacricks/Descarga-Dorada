"""Playlists comunitarias: se comparten como archivos .json que cualquiera
puede importar en su propia app, sin necesidad de un servidor central."""
import json
from pathlib import Path
from typing import Optional


def new_playlist(name: str) -> dict:
    return {"name": name, "tracks": []}


def add_track(playlist: dict, url: str, title: Optional[str] = None) -> None:
    playlist["tracks"].append({"url": url, "title": title or url})


def remove_track(playlist: dict, index: int) -> None:
    if 0 <= index < len(playlist["tracks"]):
        playlist["tracks"].pop(index)


def save_playlist(playlist: dict, filepath: Path) -> None:
    filepath.write_text(json.dumps(playlist, ensure_ascii=False, indent=2), encoding="utf-8")


def load_playlist(filepath: Path) -> dict:
    data = json.loads(Path(filepath).read_text(encoding="utf-8"))
    if "name" not in data or "tracks" not in data:
        raise ValueError("Archivo de playlist inválido")
    return data


def list_saved_playlists(playlists_dir: Path) -> list[Path]:
    return sorted(playlists_dir.glob("*.json"))
