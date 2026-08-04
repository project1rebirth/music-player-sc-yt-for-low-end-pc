"""
Music Player v1.3.2 (6 Engines + Metadata)
SoundCloud + Bandcamp + YouTube + Deezer + iTunes + Audius
"""
import os
import sys
import threading
import tkinter as tk
from tkinter import ttk, messagebox
from PIL import Image, ImageTk

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from utils import log_info, log_error, load_config, save_config, get_cache_size_mb
from soundcloud_api import SoundCloudAPI
from bandcamp_api import BandcampAPI
from youtube_api import YouTubeAPI
from deezer_api import DeezerAPI
from itunes_api import iTunesAPI
from audius_api import AudiusAPI
from audio_player import AudioPlayer
from metadata_api import MetadataFetcher

VERSION = "1.3.2"

COLORS = {
    "bg": "#0f0f0f", "bg_secondary": "#1a1a1a", "bg_tertiary": "#272727",
    "fg": "#f1f1f1", "fg_secondary": "#aaaaaa",
    "accent": "#ff5500", "accent_bc": "#1da0c3", "accent_yt": "#ff0000",
    "accent_dz": "#c2f950", "accent_it": "#fa57c1", "accent_au": "#7b61ff",
    "border": "#3f3f3f", "hover": "#3d3d3d", "selection": "#4d4d4d",
    "btn_bg": "#1a1a1a", "btn_hover": "#2a2a2a", "btn_active": "#3a3a3a",
}

ICONS = {
    "prev": "⏮", "rewind": "⏪", "play": "▶", "pause": "⏸",
    "stop": "⏹", "forward": "⏩", "next": "⏭", "search": "🔍", "volume": "🔊",
}


class MusicPlayer:
    def __init__(self, root):
        self.root = root
        self.root.title(f"Music Player v{VERSION} (6 Engines + Metadata)")
        self.root.geometry("900x720")
        self.root.configure(bg=COLORS["bg"])
        self.root.minsize(780, 560)
        try:
            self.root.iconbitmap(default="")
        except:
            pass

        self.config = load_config()
        self.sc_api = SoundCloudAPI()
        self.bc_api = BandcampAPI()
        self.yt_api = YouTubeAPI()
        self.dz_api = DeezerAPI()
        self.it_api = iTunesAPI()
        self.au_api = AudiusAPI()
        self.player = AudioPlayer()
        self.meta_fetcher = MetadataFetcher()

        self.current_results = []
        self.current_track_idx = -1
        self.cover_photo = None
        self._update_job = None
        self._search_after_id = None
        self.tray_icon = None

        self._init_tray()
        self._init_hotkeys()
        self._setup_styles()
        self._build_ui()
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)
        self._schedule_ui_update()

        sc_ok = "OK" if self.sc_api.client_id else "НЕТ"
        log_info(f"[INFO] Запуск плеера Версия {VERSION}")
        log_info(f"[INFO] SC:{sc_ok} BC:OK YT:OK DZ:OK iT:OK AU:OK | Meta:ON")
        self.status_label.configure(
            text=f"SC:{sc_ok} BC:OK YT:OK DZ:OK iT:OK AU:OK | Meta:ON | Кэш:{get_cache_size_mb()}MB"
        )

    def _setup_styles(self):
        style = ttk.Style()
        style.theme_use("clam")
        style.configure(".", background=COLORS["bg_secondary"], foreground=COLORS["fg"],
                       fieldbackground=COLORS["bg_tertiary"], bordercolor=COLORS["border"])
        style.configure("Custom.Treeview", background=COLORS["bg_secondary"], foreground=COLORS["fg"],
                       fieldbackground=COLORS["bg_secondary"], rowheight=32, borderwidth=0)
        style.configure("Custom.Treeview.Heading", background=COLORS["bg_tertiary"], foreground=COLORS["fg"],
                       font=("Segoe UI", 9, "bold"), borderwidth=0)
        style.map("Custom.Treeview", background=[("selected", COLORS["selection"])],
                  foreground=[("selected", COLORS["fg"])])
        style.configure("Custom.Vertical.TScrollbar", background=COLORS["bg_tertiary"],
                       troughcolor=COLORS["bg_secondary"], borderwidth=0, arrowsize=12)
        style.configure("Custom.Horizontal.TProgressbar", background=COLORS["accent"],
                       troughcolor=COLORS["bg_tertiary"], borderwidth=0, thickness=5)
        style.configure("Custom.TCombobox", fieldbackground=COLORS["bg_tertiary"],
                       background=COLORS["bg_tertiary"], foreground=COLORS["fg"], arrowcolor=COLORS["fg"])
        style.map("Custom.TCombobox", fieldbackground=[("readonly", COLORS["bg_tertiary"])],
                  selectbackground=[("readonly", COLORS["selection"])])

    def _build_ui(self):
        top = tk.Frame(self.root, bg=COLORS["bg"], padx=12, pady=10)
        top.pack(fill=tk.X)

        # === Источник аудио (6 штук) ===
        self.source_var = tk.StringVar(value="SoundCloud")
        self.source_combo = ttk.Combobox(top, textvariable=self.source_var,
                                         values=["SoundCloud", "Bandcamp", "YouTube", "Deezer", "iTunes", "Audius"],
                                         width=12, state="readonly", font=("Segoe UI", 10), style="Custom.TCombobox")
        self.source_combo.pack(side=tk.LEFT, padx=(0, 6))
        self.source_combo.bind("<<ComboboxSelected>>", self._on_source_change)

        # === Лимит ===
        tk.Label(top, text="Лимит:", bg=COLORS["bg"], fg=COLORS["fg_secondary"],
                 font=("Segoe UI", 9)).pack(side=tk.LEFT, padx=(4, 2))
        self.limit_var = tk.StringVar(value="15")
        self.limit_entry = tk.Entry(top, textvariable=self.limit_var, bg=COLORS["bg_tertiary"],
                                    fg=COLORS["fg"], insertbackground=COLORS["fg"], font=("Segoe UI", 10),
                                    relief=tk.FLAT, highlightthickness=1, highlightcolor=COLORS["accent"],
                                    highlightbackground=COLORS["border"], width=5, justify=tk.CENTER)
        self.limit_entry.pack(side=tk.LEFT, padx=(0, 8), ipady=3)
        self.limit_entry.bind("<Return>", lambda e: self.do_search())

        # === Источник метаданных ===
        tk.Label(top, text="Мета:", bg=COLORS["bg"], fg=COLORS["fg_secondary"],
                 font=("Segoe UI", 9)).pack(side=tk.LEFT, padx=(8, 2))
        self.meta_source_var = tk.StringVar(value="Авто")
        self.meta_combo = ttk.Combobox(top, textvariable=self.meta_source_var,
                                        values=["Авто", "Deezer", "iTunes", "MusicBrainz", "Выкл"], width=12,
                                        state="readonly", font=("Segoe UI", 9), style="Custom.TCombobox")
        self.meta_combo.pack(side=tk.LEFT, padx=(0, 8))
        self.meta_combo.bind("<<ComboboxSelected>>", self._on_meta_source_change)
        meta_map = {"auto": "Авто", "deezer": "Deezer", "itunes": "iTunes",
                    "musicbrainz": "MusicBrainz", "off": "Выкл"}
        saved_meta = self.config.get("metadata", {}).get("source", "auto")
        self.meta_source_var.set(meta_map.get(saved_meta, "Авто"))

        # === Поиск ===
        self.search_var = tk.StringVar()
        self.search_var.trace("w", self._on_search_change)
        self.search_entry = tk.Entry(top, textvariable=self.search_var, bg=COLORS["bg_tertiary"],
                                     fg=COLORS["fg"], insertbackground=COLORS["fg"], font=("Segoe UI", 11),
                                     relief=tk.FLAT, highlightthickness=1, highlightcolor=COLORS["accent"],
                                     highlightbackground=COLORS["border"])
        self.search_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, ipady=5)
        self.search_entry.bind("<Return>", lambda e: self.do_search())
        self.search_entry.insert(0, "Поиск...")
        self.search_entry.bind("<FocusIn>", lambda e: self._on_search_focus(True))
        self.search_entry.bind("<FocusOut>", lambda e: self._on_search_focus(False))

        self.search_btn = self._make_btn(top, ICONS["search"], self.do_search, width=3)
        self.search_btn.pack(side=tk.LEFT, padx=(8, 0))

        # === СПИСОК ТРЕКОВ ===
        list_frame = tk.Frame(self.root, bg=COLORS["bg_secondary"])
        list_frame.pack(fill=tk.BOTH, expand=True, padx=12, pady=(0, 6))

        cols = ("#", "artist", "title", "duration", "src")
        self.tree = ttk.Treeview(list_frame, columns=cols, show="headings",
                                 style="Custom.Treeview", selectmode="browse")
        self.tree.heading("#", text="#", anchor=tk.W)
        self.tree.heading("artist", text="ИСПОЛНИТЕЛЬ", anchor=tk.W)
        self.tree.heading("title", text="ТРЕК", anchor=tk.W)
        self.tree.heading("duration", text="⏱", anchor=tk.CENTER)
        self.tree.heading("src", text="📡", anchor=tk.CENTER)
        self.tree.column("#", width=35, minwidth=35, anchor=tk.W)
        self.tree.column("artist", width=180, minwidth=120, anchor=tk.W)
        self.tree.column("title", width=400, minwidth=200, anchor=tk.W)
        self.tree.column("duration", width=55, minwidth=55, anchor=tk.CENTER)
        self.tree.column("src", width=50, minwidth=50, anchor=tk.CENTER)

        sb = ttk.Scrollbar(list_frame, orient=tk.VERTICAL, command=self.tree.yview,
                           style="Custom.Vertical.TScrollbar")
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        sb.pack(side=tk.RIGHT, fill=tk.Y)

        self.tree.bind("<Double-1>", self._on_track_double_click)
        self.tree.bind("<Return>", self._on_track_double_click)

        # === ПАНЕЛЬ МЕТАДАННЫХ ===
        meta_panel = tk.Frame(self.root, bg=COLORS["bg_secondary"], padx=12, pady=6)
        meta_panel.pack(fill=tk.X, padx=12, pady=(0, 6))

        self.meta_genre_label = tk.Label(meta_panel, text="", bg=COLORS["bg_secondary"],
                                         fg=COLORS["accent_dz"], font=("Segoe UI", 9, "bold"), anchor=tk.W)
        self.meta_genre_label.pack(fill=tk.X)

        self.meta_album_label = tk.Label(meta_panel, text="", bg=COLORS["bg_secondary"],
                                         fg=COLORS["fg_secondary"], font=("Segoe UI", 9), anchor=tk.W)
        self.meta_album_label.pack(fill=tk.X)

        self.meta_bio_label = tk.Label(meta_panel, text="", bg=COLORS["bg_secondary"],
                                       fg=COLORS["fg_secondary"], font=("Segoe UI", 8),
                                       anchor=tk.W, wraplength=820, justify=tk.LEFT)
        self.meta_bio_label.pack(fill=tk.X)

        # === ПЛЕЕР ===
        ctrl = tk.Frame(self.root, bg=COLORS["bg"], padx=12, pady=10)
        ctrl.pack(fill=tk.X, side=tk.BOTTOM)

        self.cover_label = tk.Label(ctrl, bg=COLORS["bg_secondary"], width=10, height=5, relief=tk.FLAT)
        self.cover_label.pack(side=tk.LEFT, padx=(0, 12))
        self._set_default_cover()

        right = tk.Frame(ctrl, bg=COLORS["bg"])
        right.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        self.track_label = tk.Label(right, text="Ничего не воспроизводится", bg=COLORS["bg"],
                                    fg=COLORS["fg"], font=("Segoe UI", 11, "bold"), anchor=tk.W)
        self.track_label.pack(fill=tk.X)
        self.artist_label = tk.Label(right, text="—", bg=COLORS["bg"], fg=COLORS["fg_secondary"],
                                     font=("Segoe UI", 9), anchor=tk.W)
        self.artist_label.pack(fill=tk.X)

        prog = tk.Frame(right, bg=COLORS["bg"])
        prog.pack(fill=tk.X, pady=(6, 0))
        self.progress_label = tk.Label(prog, text="0:00 / 0:00", bg=COLORS["bg"], fg=COLORS["fg_secondary"],
                                       font=("Segoe UI", 8), width=12)
        self.progress_label.pack(side=tk.LEFT)
        self.progress_bar = ttk.Progressbar(prog, style="Custom.Horizontal.TProgressbar",
                                            mode="determinate", maximum=100)
        self.progress_bar.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(8, 0))

        btn_row = tk.Frame(right, bg=COLORS["bg"])
        btn_row.pack(fill=tk.X, pady=(8, 0))

        self.prev_btn = self._make_media_btn(btn_row, ICONS["prev"], self.play_prev)
        self.prev_btn.pack(side=tk.LEFT, padx=(0, 4))
        self.rewind_btn = self._make_media_btn(btn_row, ICONS["rewind"], self.seek_back)
        self.rewind_btn.pack(side=tk.LEFT, padx=4)
        self.play_btn = self._make_media_btn(btn_row, ICONS["play"], self.toggle_play, big=True)
        self.play_btn.pack(side=tk.LEFT, padx=6)
        self.forward_btn = self._make_media_btn(btn_row, ICONS["forward"], self.seek_forward)
        self.forward_btn.pack(side=tk.LEFT, padx=4)
        self.next_btn = self._make_media_btn(btn_row, ICONS["next"], self.play_next)
        self.next_btn.pack(side=tk.LEFT, padx=4)
        self.stop_btn = self._make_media_btn(btn_row, ICONS["stop"], self.stop)
        self.stop_btn.pack(side=tk.LEFT, padx=(4, 0))

        vol = tk.Frame(btn_row, bg=COLORS["bg"])
        vol.pack(side=tk.RIGHT)
        tk.Label(vol, text=ICONS["volume"], bg=COLORS["bg"], fg=COLORS["fg_secondary"],
                 font=("Segoe UI", 10)).pack(side=tk.LEFT)
        self.volume_var = tk.DoubleVar(value=self.config.get("volume", 0.7))
        self.volume_scale = tk.Scale(vol, from_=0, to=1, resolution=0.05, orient=tk.HORIZONTAL,
                                     variable=self.volume_var, bg=COLORS["bg"], fg=COLORS["fg_secondary"],
                                     highlightthickness=0, troughcolor=COLORS["bg_tertiary"],
                                     activebackground=COLORS["accent"], showvalue=False,
                                     length=90, sliderlength=14, width=14, command=self._on_volume_change)
        self.volume_scale.pack(side=tk.LEFT, padx=(6, 0))

        self.status_label = tk.Label(self.root, text="Готов", bg=COLORS["bg_secondary"],
                                     fg=COLORS["fg_secondary"], font=("Segoe UI", 8),
                                     anchor=tk.W, padx=12, pady=3)
        self.status_label.pack(fill=tk.X, side=tk.BOTTOM)

    def _make_btn(self, parent, text, cmd, width=4):
        btn = tk.Button(parent, text=text, bg=COLORS["bg_tertiary"], fg=COLORS["fg"],
                        activebackground=COLORS["hover"], activeforeground=COLORS["fg"],
                        relief=tk.FLAT, font=("Segoe UI", 10), cursor="hand2", width=width, command=cmd)
        btn.bind("<Enter>", lambda e: btn.configure(bg=COLORS["hover"]))
        btn.bind("<Leave>", lambda e: btn.configure(bg=COLORS["bg_tertiary"]))
        return btn

    def _make_media_btn(self, parent, text, cmd, big=False):
        fs = 16 if big else 13
        px = 10 if big else 8
        py = 4 if big else 3
        btn = tk.Button(parent, text=text, bg=COLORS["btn_bg"], fg=COLORS["fg"],
                        activebackground=COLORS["btn_active"], activeforeground=COLORS["fg"],
                        relief=tk.FLAT, font=("Segoe UI", fs), cursor="hand2",
                        padx=px, pady=py, command=cmd)
        btn.bind("<Enter>", lambda e, b=btn: b.configure(bg=COLORS["btn_hover"]))
        btn.bind("<Leave>", lambda e, b=btn: b.configure(bg=COLORS["btn_bg"]))
        return btn

    def _set_default_cover(self):
        try:
            img = Image.new("RGB", (80, 80), color=(30, 30, 30))
            self.cover_photo = ImageTk.PhotoImage(img)
            self.cover_label.configure(image=self.cover_photo)
        except Exception as e:
            log_error("Обложка", e)

    def _on_search_focus(self, focused):
        if focused:
            if self.search_entry.get() == "Поиск...":
                self.search_entry.delete(0, tk.END)
                self.search_entry.configure(fg=COLORS["fg"])
        else:
            if not self.search_entry.get().strip():
                self.search_entry.insert(0, "Поиск...")
                self.search_entry.configure(fg=COLORS["fg_secondary"])

    def _on_search_change(self, *args):
        if self._search_after_id:
            self.root.after_cancel(self._search_after_id)
        q = self.search_var.get().strip()
        if len(q) >= 3 and q != "Поиск...":
            self._search_after_id = self.root.after(600, self.do_search)

    def _on_source_change(self, event=None):
        src = self.source_var.get()
        cmap = {
            "SoundCloud": COLORS["accent"],
            "Bandcamp": COLORS["accent_bc"],
            "YouTube": COLORS["accent_yt"],
            "Deezer": COLORS["accent_dz"],
            "iTunes": COLORS["accent_it"],
            "Audius": COLORS["accent_au"],
        }
        self.search_entry.configure(highlightcolor=cmap.get(src, COLORS["accent"]))
        log_info(f"Источник аудио: {src}")

    def _on_meta_source_change(self, event=None):
        name = self.meta_source_var.get()
        mapping = {"Авто": "auto", "Deezer": "deezer", "iTunes": "itunes",
                   "MusicBrainz": "musicbrainz", "Выкл": "off"}
        val = mapping.get(name, "auto")
        self.config.setdefault("metadata", {})["source"] = val
        save_config(self.config)
        log_info(f"Источник метаданных: {name}")

    def _get_limit(self):
        try:
            lim = int(self.limit_var.get().strip())
            return max(1, min(100, lim))
        except:
            return 15

    def do_search(self):
        q = self.search_var.get().strip()
        if not q or q == "Поиск...":
            return
        src = self.source_var.get()
        limit = self._get_limit()
        self.status_label.configure(text=f"Поиск {src}: {q} (limit={limit})...")
        self.root.update()
        for item in self.tree.get_children():
            self.tree.delete(item)

        def thread():
            try:
                if src == "SoundCloud":
                    res = self.sc_api.search(q, limit=limit)
                elif src == "Bandcamp":
                    res = self.bc_api.search(q, limit=limit)
                elif src == "YouTube":
                    res = self.yt_api.search(q, limit=limit)
                elif src == "Deezer":
                    res = self.dz_api.search(q, limit=limit)
                elif src == "iTunes":
                    res = self.it_api.search(q, limit=limit)
                elif src == "Audius":
                    res = self.au_api.search(q, limit=limit)
                else:
                    res = []
                self.root.after(0, lambda: self._show_results(res, src))
            except Exception as e:
                log_error(f"Поиск {src} ошибка", e)
                self.root.after(0, lambda: self.status_label.configure(text=f"Ошибка поиска {src}"))
        threading.Thread(target=thread, daemon=True).start()

    def _show_results(self, results, src):
        self.current_results = results
        lbl_map = {"soundcloud": "SC", "bandcamp": "BC", "youtube": "YT",
                   "deezer": "DZ", "itunes": "iT", "audius": "AU"}
        for i, t in enumerate(results, 1):
            lbl = lbl_map.get(t.get("source", ""), "?")
            self.tree.insert("", tk.END, values=(i, t["artist"], t["title"], t["duration_str"], lbl), tags=(str(i-1),))
        self.status_label.configure(text=f"{src}: {len(results)} треков | Кэш: {get_cache_size_mb()} MB")
        log_info(f"Результаты: {len(results)} из {src}")

    def _on_track_double_click(self, event=None):
        sel = self.tree.selection()
        if not sel:
            return
        idx = int(self.tree.item(sel[0]).get("tags", ["0"])[0])
        self.play_track(idx)

    # ============================================================
    # ВОСПРОИЗВЕДЕНИЕ (6 источников)
    # ============================================================
    def play_track(self, idx):
        if idx < 0 or idx >= len(self.current_results):
            return

        self.current_track_idx = idx
        track = self.current_results[idx]
        source = track.get("source", "unknown")

        self.meta_genre_label.configure(text="")
        self.meta_album_label.configure(text="")
        self.meta_bio_label.configure(text="")

        self.player.stop()
        self.play_btn.configure(text=ICONS["play"])
        self.progress_bar.configure(value=0)
        self.progress_label.configure(text="0:00 / 0:00")
        self.status_label.configure(text=f"[{source.upper()}] Остановка...")
        self.root.update()

        if source not in ("soundcloud", "bandcamp", "youtube", "deezer", "itunes", "audius"):
            messagebox.showerror("Ошибка", f"Неизвестный источник: {source}")
            return

        self.status_label.configure(text=f"[{source.upper()}] Получение аудио...")
        self.root.update()

        file_path = None
        success = False
        try:
            # --- YouTube ---
            if source == "youtube":
                tid = str(track.get("id", "no_id"))
                file_path = os.path.join(self.player.cache_dir, f"youtube_{tid}")
                cached_file = None
                for ext in ["mp3", "webm", "m4a", "ogg", "opus"]:
                    candidate = f"{file_path}.{ext}"
                    if os.path.exists(candidate) and os.path.getsize(candidate) >= 100 * 1024:
                        cached_file = candidate
                        break
                if cached_file:
                    log_info(f"[YT] Кэш: {cached_file}")
                    file_path = cached_file
                else:
                    self.status_label.configure(text=f"[YT] Скачивание через yt-dlp...")
                    self.root.update()
                    result = self.yt_api.download_track(track["url"], file_path)
                    if result == "AGE_RESTRICTED":
                        self.status_label.configure(text="[Предупреждение] Трек 18+, выберите другой.")
                        messagebox.showwarning("18+", "Этот трек требует авторизации 18+ на YouTube.")
                        return
                    if not result:
                        self.status_label.configure(text="[YT] Ошибка: не удалось скачать")
                        messagebox.showerror("Ошибка", "Не удалось скачать трек с YouTube.")
                        return
                    file_path = result
                success = self.player.play_file(file_path, track)

            # --- Deezer / iTunes / Audius (stream URL) ---
            elif source in ("deezer", "itunes", "audius"):
                if source == "deezer":
                    stream_url = self.dz_api.get_stream_url(track["id"])
                elif source == "itunes":
                    stream_url = self.it_api.get_stream_url(track["id"])
                else:  # audius
                    stream_url = self.au_api.get_stream_url(track["id"])

                if not stream_url:
                    self.status_label.configure(text=f"[{source.upper()}] Ошибка: ссылка недоступна")
                    messagebox.showerror("Ошибка", f"Не удалось получить ссылку на трек из {source}.")
                    return
                success = self.player.play_url(stream_url, track, progress_callback=self._download_progress)

            # --- SoundCloud / Bandcamp ---
            else:
                if source == "soundcloud":
                    stream_url = self.sc_api.get_stream_url(track["id"])
                else:
                    stream_url = self.bc_api.get_stream_url(track.get("url", ""))
                if not stream_url:
                    self.status_label.configure(text=f"[{source.upper()}] Ошибка: ссылка недоступна")
                    messagebox.showerror("Ошибка", f"Не удалось получить ссылку на трек из {source}.")
                    return
                success = self.player.play_url(stream_url, track, progress_callback=self._download_progress)

            if not success:
                self.status_label.configure(text=f"[{source.upper()}] Ошибка воспроизведения")
                messagebox.showerror("Ошибка", "Не удалось воспроизвести трек.\nФайл битый или заблокирован.")
                return

            # Успех
            self.play_btn.configure(text=ICONS["pause"])
            self.track_label.configure(text=track["title"][:55])
            self.artist_label.configure(text=f"{track['artist']} • {track.get('genre', '')}")
            src_label = source[:2].upper()
            self.status_label.configure(
                text=f"[{src_label}] ▶ {track['artist']} — {track['title'][:30]}... | Кэш: {get_cache_size_mb()} MB"
            )

            # Обложка из API источника
            def cover_thread():
                try:
                    cp = None
                    if source == "soundcloud":
                        cp = self.sc_api.download_cover(track.get("artwork_url", ""))
                    elif source == "bandcamp":
                        cp = self.bc_api.download_cover(track.get("artwork_url", ""))
                    elif source == "deezer":
                        cp = self.dz_api.download_cover(track.get("artwork_url", ""))
                    elif source == "itunes":
                        cp = self.it_api.download_cover(track.get("artwork_url", ""))
                    elif source == "audius":
                        cp = self.au_api.download_cover(track.get("artwork_url", ""))
                    if cp and os.path.exists(cp):
                        img = Image.open(cp)
                        img = img.resize((80, 80), Image.LANCZOS)
                        self.cover_photo = ImageTk.PhotoImage(img)
                        self.cover_label.configure(image=self.cover_photo)
                    else:
                        self._set_default_cover()
                except Exception as e:
                    log_error("Обложка источника", e)
                    self._set_default_cover()
            threading.Thread(target=cover_thread, daemon=True).start()

            # === МЕТАДАННЫЕ (отдельный поток) ===
            def meta_thread():
                try:
                    src_meta = self.meta_source_var.get()
                    mapping = {"Авто": "auto", "Deezer": "deezer", "iTunes": "itunes",
                               "MusicBrainz": "musicbrainz", "Выкл": "off"}
                    meta_key = mapping.get(src_meta, "auto")
                    meta = self.meta_fetcher.fetch(
                        track["artist"], track["title"],
                        track.get("album"), source=meta_key
                    )
                    self.root.after(0, lambda m=meta: self._apply_metadata(m))
                except Exception as e:
                    log_error("Metadata thread", e)
            threading.Thread(target=meta_thread, daemon=True).start()

            log_info(f"[{source.upper()}] ▶ {track['artist']} - {track['title']}")

        except Exception as e:
            log_error(f"[{source.upper()}] Ошибка", e)
            self.status_label.configure(text=f"[{source.upper()}] Ошибка: {str(e)[:40]}")

    def _apply_metadata(self, meta):
        try:
            if meta.get("tags"):
                self.meta_genre_label.configure(text="Жанр: " + ", ".join(meta["tags"]))
            else:
                self.meta_genre_label.configure(text="")

            album = meta.get("album", "")
            year = meta.get("year", "")
            parts = []
            if album:
                parts.append(f"Альбом: {album}")
            if year:
                parts.append(f"Год: {year}")
            if meta.get("source_used"):
                parts.append(f"[{'+'.join(meta['source_used'])}]")
            self.meta_album_label.configure(text="  •  ".join(parts))

            bio = meta.get("bio", "")
            if bio:
                if len(bio) > 220:
                    bio = bio[:217] + "..."
                self.meta_bio_label.configure(text=bio)
            else:
                self.meta_bio_label.configure(text="")

            img_url = meta.get("album_image") or meta.get("artist_image")
            if img_url:
                def load_img():
                    try:
                        from io import BytesIO
                        req = urllib.request.Request(img_url, headers={
                            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"
                        })
                        with urllib.request.urlopen(req, timeout=10) as resp:
                            data = resp.read()
                            img = Image.open(BytesIO(data))
                            img = img.resize((80, 80), Image.LANCZOS)
                            self.cover_photo = ImageTk.PhotoImage(img)
                            self.cover_label.configure(image=self.cover_photo)
                    except Exception as e:
                        log_error("Meta cover fallback", e)
                threading.Thread(target=load_img, daemon=True).start()
        except Exception as e:
            log_error("Apply metadata", e)

    def _download_progress(self, downloaded):
        mb = downloaded / (1024 * 1024)
        src = self.current_results[self.current_track_idx].get("source", "?").upper() if self.current_results else "?"
        self.status_label.configure(text=f"[{src}] Скачано: {mb:.1f} MB...")
        self.root.update()

    def toggle_play(self):
        if not self.player.is_playing and not self.player.is_paused:
            sel = self.tree.selection()
            if sel:
                idx = int(self.tree.item(sel[0]).get("tags", ["0"])[0])
                self.play_track(idx)
            elif self.current_results:
                self.play_track(0)
            return
        self.player.pause()
        if self.player.is_paused:
            self.play_btn.configure(text=ICONS["play"])
            self.status_label.configure(text="⏸ Пауза")
        else:
            self.play_btn.configure(text=ICONS["pause"])
            track = self.player.current_track or {}
            src = track.get("source", "?")[:2].upper()
            self.status_label.configure(text=f"[{src}] ▶ {track.get('artist', '')} — {track.get('title', '')[:30]}...")

    def stop(self):
        self.player.stop()
        self.play_btn.configure(text=ICONS["play"])
        self.progress_bar.configure(value=0)
        self.progress_label.configure(text="0:00 / 0:00")
        self.meta_genre_label.configure(text="")
        self.meta_album_label.configure(text="")
        self.meta_bio_label.configure(text="")
        self.status_label.configure(text=f"Остановлено | Кэш: {get_cache_size_mb()} MB")

    def play_next(self):
        if self.current_track_idx + 1 < len(self.current_results):
            self.play_track(self.current_track_idx + 1)

    def play_prev(self):
        if self.current_track_idx > 0:
            self.play_track(self.current_track_idx - 1)

    def seek_forward(self):
        pos, dur = self.player.get_progress()
        self.player.seek(min(pos + 10, dur - 1) if dur > 0 else pos + 10)
        self.status_label.configure(text="⏩ +10 сек")
        self.root.after(1500, lambda: self._restore_status())

    def seek_back(self):
        pos, _ = self.player.get_progress()
        self.player.seek(max(0, pos - 10))
        self.status_label.configure(text="⏪ -10 сек")
        self.root.after(1500, lambda: self._restore_status())

    def _restore_status(self):
        if self.player.is_playing:
            track = self.player.current_track or {}
            src = track.get("source", "?")[:2].upper()
            self.status_label.configure(
                text=f"[{src}] ▶ {track.get('artist', '')} — {track.get('title', '')[:30]}... | Кэш: {get_cache_size_mb()} MB"
            )
        else:
            self.status_label.configure(text=f"Готов | Кэш: {get_cache_size_mb()} MB")

    def _on_volume_change(self, val):
        v = float(val)
        self.player.set_volume(v)
        self.config["volume"] = v
        save_config(self.config)

    def _schedule_ui_update(self):
        if self.player.is_playing:
            pos, dur = self.player.get_progress()
            if dur > 0:
                self.progress_bar.configure(value=(pos / dur) * 100)
            self.progress_label.configure(text=self.player.get_progress_str())
        self._update_job = self.root.after(500, self._schedule_ui_update)

    def _init_tray(self):
        try:
            import pystray
            from PIL import Image
            icon_img = Image.new("RGB", (64, 64), color=(15, 15, 15))
            menu = pystray.Menu(
                pystray.MenuItem("Показать", self._show_window),
                pystray.MenuItem("Play/Pause", self.toggle_play),
                pystray.MenuItem("Стоп", self.stop),
                pystray.MenuItem("Выход", self._exit_from_tray),
            )
            self.tray_icon = pystray.Icon("music_player", icon_img, "Music Player", menu)
        except ImportError:
            self.tray_icon = None

    def _show_window(self):
        self.root.deiconify()
        self.root.lift()

    def _exit_from_tray(self):
        if self.tray_icon:
            self.tray_icon.stop()
        self.root.quit()

    def _init_hotkeys(self):
        try:
            from pynput import keyboard
            def on_press(key):
                try:
                    if key == keyboard.Key.media_play_pause:
                        self.root.after(0, self.toggle_play)
                    elif key == keyboard.Key.media_next:
                        self.root.after(0, self.play_next)
                    elif key == keyboard.Key.media_previous:
                        self.root.after(0, self.play_prev)
                    elif key == keyboard.Key.media_stop:
                        self.root.after(0, self.stop)
                except:
                    pass
            keyboard.Listener(on_press=on_press).start()
        except ImportError:
            pass
        except Exception as e:
            log_error("Хоткеи", e)

    def on_close(self):
        log_info(f"[INFO] Закрытие плеера, очистка кэша...")
        self.status_label.configure(text="Очистка кэша перед выходом...")
        self.root.update()
        self.player.cleanup_all()
        save_config(self.config)
        self.player.cleanup()
        if self.tray_icon:
            try:
                self.tray_icon.stop()
            except:
                pass
        if self._update_job:
            self.root.after_cancel(self._update_job)
        log_info(f"[INFO] Выход. Версия {VERSION}")
        self.root.destroy()
        os._exit(0)


def main():
    root = tk.Tk()
    MusicPlayer(root)
    root.mainloop()


if __name__ == "__main__":
    main()
