"""
Мастер первого запуска (v1.3.20) — вид «как установщик Windows».

Слева тёмная боковая панель с шагами (как в старых добрых инсталляторах),
справа содержимое шага, снизу кнопки «Назад / Далее / Готово».

Шаги:
  1. Тема      — галерея 3×3 карточек с ЖИВЫМ предпросмотром (палитра
                 применяется мгновенно ко всему окну мастера);
  2. Язык      — две большие карточки Русский/English, тексты мастера
                 переключаются на лету;
  3. Дополнительно — эмодзи-иконки, лимит кэша, хранить ли аудио-кэш
                 между запусками; примечание про источники.

Показывается РОВНО один раз: главный main() вызывает мастера, когда в
config.json нет флага setup_done. По завершении (или отказе — «Отмена»)
флаг в любом случае ставится: плеер не должен nag-ить при каждом старте.
Тесты/kiosk: MP_SETUP=0 в main() пропускает мастера целиком.

Мастер самодостаточен: НИКАКИХ импортов из main.py (main импортирует
wizard — обратный импорт дал бы цикл). Свои строки I18N, своя схема
регистрации виджетов под живую перекраску (тот же паттерн, что у плеера).
"""
import tkinter as tk

from utils import load_config, save_config, log_info, log_error
from themes import THEMES, THEME_ORDER, apply_theme, is_valid_theme, COLORS
from cache_manager import cache_manager
from icons import load_font, ui_family

# Версия в подвале мастера: подставляется вызывающей стороной (main.py знает
# свой VERSION). Константа-дефолт осталась для прямого запуска wizard.py —
# раньше она жёстко держала версию на момент релиза мастера и протухала.
WIZ_VERSION = "1.3.26"

# Шаги мастера: (ключ, RU, EN) — боковая панель
STEPS = (
    ("theme", "Тема оформления", "Appearance"),
    ("lang", "Язык интерфейса", "Language"),
    ("extra", "Дополнительно", "Extras"),
)

WIZ = {
    "ru": {
        "title": "Music Player — Первая настройка",
        "app": "Music Player",
        "subtitle": "Настройка за три шага",
        "step_of": "Шаг {} из {}",
        "back": "← Назад",
        "next": "Далее →",
        "finish": "Готово ✓",
        "cancel": "Отмена",
        "t1_head": "Выберите тему оформления",
        "t1_hint": "Клик по карточке — живой предпросмотр всего плеера.\nПотом можно сменить в любой момент: кнопка 🎨 или Ctrl+T.",
        "t2_head": "Выберите язык интерфейса",
        "t2_hint": "Язык применяется сразу ко всему плееру.\nСменить позже: флажки в правом верхнем углу.",
        "lang_ru_sub": "Продолжить на русском",
        "lang_en_sub": "Continue in English",
        "t3_head": "Последние штрихи",
        "t3_icons": "Эмодзи-иконки (выкл. — простые символы)",
        "t3_cache": "Лимит кэша (МБ):",
        "t3_keep": "Хранить аудио-кэш между запусками (быстрый повтор треков)",
        "t3_note": "Все 8 источников музыки (SoundCloud, Bandcamp, YouTube,\nDeezer, iTunes, Audius, HearThis, ccMixter) работают без\nключей. Если SoundCloud когда-нибудь попросит client_id —\nон вставляется в ⚙ настройках. Приятного прослушивания!",
    },
    "en": {
        "title": "Music Player — First-time Setup",
        "app": "Music Player",
        "subtitle": "Set up in three steps",
        "step_of": "Step {} of {}",
        "back": "← Back",
        "next": "Next →",
        "finish": "Finish ✓",
        "cancel": "Cancel",
        "t1_head": "Pick an interface theme",
        "t1_hint": "Click a card for a live preview of the whole player.\nYou can change it later anytime: 🎨 button or Ctrl+T.",
        "t2_head": "Choose interface language",
        "t2_hint": "The language applies instantly to the whole player.\nChange later: the flag buttons in the top-right corner.",
        "lang_ru_sub": "Продолжить на русском",
        "lang_en_sub": "Continue in English",
        "t3_head": "Final touches",
        "t3_icons": "Emoji icons (off — plain symbols)",
        "t3_cache": "Cache limit (MB):",
        "t3_keep": "Keep audio cache between launches (instant replays)",
        "t3_note": "All 8 music sources (SoundCloud, Bandcamp, YouTube,\nDeezer, iTunes, Audius, HearThis, ccMixter) work without\nAPI keys. If SoundCloud ever asks for a client_id — paste\nit in ⚙ settings. Enjoy the music!",
    },
}


class SetupWizard:
    """Окно первого запуска: 3 шага, живой предпросмотр темы, выбор языка."""

    def __init__(self, root, app_version=None):
        self.root = root
        self.cfg = load_config()
        self._app_version = app_version   # подпись версии в боковой панели

        # Выбор по умолчанию: из конфига (или дефолты)
        t = self.cfg.get("ui", {}).get("theme") or self.cfg.get("theme") or "dark"
        self.theme_key = t if is_valid_theme(t) else "dark"
        self.lang = self.cfg.get("lang", "ru") if self.cfg.get("lang") in ("ru", "en") else "ru"
        self.icon_mode = self.cfg.get("ui", {}).get("icon_mode", "emoji")
        if self.icon_mode not in ("emoji", "plain"):
            self.icon_mode = "emoji"
        self.cache_limit = cache_manager.limit_mb
        self.keep_audio = bool(self.cfg.get("cache", {}).get("keep_audio_on_exit", True))
        self.step = 0            # индекс текущего шага
        self.finished = False    # «Готово» vs «Отмена/крестик»
        self._theme_ui_hooks = []  # рамки карточек тем (перекраска на предпросмотре)

        apply_theme(self.theme_key)
        self._themed = []        # [(widget, {опция: роль})] — живая перекраска
        self._dereg = lambda w, **spec: self._themed.append((w, spec)) or w

        self.ui_family = ui_family(root)
        self.flag_font = load_font(root, size=26, emoji=True)

        self._build()
        self._show_step(0)
        self._update_texts()
        # Маркер для subprocess-теста первого запуска (test_wizard.py):
        # «окно мастера реально построилось»
        log_info("[WIZARD] shown (step 1/3)")

    # ------------------------------------------------------------
    # Строки
    # ------------------------------------------------------------
    def L(self, key):
        return WIZ.get(self.lang, WIZ["ru"]).get(key, key)

    # ------------------------------------------------------------
    # Каркас окна: сайдбар / контент / нижняя панель
    # ------------------------------------------------------------
    def _build(self):
        r = self.root
        r.title(self.L("title"))
        r.geometry("780x500")
        r.resizable(False, False)
        try:
            r.attributes("-topmost", True)
            r.lift()
        except Exception:
            pass
        r.configure(bg=COLORS["bg"])
        self._dereg(r, bg="bg")

        # Боковая панель «как у установщика»
        side = self._dereg(tk.Frame(r, width=210, padx=16, pady=18), bg="bg_secondary")
        side.pack(side=tk.LEFT, fill=tk.Y)
        side.pack_propagate(False)

        self.side_note = self._dereg(tk.Label(side, text="♪", bg=COLORS["bg_secondary"],
                                      fg=COLORS["accent"], font=(self.ui_family, 30, "bold")),
                                     bg="bg_secondary", fg="accent")
        self.side_note.pack(anchor="w")
        self.side_app = self._dereg(tk.Label(side, text=self.L("app"), bg=COLORS["bg_secondary"],
                                     fg=COLORS["fg"], font=(self.ui_family, 13, "bold")),
                                    bg="bg_secondary", fg="fg")
        self.side_app.pack(anchor="w")
        self.side_sub = self._dereg(tk.Label(side, text=self.L("subtitle"), bg=COLORS["bg_secondary"],
                                     fg=COLORS["fg_secondary"], font=(self.ui_family, 8)),
                                    bg="bg_secondary", fg="fg_secondary")
        self.side_sub.pack(anchor="w", pady=(0, 10))
        self._dereg(tk.Frame(side, bg=COLORS["border"], height=1), bg="border").pack(fill="x", pady=(0, 12))

        # Список шагов: ① Тема ② Язык ③ Дополнительно
        self.step_rows = []
        for i, (_key, ru, en) in enumerate(STEPS):
            row = self._dereg(tk.Frame(side, bg=COLORS["bg_secondary"]), bg="bg_secondary")
            row.pack(fill="x", pady=6)
            num = self._dereg(tk.Label(row, text=str(i + 1), width=2, bg=COLORS["bg_secondary"],
                               fg=COLORS["fg_secondary"], font=(self.ui_family, 11, "bold")),
                              bg="bg_secondary", fg="fg_secondary")
            num.pack(side=tk.LEFT, padx=(0, 8))
            lbl = self._dereg(tk.Label(row, text=ru if self.lang == "ru" else en,
                               bg=COLORS["bg_secondary"], fg=COLORS["fg_secondary"],
                               font=(self.ui_family, 10)),
                              bg="bg_secondary", fg="fg_secondary")
            lbl.pack(side=tk.LEFT)
            self.step_rows.append((num, lbl))

        self.side_ver = self._dereg(tk.Label(side, text=f"v{self._app_version or WIZ_VERSION}", bg=COLORS["bg_secondary"],
                                     fg=COLORS["fg_secondary"], font=(self.ui_family, 8)),
                                    bg="bg_secondary", fg="fg_secondary")
        self.side_ver.pack(side=tk.BOTTOM, anchor="w")

        # Нижняя панель кнопок — упаковывается ДО контента: pack отдаёт
        # expand-виджету всё оставшееся место, низ обязан занять свою полосу
        # раньше, чем контент заберёт остаток (иначе панель схлопывалась).
        bottom = self._dereg(tk.Frame(r, pady=10, padx=16), bg="bg")
        bottom.pack(side=tk.BOTTOM, fill=tk.X)
        self.step_lbl = self._dereg(tk.Label(bottom, text="", bg=COLORS["bg"],
                                    fg=COLORS["fg_secondary"], font=(self.ui_family, 9)),
                                    bg="bg", fg="fg_secondary")
        self.step_lbl.pack(side=tk.LEFT)
        self.btn_cancel = self._dereg(tk.Button(bottom, command=self._cancel, cursor="hand2",
                                     relief=tk.FLAT, padx=12, pady=4, font=(self.ui_family, 9)),
                                      bg="btn_bg", fg="fg")
        self.btn_back = self._dereg(tk.Button(bottom, command=self._back, cursor="hand2",
                                    relief=tk.FLAT, padx=12, pady=4, font=(self.ui_family, 9)),
                                    bg="btn_bg", fg="fg")
        self.btn_next = self._dereg(tk.Button(bottom, command=self._next, cursor="hand2",
                                    relief=tk.FLAT, padx=14, pady=4,
                                    font=(self.ui_family, 9, "bold")),
                                    bg="accent", fg="accent_fg")
        self.btn_cancel.pack(side=tk.RIGHT)
        self.btn_next.pack(side=tk.RIGHT, padx=(10, 0))
        self.btn_back.pack(side=tk.RIGHT, padx=(0, 8))

        # Контент шагов: все три в ОДНОЙ ячейке grid — сверху виден только
        # поднятый tkraise'ом (pack складывал их столбиком, шаг 2 показывал
        # сетку тем снизу)
        self.content = self._dereg(tk.Frame(r, padx=20, pady=16), bg="bg")
        self.content.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.content.grid_rowconfigure(0, weight=1)
        self.content.grid_columnconfigure(0, weight=1)

        self.frames = [self._build_step_theme(), self._build_step_lang(), self._build_step_extra()]
        for f in self.frames:
            f.grid(row=0, column=0, sticky="nsew")

        r.protocol("WM_DELETE_WINDOW", self._cancel)
        r.bind("<Escape>", lambda _e: self._cancel())

        self._hover(self.btn_back, "btn_bg", "btn_hover")
        self._hover(self.btn_cancel, "btn_bg", "btn_hover")
        self._hover(self.btn_next, "accent", "accent_hover")

    def _hover(self, btn, base_role, hover_role):
        btn.bind("<Enter>", lambda _e: btn.configure(bg=COLORS[hover_role]))
        btn.bind("<Leave>", lambda _e: btn.configure(bg=COLORS[base_role]))

    # ------------------------------------------------------------
    # Шаг 1: тема — карточки 3×3 с живым предпросмотром
    # ------------------------------------------------------------
    def _build_step_theme(self):
        f = self._dereg(tk.Frame(self.content), bg="bg")
        head = self._dereg(tk.Label(f, text="", bg=COLORS["bg"], fg=COLORS["fg"],
                            font=(self.ui_family, 13, "bold"), anchor="w"),
                           bg="bg", fg="fg")
        head.pack(anchor="w", pady=(0, 2))
        hint = self._dereg(tk.Label(f, text="", bg=COLORS["bg"], fg=COLORS["fg_secondary"],
                            font=(self.ui_family, 9), anchor="w", justify="left"),
                           bg="bg", fg="fg_secondary")
        hint.pack(anchor="w", pady=(0, 10))
        self._t1_head, self._t1_hint = head, hint

        grid = self._dereg(tk.Frame(f), bg="bg")
        grid.pack()
        self._theme_cards = {}
        self._theme_name_labels = {}
        for i, key in enumerate(THEME_ORDER):
            pal = THEMES[key]
            rr, cc = divmod(i, 3)
            cell = tk.Frame(grid, bg=COLORS["bg"])
            cell.grid(row=rr, column=cc, padx=6, pady=6)
            card = tk.Frame(cell, bg=pal["bg"], width=158, height=92, cursor="hand2",
                            highlightthickness=2, highlightbackground=pal["border"],
                            highlightcolor=pal["border"])
            card.pack()
            card.pack_propagate(False)
            top = tk.Frame(card, bg=pal["bg"])
            top.pack(fill="x", padx=8, pady=(7, 0))
            tk.Label(top, text="Aa ♪", bg=pal["bg"], fg=pal["fg"],
                     font=(self.ui_family, 11, "bold")).pack(side=tk.LEFT)
            badges = tk.Frame(top, bg=pal["bg"])
            badges.pack(side=tk.RIGHT)
            for color in (pal["accent_dz"], pal["accent_bc"], pal["accent_it"]):
                tk.Frame(badges, bg=color, width=14, height=8).pack(side=tk.LEFT, padx=(3, 0))
            pb = tk.Frame(card, bg=pal["progress_bg"], height=6)
            pb.pack(fill="x", padx=8, pady=(6, 0))
            pb.pack_propagate(False)
            tk.Frame(pb, bg=pal["progress_fill"], width=92, height=6).pack(side=tk.LEFT)
            nm = tk.Label(card, text=self._theme_label(key), bg=pal["bg"], fg=pal["fg_secondary"],
                          font=(self.ui_family, 8))
            nm.pack(side=tk.BOTTOM, anchor="w", padx=8, pady=(0, 5))
            self._theme_name_labels[key] = nm
            self._theme_cards[key] = card
            card.bind("<Button-1>", self._card_click(key))

        def _rings():
            for k, c in self._theme_cards.items():
                ring = COLORS["fg"] if k == self.theme_key else THEMES[k]["border"]
                c.configure(highlightbackground=ring, highlightcolor=ring)
        self._theme_ui_hooks.append(_rings)
        _rings()
        return f

    def _theme_label(self, key):
        # Названия тем дублируются строками мастера, чтобы не тянуть I18N из main
        names = {
            "ru": {"dark": "Тёмная", "black": "Чёрная (OLED)", "light": "Светлая",
                   "latte": "Латте", "ocean": "Океан", "sunset": "Синтвейв",
                   "forest": "Лес", "gta6": "GTA VI", "cyber": "Киберпанк"},
            "en": {"dark": "Dark", "black": "Black (OLED)", "light": "Light",
                   "latte": "Latte", "ocean": "Ocean", "sunset": "Synthwave",
                   "forest": "Forest", "gta6": "GTA VI", "cyber": "Cyberpunk"},
        }
        return names.get(self.lang, names["ru"]).get(key, key)

    def _card_click(self, key):
        def handler(_e):
            self.theme_key = key
            apply_theme(key)          # живой предпросмотр: весь мастер перекрашивается
            self._repaint()
            return "break"
        return handler

    # ------------------------------------------------------------
    # Шаг 2: язык — две карточки
    # ------------------------------------------------------------
    def _build_step_lang(self):
        f = self._dereg(tk.Frame(self.content), bg="bg")
        head = self._dereg(tk.Label(f, text="", bg=COLORS["bg"], fg=COLORS["fg"],
                            font=(self.ui_family, 13, "bold"), anchor="w"),
                           bg="bg", fg="fg")
        head.pack(anchor="w", pady=(0, 2))
        hint = self._dereg(tk.Label(f, text="", bg=COLORS["bg"], fg=COLORS["fg_secondary"],
                            font=(self.ui_family, 9), anchor="w", justify="left"),
                           bg="bg", fg="fg_secondary")
        hint.pack(anchor="w", pady=(0, 14))
        self._t2_head, self._t2_hint = head, hint

        row = self._dereg(tk.Frame(f), bg="bg")
        row.pack()
        self._lang_cards = {}
        for key, flag, name, sub in (
            ("ru", "🇷🇺", "Русский", "lang_ru_sub"),
            ("en", "🇺🇸", "English", "lang_en_sub"),
        ):
            card = tk.Frame(row, bg=COLORS["bg_secondary"], width=200, height=130, cursor="hand2",
                            highlightthickness=2, highlightbackground=COLORS["border"],
                            highlightcolor=COLORS["border"])
            card.pack(side=tk.LEFT, padx=(0, 14))
            card.pack_propagate(False)
            tk.Label(card, text=flag, bg=COLORS["bg_secondary"], font=self.flag_font).pack(pady=(16, 2))
            nm = tk.Label(card, text=name, bg=COLORS["bg_secondary"], fg=COLORS["fg"],
                          font=(self.ui_family, 12, "bold"))
            nm.pack()
            sb = tk.Label(card, text=self.L(sub), bg=COLORS["bg_secondary"],
                          fg=COLORS["fg_secondary"], font=(self.ui_family, 8))
            sb.pack(pady=(2, 0))
            self._lang_cards[key] = (card, nm, sb)
            card.bind("<Button-1>", self._lang_click(key))

        def _rings2():
            for k, (c, _nm, _sb) in self._lang_cards.items():
                ring = COLORS["accent"] if k == self.lang else COLORS["border"]
                c.configure(highlightbackground=ring, highlightcolor=ring)
        self._theme_ui_hooks.append(_rings2)
        _rings2()
        return f

    def _lang_click(self, key):
        def handler(_e):
            if self.lang != key:
                self.lang = key
                self._update_texts()   # все строки мастера мгновенно на новом языке
            self._repaint()
            return "break"
        return handler

    # ------------------------------------------------------------
    # Шаг 3: дополнительно
    # ------------------------------------------------------------
    def _build_step_extra(self):
        f = self._dereg(tk.Frame(self.content), bg="bg")
        self._t3_head = self._dereg(tk.Label(f, text="", bg=COLORS["bg"], fg=COLORS["fg"],
                                    font=(self.ui_family, 13, "bold"), anchor="w"),
                                    bg="bg", fg="fg")
        self._t3_head.pack(anchor="w", pady=(0, 12))

        self.var_icons = tk.BooleanVar(value=self.icon_mode == "emoji")
        self.chk_icons = self._dereg(tk.Checkbutton(f, variable=self.var_icons, anchor="w",
                                     bg=COLORS["bg"], fg=COLORS["fg"],
                                     selectcolor=COLORS["bg_tertiary"],
                                     activebackground=COLORS["bg"], activeforeground=COLORS["fg"],
                                     highlightthickness=0, font=(self.ui_family, 10)),
                                     bg="bg", fg="fg", selectcolor="bg_tertiary",
                                     activebackground="bg", activeforeground="fg")
        self.chk_icons.pack(fill="x", pady=3)

        crow = self._dereg(tk.Frame(f), bg="bg")
        crow.pack(fill="x", pady=(8, 3))
        self._t3_cache = self._dereg(tk.Label(crow, text="", bg=COLORS["bg"], fg=COLORS["fg"],
                                     font=(self.ui_family, 10)),
                                     bg="bg", fg="fg")
        self._t3_cache.pack(side=tk.LEFT, padx=(0, 8))
        self.var_cache = tk.IntVar(value=self.cache_limit)
        self.sp_cache = self._dereg(tk.Spinbox(crow, from_=50, to=5000, increment=50,
                                    textvariable=self.var_cache, width=7, relief=tk.FLAT,
                                    bg=COLORS["bg_tertiary"], fg=COLORS["fg"],
                                    buttonbackground=COLORS["bg_tertiary"],
                                    insertbackground=COLORS["fg"], font=(self.ui_family, 10)),
                                    bg="bg_tertiary", fg="fg",
                                    buttonbackground="bg_tertiary", insertbackground="fg")
        self.sp_cache.pack(side=tk.LEFT, ipady=3)

        self.var_keep = tk.BooleanVar(value=self.keep_audio)
        self.chk_keep = self._dereg(tk.Checkbutton(f, variable=self.var_keep, anchor="w",
                                    bg=COLORS["bg"], fg=COLORS["fg"],
                                    selectcolor=COLORS["bg_tertiary"],
                                    activebackground=COLORS["bg"], activeforeground=COLORS["fg"],
                                    highlightthickness=0, font=(self.ui_family, 10), justify="left"),
                                    bg="bg", fg="fg", selectcolor="bg_tertiary",
                                    activebackground="bg", activeforeground="fg")
        self.chk_keep.pack(fill="x", pady=(6, 3))

        self._t3_note = self._dereg(tk.Label(f, text="", bg=COLORS["bg"], fg=COLORS["fg_secondary"],
                                    font=(self.ui_family, 9), anchor="w", justify="left"),
                                    bg="bg", fg="fg_secondary")
        self._t3_note.pack(anchor="w", pady=(16, 0))
        return f

    # ------------------------------------------------------------
    # Навигация
    # ------------------------------------------------------------
    def _show_step(self, idx):
        self.step = max(0, min(idx, len(self.frames) - 1))
        for i, f in enumerate(self.frames):
            if i == self.step:
                f.tkraise()
        self.step_lbl.configure(text=self.L("step_of").format(self.step + 1, len(self.frames)))
        self.btn_back.configure(state=("normal" if self.step > 0 else "disabled"))
        self.btn_next.configure(text=self.L("finish") if self.step == len(self.frames) - 1
                                else self.L("next"))
        # Подсветка боковой панели: пройденные галочкой-цветом, текущий акцентом
        for i, (num, lbl) in enumerate(self.step_rows):
            if i < self.step:
                num.configure(text="✓", fg=COLORS["accent"], bg=COLORS["bg_secondary"])
                lbl.configure(fg=COLORS["fg_secondary"], bg=COLORS["bg_secondary"])
            elif i == self.step:
                num.configure(text=str(i + 1), fg=COLORS["accent_fg"], bg=COLORS["accent"])
                lbl.configure(fg=COLORS["fg"], bg=COLORS["bg_secondary"])
            else:
                num.configure(text=str(i + 1), fg=COLORS["fg_secondary"], bg=COLORS["bg_secondary"])
                lbl.configure(fg=COLORS["fg_secondary"], bg=COLORS["bg_secondary"])
        self._update_texts()

    def _back(self):
        self._show_step(self.step - 1)

    def _next(self):
        if self.step < len(self.frames) - 1:
            self._show_step(self.step + 1)
        else:
            self._finish()

    # ------------------------------------------------------------
    # Финиш / отмена
    # ------------------------------------------------------------
    def _collect(self):
        """Собирает выбор мастера в конфиг (без записи на диск)."""
        self.cfg["lang"] = self.lang
        self.cfg.setdefault("ui", {})
        self.cfg["ui"]["theme"] = self.theme_key
        self.cfg["ui"]["icon_mode"] = "emoji" if self.var_icons.get() else "plain"
        try:
            self.cfg["cache_limit_mb"] = max(50, min(5000, int(self.var_cache.get())))
        except Exception:
            self.cfg["cache_limit_mb"] = 500
        self.cfg["cache"] = {"keep_audio_on_exit": bool(self.var_keep.get())}
        return self.cfg

    def _finish(self):
        cfg = self._collect()
        cfg["setup_done"] = True
        save_config(cfg)
        cache_manager.set_limit(cfg.get("cache_limit_mb", 500))
        log_info(f"[WIZARD] Готово: theme={self.theme_key} lang={self.lang} "
                 f"icons={cfg['ui']['icon_mode']} cache={cfg.get('cache_limit_mb')}MB "
                 f"keep_audio={cfg['cache']['keep_audio_on_exit']}")
        self.finished = True
        self.root.quit()

    def _cancel(self):
        # Отказ = не nag-ить при каждом старте: setup_done ставится,
        # остальное остаётся как было (дефолты на первом старте).
        try:
            cfg = load_config()
            cfg["setup_done"] = True
            save_config(cfg)
            log_info("[WIZARD] Отменён — setup_done=True, настройки по умолчанию")
        except Exception as e:
            log_error("Wizard cancel", e)
        self.finished = False
        self.root.quit()

    # ------------------------------------------------------------
    # Живая перекраска (предпросмотр темы) и смена языка
    # ------------------------------------------------------------
    def _repaint(self):
        for w, spec in list(self._themed):
            try:
                if w.winfo_exists():
                    w.configure(**{k: COLORS[role] for k, role in spec.items()})
            except tk.TclError:
                pass
            except Exception as e:
                log_error("Wizard repaint", e)
        for hook in list(self._theme_ui_hooks):
            try:
                hook()
            except tk.TclError:
                pass
        self._update_texts()

    def _update_texts(self):
        self.root.title(self.L("title"))
        self.side_app.configure(text=self.L("app"))
        self.side_sub.configure(text=self.L("subtitle"))
        self.step_lbl.configure(text=self.L("step_of").format(self.step + 1, len(self.frames)))
        self.btn_cancel.configure(text=self.L("cancel"))
        self.btn_back.configure(text=self.L("back"))
        self.btn_next.configure(text=self.L("finish") if self.step == len(self.frames) - 1
                                else self.L("next"))
        # Шаг 1
        self._t1_head.configure(text=self.L("t1_head"))
        self._t1_hint.configure(text=self.L("t1_hint"))
        # Шаг 2
        self._t2_head.configure(text=self.L("t2_head"))
        self._t2_hint.configure(text=self.L("t2_hint"))
        # Шаг 3
        self._t3_head.configure(text=self.L("t3_head"))
        self.chk_icons.configure(text=self.L("t3_icons"))
        self._t3_cache.configure(text=self.L("t3_cache"))
        self.chk_keep.configure(text=self.L("t3_keep"))
        self._t3_note.configure(text=self.L("t3_note"))
        # Названия тем на карточках (перекрашиваются под язык)
        for key, nm in self._theme_name_labels.items():
            nm.configure(text=self._theme_label(key))
        # подписи языковых карточек
        for k, (_c, nm, sb) in self._lang_cards.items():
            nm.configure(text="Русский" if k == "ru" else "English")
            sb.configure(text=self.L("lang_ru_sub" if k == "ru" else "lang_en_sub"))
        # боковая панель: названия шагов
        for i, (_key, ru, en) in enumerate(STEPS):
            if i < len(self.step_rows):
                _num, lbl = self.step_rows[i]
                lbl.configure(text=ru if self.lang == "ru" else en)


def needs_setup(cfg):
    """True, если мастеру пора показаться (нет флага setup_done)."""
    return not bool(cfg.get("setup_done"))


def run_wizard(root, app_version=None):
    """Показать мастера в данном Tk-корне и вернуть True, если дошёл до «Готово».
    app_version: версия плеера для подписи в подвале (main.py передаёт свой VERSION;
    None — остаётся дефолт WIZ_VERSION, актуальный на момент релиза мастера)."""
    w = SetupWizard(root, app_version=app_version)
    root.mainloop()
    return w.finished
