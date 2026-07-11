"""Descarga Dorada — descargador de música y video con interfaz minimalista.

Uso responsable: pensada para contenido propio, de dominio público o con
licencia libre. El usuario es responsable de respetar los derechos de autor
del contenido que descargue.
"""
import shutil
import subprocess
import threading
import tkinter.filedialog as filedialog
import tkinter.messagebox as messagebox
from pathlib import Path

import customtkinter as ctk
from PIL import Image

from core import downloader, playlists
from core.paths import get_music_dir, get_videos_dir, get_playlists_dir, safe_folder_name

ASSETS_DIR = Path(__file__).resolve().parent / "assets"
ICON_ICO = ASSETS_DIR / "icon.ico"
LOGO_PNG = ASSETS_DIR / "logo_square.png"

# ---------------------------------------------------------------------------
# Tema: dorado sobre fondo oscuro, minimalista
# ---------------------------------------------------------------------------
BG_DARK = "#121212"
BG_SIDEBAR = "#171512"
BG_CARD = "#1c1a17"
GOLD = "#D4AF37"
GOLD_HOVER = "#B8952E"
GOLD_SOFT = "#8A7228"
TEXT_PRIMARY = "#F2F0EC"
TEXT_SECONDARY = "#9A9488"
BORDER = "#2A2722"

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("dark-blue")

FONT_TITLE = ("Segoe UI", 22, "bold")
FONT_SUBTITLE = ("Segoe UI", 13)
FONT_BODY = ("Segoe UI", 12)
FONT_NAV = ("Segoe UI", 13)


class DownloadPanel(ctk.CTkFrame):
    """Panel reutilizable para descargar música o video: URL + progreso + log."""

    def __init__(self, master, title, subtitle, button_text, output_dir_getter, download_fn):
        super().__init__(master, fg_color="transparent")
        self.output_dir_getter = output_dir_getter
        self.download_fn = download_fn
        self.button_text = button_text

        ctk.CTkLabel(self, text=title, font=FONT_TITLE, text_color=TEXT_PRIMARY).pack(
            anchor="w", padx=30, pady=(30, 4))
        ctk.CTkLabel(self, text=subtitle, font=FONT_SUBTITLE, text_color=TEXT_SECONDARY).pack(
            anchor="w", padx=30, pady=(0, 20))

        card = ctk.CTkFrame(self, fg_color=BG_CARD, corner_radius=12, border_width=1, border_color=BORDER)
        card.pack(fill="x", padx=30, pady=(0, 20))

        row = ctk.CTkFrame(card, fg_color="transparent")
        row.pack(fill="x", padx=20, pady=20)
        self.entry = ctk.CTkEntry(
            row, placeholder_text="Pegá el link acá...", height=40,
            fg_color=BG_DARK, border_color=BORDER, text_color=TEXT_PRIMARY,
        )
        self.entry.pack(side="left", fill="x", expand=True, padx=(0, 12))

        self.download_btn = ctk.CTkButton(
            row, text=button_text, height=40, width=160,
            fg_color=GOLD, hover_color=GOLD_HOVER, text_color="#141210",
            font=("Segoe UI", 13, "bold"), command=self.start_download,
        )
        self.download_btn.pack(side="left")

        self.progress = ctk.CTkProgressBar(card, progress_color=GOLD, fg_color=BORDER)
        self.progress.set(0)
        self.progress.pack(fill="x", padx=20, pady=(0, 8))

        self.status_label = ctk.CTkLabel(card, text="Esperando un link...", font=FONT_BODY,
                                          text_color=TEXT_SECONDARY)
        self.status_label.pack(anchor="w", padx=20, pady=(0, 20))

        ctk.CTkLabel(self, text="Actividad reciente", font=("Segoe UI", 13, "bold"),
                     text_color=TEXT_PRIMARY).pack(anchor="w", padx=30, pady=(0, 8))
        self.log_box = ctk.CTkTextbox(self, fg_color=BG_CARD, text_color=TEXT_SECONDARY,
                                       border_width=1, border_color=BORDER, height=160)
        self.log_box.pack(fill="both", expand=True, padx=30, pady=(0, 30))
        self.log_box.configure(state="disabled")

    def start_download(self):
        url = self.entry.get().strip()
        if not url:
            messagebox.showwarning("Falta el link", "Pegá un link antes de descargar.")
            return
        if not downloader.ffmpeg_available():
            messagebox.showwarning(
                "FFmpeg no encontrado",
                "Esta acción necesita FFmpeg para procesar el archivo.\n"
                "Instalalo desde la sección Ajustes y volvé a intentar.",
            )
            return

        self.download_btn.configure(state="disabled", text="Descargando...")
        self.progress.set(0)
        self.status_label.configure(text="Iniciando descarga...")
        threading.Thread(target=self._worker, args=(url,), daemon=True).start()

    def _worker(self, url):
        try:
            path = self.download_fn(url, self.output_dir_getter(), lambda d: self.after(0, self._on_progress, d))
            self.after(0, self._on_success, path)
        except Exception as exc:  # noqa: BLE001 - se muestra al usuario, no se propaga
            self.after(0, self._on_error, str(exc))

    def _on_progress(self, d: dict):
        status = d.get("status")
        if status == "downloading":
            total = d.get("total_bytes") or d.get("total_bytes_estimate")
            downloaded = d.get("downloaded_bytes", 0)
            if total:
                self.progress.set(min(downloaded / total, 1.0))
            speed = d.get("speed")
            speed_txt = f"{speed / 1024 / 1024:.2f} MB/s" if speed else "calculando velocidad..."
            self.status_label.configure(text=f"Descargando... {speed_txt}")
        elif status == "finished":
            self.progress.set(1.0)
            self.status_label.configure(text="Procesando archivo...")

    def _on_success(self, path: Path):
        self.progress.set(1.0)
        self.status_label.configure(text="¡Listo! Guardado correctamente.")
        self._log(f"✓  {path.name}")
        self.download_btn.configure(state="normal", text=self.button_text)
        self.entry.delete(0, "end")

    def _on_error(self, message: str):
        self.status_label.configure(text="Ocurrió un error.")
        self._log(f"✗  Error: {message}")
        self.download_btn.configure(state="normal", text=self.button_text)

    def _log(self, message: str):
        self.log_box.configure(state="normal")
        self.log_box.insert("end", message + "\n")
        self.log_box.configure(state="disabled")
        self.log_box.see("end")


class HomePage(ctk.CTkFrame):
    def __init__(self, master, app):
        super().__init__(master, fg_color="transparent")

        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(anchor="w", padx=30, pady=(30, 4), fill="x")
        if LOGO_PNG.exists():
            logo_img = ctk.CTkImage(Image.open(LOGO_PNG), size=(56, 56))
            ctk.CTkLabel(header, image=logo_img, text="").pack(side="left", padx=(0, 14))
        ctk.CTkLabel(header, text="Descarga Dorada", font=("Segoe UI", 30, "bold"),
                     text_color=GOLD).pack(side="left")
        ctk.CTkLabel(
            self, text="Música y video, directo a tu PC. Simple, rápido y sin vueltas.",
            font=FONT_SUBTITLE, text_color=TEXT_SECONDARY,
        ).pack(anchor="w", padx=30, pady=(0, 30))

        cards = ctk.CTkFrame(self, fg_color="transparent")
        cards.pack(fill="x", padx=30)
        cards.grid_columnconfigure((0, 1, 2), weight=1, uniform="cards")

        def make_card(col, title, desc, target):
            card = ctk.CTkFrame(cards, fg_color=BG_CARD, corner_radius=12, border_width=1, border_color=BORDER)
            card.grid(row=0, column=col, sticky="nsew", padx=8, pady=8)
            ctk.CTkLabel(card, text=title, font=("Segoe UI", 15, "bold"), text_color=GOLD).pack(
                anchor="w", padx=18, pady=(18, 6))
            ctk.CTkLabel(card, text=desc, font=FONT_BODY, text_color=TEXT_SECONDARY,
                         wraplength=200, justify="left").pack(anchor="w", padx=18, pady=(0, 14))
            ctk.CTkButton(card, text="Ir →", fg_color="transparent", border_width=1, border_color=GOLD,
                          text_color=GOLD, hover_color=BG_DARK,
                          command=lambda: app.show_page(target)).pack(anchor="w", padx=18, pady=(0, 18))

        make_card(0, "Descargar Música", "Extraé el audio de un video y guardalo como MP3 en tu carpeta Música.", "musica")
        make_card(1, "Descargar Video", "Guardá el video completo en la mejor calidad disponible, en tu carpeta Videos.", "video")
        make_card(2, "Playlists", "Armá playlists y compartilas como archivo, o importá las de la comunidad.", "playlists")

        note = ctk.CTkFrame(self, fg_color="transparent")
        note.pack(fill="x", padx=30, pady=(30, 0))
        ffmpeg_ok = downloader.ffmpeg_available()
        color = "#6FCF97" if ffmpeg_ok else "#E0B04A"
        text = "FFmpeg detectado: todo listo para descargar." if ffmpeg_ok else \
            "FFmpeg no detectado: revisá la sección Ajustes antes de descargar música o video."
        ctk.CTkLabel(note, text=f"●  {text}", font=FONT_BODY, text_color=color).pack(anchor="w")


class PlaylistsPage(ctk.CTkFrame):
    def __init__(self, master, app):
        super().__init__(master, fg_color="transparent")
        self.current_playlist = playlists.new_playlist("Mi playlist")

        ctk.CTkLabel(self, text="Playlists", font=FONT_TITLE, text_color=TEXT_PRIMARY).pack(
            anchor="w", padx=30, pady=(30, 4))
        ctk.CTkLabel(
            self, text="Creá tu playlist y compartila como archivo, o importá una de la comunidad.",
            font=FONT_SUBTITLE, text_color=TEXT_SECONDARY,
        ).pack(anchor="w", padx=30, pady=(0, 20))

        tabs = ctk.CTkTabview(
            self, fg_color=BG_CARD, segmented_button_selected_color=GOLD,
            segmented_button_selected_hover_color=GOLD_HOVER,
            segmented_button_unselected_color=BG_CARD,
            text_color=TEXT_PRIMARY, border_width=1, border_color=BORDER,
        )
        tabs.pack(fill="both", expand=True, padx=30, pady=(0, 30))
        tab_crear = tabs.add("Crear playlist")
        tab_importar = tabs.add("Importar / Comunidad")
        self._build_crear_tab(tab_crear)
        self._build_importar_tab(tab_importar)

    # -- Crear -------------------------------------------------------------
    def _build_crear_tab(self, tab):
        header = ctk.CTkFrame(tab, fg_color="transparent")
        header.pack(fill="x", padx=10, pady=10)
        ctk.CTkLabel(header, text="Nombre:", font=FONT_BODY, text_color=TEXT_SECONDARY).pack(side="left")
        self.name_entry = ctk.CTkEntry(header, fg_color=BG_DARK, border_color=BORDER, text_color=TEXT_PRIMARY)
        self.name_entry.insert(0, "Mi playlist")
        self.name_entry.pack(side="left", fill="x", expand=True, padx=10)

        add_row = ctk.CTkFrame(tab, fg_color="transparent")
        add_row.pack(fill="x", padx=10, pady=(0, 10))
        self.url_entry = ctk.CTkEntry(add_row, placeholder_text="Link de la canción...",
                                       fg_color=BG_DARK, border_color=BORDER, text_color=TEXT_PRIMARY)
        self.url_entry.pack(side="left", fill="x", expand=True, padx=(0, 10))
        ctk.CTkButton(add_row, text="+ Agregar", fg_color=GOLD, hover_color=GOLD_HOVER,
                      text_color="#141210", font=("Segoe UI", 12, "bold"),
                      command=self._add_track).pack(side="left")

        self.tracks_box = ctk.CTkScrollableFrame(tab, fg_color=BG_DARK, border_width=1, border_color=BORDER)
        self.tracks_box.pack(fill="both", expand=True, padx=10, pady=(0, 10))

        footer = ctk.CTkFrame(tab, fg_color="transparent")
        footer.pack(fill="x", padx=10, pady=(0, 10))
        ctk.CTkButton(footer, text="Guardar playlist (.json)", fg_color=GOLD, hover_color=GOLD_HOVER,
                      text_color="#141210", font=("Segoe UI", 12, "bold"),
                      command=self._save_playlist).pack(side="left")
        self.save_status = ctk.CTkLabel(footer, text="", font=FONT_BODY, text_color=TEXT_SECONDARY)
        self.save_status.pack(side="left", padx=12)

    def _add_track(self):
        url = self.url_entry.get().strip()
        if not url:
            return
        playlists.add_track(self.current_playlist, url)
        self.url_entry.delete(0, "end")
        self._refresh_tracks_ui()

    def _refresh_tracks_ui(self):
        for child in self.tracks_box.winfo_children():
            child.destroy()
        if not self.current_playlist["tracks"]:
            ctk.CTkLabel(self.tracks_box, text="Todavía no agregaste canciones.",
                         font=FONT_BODY, text_color=TEXT_SECONDARY).pack(anchor="w", padx=10, pady=10)
            return
        for i, track in enumerate(self.current_playlist["tracks"]):
            row = ctk.CTkFrame(self.tracks_box, fg_color="transparent")
            row.pack(fill="x", padx=6, pady=4)
            ctk.CTkLabel(row, text=track["title"], font=FONT_BODY, text_color=TEXT_PRIMARY,
                         anchor="w").pack(side="left", fill="x", expand=True)
            ctk.CTkButton(row, text="Quitar", width=70, fg_color="transparent", border_width=1,
                          border_color=BORDER, text_color=TEXT_SECONDARY, hover_color=BG_CARD,
                          command=lambda idx=i: self._remove_track(idx)).pack(side="right")

    def _remove_track(self, index):
        playlists.remove_track(self.current_playlist, index)
        self._refresh_tracks_ui()

    def _save_playlist(self):
        name = self.name_entry.get().strip() or "Mi playlist"
        self.current_playlist["name"] = name
        if not self.current_playlist["tracks"]:
            messagebox.showwarning("Playlist vacía", "Agregá al menos una canción antes de guardar.")
            return
        default_dir = get_playlists_dir()
        filepath = filedialog.asksaveasfilename(
            initialdir=str(default_dir),
            initialfile=f"{safe_folder_name(name)}.json",
            defaultextension=".json",
            filetypes=[("Playlist Descarga Dorada", "*.json")],
        )
        if not filepath:
            return
        playlists.save_playlist(self.current_playlist, Path(filepath))
        self.save_status.configure(text=f"Guardada en: {filepath}")

    # -- Importar ------------------------------------------------------------
    def _build_importar_tab(self, tab):
        row = ctk.CTkFrame(tab, fg_color="transparent")
        row.pack(fill="x", padx=10, pady=10)
        ctk.CTkButton(row, text="Abrir playlist (.json)", fg_color=GOLD, hover_color=GOLD_HOVER,
                      text_color="#141210", font=("Segoe UI", 12, "bold"),
                      command=self._open_playlist).pack(side="left")
        self.import_name_label = ctk.CTkLabel(row, text="Ninguna playlist cargada", font=FONT_BODY,
                                               text_color=TEXT_SECONDARY)
        self.import_name_label.pack(side="left", padx=12)

        self.import_tracks_box = ctk.CTkScrollableFrame(tab, fg_color=BG_DARK, border_width=1, border_color=BORDER)
        self.import_tracks_box.pack(fill="both", expand=True, padx=10, pady=(0, 10))

        action_row = ctk.CTkFrame(tab, fg_color="transparent")
        action_row.pack(fill="x", padx=10, pady=(0, 6))
        self.download_all_btn = ctk.CTkButton(
            action_row, text="Descargar todas (MP3)", fg_color=GOLD, hover_color=GOLD_HOVER,
            text_color="#141210", font=("Segoe UI", 12, "bold"), state="disabled",
            command=self._download_all,
        )
        self.download_all_btn.pack(side="left")

        self.import_progress = ctk.CTkProgressBar(tab, progress_color=GOLD, fg_color=BORDER)
        self.import_progress.set(0)
        self.import_progress.pack(fill="x", padx=10, pady=(6, 4))
        self.import_status = ctk.CTkLabel(tab, text="", font=FONT_BODY, text_color=TEXT_SECONDARY)
        self.import_status.pack(anchor="w", padx=10, pady=(0, 10))

        self.loaded_playlist = None

    def _open_playlist(self):
        filepath = filedialog.askopenfilename(
            initialdir=str(get_playlists_dir()),
            filetypes=[("Playlist Descarga Dorada", "*.json")],
        )
        if not filepath:
            return
        try:
            self.loaded_playlist = playlists.load_playlist(Path(filepath))
        except Exception as exc:  # noqa: BLE001
            messagebox.showerror("Playlist inválida", f"No se pudo leer el archivo:\n{exc}")
            return
        self.import_name_label.configure(text=f"«{self.loaded_playlist['name']}» "
                                               f"({len(self.loaded_playlist['tracks'])} canciones)")
        for child in self.import_tracks_box.winfo_children():
            child.destroy()
        for track in self.loaded_playlist["tracks"]:
            ctk.CTkLabel(self.import_tracks_box, text=track["title"], font=FONT_BODY,
                         text_color=TEXT_PRIMARY, anchor="w").pack(anchor="w", padx=10, pady=3)
        self.download_all_btn.configure(state="normal" if self.loaded_playlist["tracks"] else "disabled")

    def _download_all(self):
        if not self.loaded_playlist:
            return
        if not downloader.ffmpeg_available():
            messagebox.showwarning("FFmpeg no encontrado",
                                    "Instalá FFmpeg desde Ajustes antes de descargar.")
            return
        self.download_all_btn.configure(state="disabled", text="Descargando...")
        threading.Thread(target=self._download_all_worker, daemon=True).start()

    def _download_all_worker(self):
        playlist = self.loaded_playlist
        out_dir = get_music_dir() / safe_folder_name(playlist["name"])
        out_dir.mkdir(parents=True, exist_ok=True)
        total = len(playlist["tracks"])
        for i, track in enumerate(playlist["tracks"], start=1):
            self.after(0, self.import_status.configure,
                       {"text": f"Descargando {i}/{total}: {track['title']}"})
            try:
                downloader.download_audio(track["url"], out_dir)
            except Exception as exc:  # noqa: BLE001
                self.after(0, self.import_status.configure, {"text": f"Error en «{track['title']}»: {exc}"})
                continue
            self.after(0, self.import_progress.set, i / total)
        self.after(0, self._download_all_done, out_dir)

    def _download_all_done(self, out_dir: Path):
        self.download_all_btn.configure(state="normal", text="Descargar todas (MP3)")
        self.import_status.configure(text=f"Listo. Guardado en: {out_dir}")


class SettingsPage(ctk.CTkFrame):
    def __init__(self, master, app):
        super().__init__(master, fg_color="transparent")
        ctk.CTkLabel(self, text="Ajustes", font=FONT_TITLE, text_color=TEXT_PRIMARY).pack(
            anchor="w", padx=30, pady=(30, 20))

        card = ctk.CTkFrame(self, fg_color=BG_CARD, corner_radius=12, border_width=1, border_color=BORDER)
        card.pack(fill="x", padx=30, pady=(0, 20))

        self._info_row(card, "Carpeta de Música", str(get_music_dir()))
        self._info_row(card, "Carpeta de Videos", str(get_videos_dir()))
        self._info_row(card, "Carpeta de Playlists", str(get_playlists_dir()))

        ffmpeg_card = ctk.CTkFrame(self, fg_color=BG_CARD, corner_radius=12, border_width=1, border_color=BORDER)
        ffmpeg_card.pack(fill="x", padx=30, pady=(0, 20))
        ctk.CTkLabel(ffmpeg_card, text="FFmpeg", font=("Segoe UI", 14, "bold"),
                     text_color=TEXT_PRIMARY).pack(anchor="w", padx=20, pady=(18, 4))
        ctk.CTkLabel(ffmpeg_card, text="Necesario para convertir audio a MP3 y unir video con audio.",
                     font=FONT_BODY, text_color=TEXT_SECONDARY).pack(anchor="w", padx=20)

        self.ffmpeg_status_label = ctk.CTkLabel(ffmpeg_card, text="", font=FONT_BODY)
        self.ffmpeg_status_label.pack(anchor="w", padx=20, pady=(10, 6))

        btn_row = ctk.CTkFrame(ffmpeg_card, fg_color="transparent")
        btn_row.pack(fill="x", padx=20, pady=(0, 10))
        ctk.CTkButton(btn_row, text="Verificar de nuevo", fg_color="transparent", border_width=1,
                      border_color=GOLD, text_color=GOLD, hover_color=BG_DARK,
                      command=self._refresh_ffmpeg).pack(side="left", padx=(0, 10))
        self.install_btn = ctk.CTkButton(
            btn_row, text="Instalar FFmpeg automáticamente", fg_color=GOLD, hover_color=GOLD_HOVER,
            text_color="#141210", font=("Segoe UI", 12, "bold"), command=self._confirm_and_install,
        )
        self.install_btn.pack(side="left")

        self.install_log = ctk.CTkTextbox(ffmpeg_card, fg_color=BG_DARK, text_color=TEXT_SECONDARY,
                                           border_width=1, border_color=BORDER, height=90)
        self.install_log.pack(fill="x", padx=20, pady=(0, 18))
        self.install_log.configure(state="disabled")

        self._refresh_ffmpeg()

    def _confirm_and_install(self):
        if downloader.ffmpeg_available():
            self._refresh_ffmpeg()
            messagebox.showinfo("FFmpeg ya está listo", "FFmpeg ya está instalado y detectado en este equipo.")
            return
        if not shutil.which("winget"):
            messagebox.showerror(
                "winget no disponible",
                "No se encontró winget (Administrador de paquetes de Windows) en este equipo.\n"
                "Actualizá Windows o instalá 'Instalador de aplicaciones' desde la Microsoft Store, "
                "o instalá FFmpeg manualmente.",
            )
            return
        proceed = messagebox.askyesno(
            "Permiso para usar la terminal",
            "Para instalar FFmpeg, la app va a abrir una terminal en segundo plano y ejecutar:\n\n"
            "winget install -e --id Gyan.FFmpeg\n\n"
            "Esto descarga e instala FFmpeg usando el instalador oficial de paquetes de Windows. "
            "Puede pedirte confirmación de Windows (UAC). ¿Querés continuar?",
        )
        if not proceed:
            return
        self.install_btn.configure(state="disabled", text="Instalando...")
        self._install_log_clear()
        threading.Thread(target=self._install_worker, daemon=True).start()

    def _install_worker(self):
        try:
            process = subprocess.Popen(
                ["winget", "install", "-e", "--id", "Gyan.FFmpeg",
                 "--accept-package-agreements", "--accept-source-agreements"],
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
            for line in process.stdout:
                line = line.strip()
                if line:
                    self.after(0, self._install_log_write, line)
            process.wait()
            self.after(0, self._on_install_done, process.returncode)
        except Exception as exc:  # noqa: BLE001
            self.after(0, self._install_log_write, f"Error: {exc}")
            self.after(0, self._on_install_done, 1)

    def _on_install_done(self, returncode: int):
        self.install_btn.configure(state="normal", text="Instalar FFmpeg automáticamente")
        self._refresh_ffmpeg()
        if downloader.ffmpeg_available():
            self._install_log_write("Listo. FFmpeg encontrado y disponible.")
        elif returncode == 0:
            self._install_log_write(
                "winget terminó, pero FFmpeg todavía no se detecta. "
                "Puede que necesites reiniciar la app.")
        else:
            self._install_log_write(
                "winget no pudo instalar/actualizar el paquete y FFmpeg no se encontró en el equipo. "
                "Revisá el detalle arriba.")

    def _install_log_clear(self):
        self.install_log.configure(state="normal")
        self.install_log.delete("1.0", "end")
        self.install_log.configure(state="disabled")

    def _install_log_write(self, message: str):
        self.install_log.configure(state="normal")
        self.install_log.insert("end", message + "\n")
        self.install_log.configure(state="disabled")
        self.install_log.see("end")

    def _info_row(self, parent, label, value):
        row = ctk.CTkFrame(parent, fg_color="transparent")
        row.pack(fill="x", padx=20, pady=10)
        ctk.CTkLabel(row, text=label, font=("Segoe UI", 12, "bold"), text_color=TEXT_PRIMARY,
                     width=160, anchor="w").pack(side="left")
        ctk.CTkLabel(row, text=value, font=FONT_BODY, text_color=TEXT_SECONDARY, anchor="w").pack(
            side="left", fill="x", expand=True)

    def _refresh_ffmpeg(self):
        ok = downloader.ffmpeg_available()
        if ok:
            self.ffmpeg_status_label.configure(text="●  Instalado y detectado.", text_color="#6FCF97")
        else:
            self.ffmpeg_status_label.configure(text="●  No detectado.", text_color="#E0B04A")


class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("Descarga Dorada")
        self.geometry("1040x680")
        self.minsize(880, 600)
        self.configure(fg_color=BG_DARK)
        if ICON_ICO.exists():
            try:
                self.iconbitmap(str(ICON_ICO))
            except Exception:
                pass

        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        self._build_sidebar()

        self.container = ctk.CTkFrame(self, fg_color=BG_DARK)
        self.container.grid(row=0, column=1, sticky="nsew")
        self.container.grid_rowconfigure(0, weight=1)
        self.container.grid_columnconfigure(0, weight=1)

        self.pages = {}
        self._register_page("inicio", HomePage(self.container, self))
        self._register_page("musica", DownloadPanel(
            self.container, "Descargar Música", "Pegá el link de un video y guardalo como MP3.",
            "Descargar MP3", get_music_dir, downloader.download_audio,
        ))
        self._register_page("video", DownloadPanel(
            self.container, "Descargar Video", "Pegá el link de un video y guardalo en tu carpeta Videos.",
            "Descargar Video", get_videos_dir, downloader.download_video,
        ))
        self._register_page("playlists", PlaylistsPage(self.container, self))
        self._register_page("ajustes", SettingsPage(self.container, self))

        self.show_page("inicio")

    def _register_page(self, key, frame):
        frame.grid(row=0, column=0, sticky="nsew")
        self.pages[key] = frame

    def _build_sidebar(self):
        sidebar = ctk.CTkFrame(self, fg_color=BG_SIDEBAR, width=220, corner_radius=0)
        sidebar.grid(row=0, column=0, sticky="nsw")
        sidebar.grid_propagate(False)

        brand = ctk.CTkFrame(sidebar, fg_color="transparent")
        brand.pack(anchor="w", padx=24, pady=(28, 30), fill="x")
        if LOGO_PNG.exists():
            sidebar_logo = ctk.CTkImage(Image.open(LOGO_PNG), size=(34, 34))
            ctk.CTkLabel(brand, image=sidebar_logo, text="").pack(side="left", padx=(0, 10))
        text_col = ctk.CTkFrame(brand, fg_color="transparent")
        text_col.pack(side="left")
        ctk.CTkLabel(text_col, text="Descarga", font=("Segoe UI", 16, "bold"), text_color=GOLD).pack(anchor="w")
        ctk.CTkLabel(text_col, text="Dorada", font=("Segoe UI", 16, "bold"), text_color=TEXT_PRIMARY).pack(anchor="w")

        self.nav_buttons = {}
        items = [
            ("inicio", "Inicio"),
            ("musica", "Descargar Música"),
            ("video", "Descargar Video"),
            ("playlists", "Playlists"),
            ("ajustes", "Ajustes"),
        ]
        for key, label in items:
            btn = ctk.CTkButton(
                sidebar, text=label, anchor="w", font=FONT_NAV, height=42,
                fg_color="transparent", hover_color=BG_CARD, text_color=TEXT_SECONDARY,
                command=lambda k=key: self.show_page(k),
            )
            btn.pack(fill="x", padx=12, pady=2)
            self.nav_buttons[key] = btn

    def show_page(self, key):
        for k, btn in self.nav_buttons.items():
            if k == key:
                btn.configure(text_color=GOLD, fg_color=BG_CARD)
            else:
                btn.configure(text_color=TEXT_SECONDARY, fg_color="transparent")
        self.pages[key].tkraise()


if __name__ == "__main__":
    App().mainloop()
