"""
Тесты ЛЕНТЫ РЕКОМЕНДАЦИЙ (v1.3.21).

Часть A (без GUI): сборщик RecommendationsFeed на фейковых API —
тренды+андиграунд, персонализация по семенам (SC related / поиск), дедуп,
исключения (избранное не попадает в ленту), TTL-кэш (перевкладка не ходит
в сеть), refresh() мимо кэша, частичные падения источников, капа лимита,
парсинг ответа Audius trending (жанр/период/поля трека).

Часть B (под Xvfb, полный LRed): четвёртая вкладка «✨ Рекомендации» (индекс 2,
ленивая загрузка при первом открытии, строки со столбцом «Почему»,
двойной клик = очередь из ленты, ПКМ-меню -> в избранное, смена темы
перекрашивает rec_tree, смена языка переписывает строки/фильтры,
смена жанра = пересборка с этим жанром, config.feed переживает перезапуск.

Запуск: DISPLAY=:99 SDL_AUDIODRIVER=dummy python3 scripts/test_recommendations.py
"""
import json
import os
import shutil
import sys
import tempfile
import time

MUSIC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "music_player")
sys.path.insert(0, MUSIC)
os.chdir(MUSIC)
os.environ["SDL_AUDIODRIVER"] = "dummy"

import tkinter as tk
import main as M
from recommendations import RecommendationsFeed, FEED_TTL_SEC, MAX_SEEDS
from audius_api import AudiusAPI

PASS, FAIL = [], []


def check(name, cond, extra=""):
    (PASS if cond else FAIL).append(name)
    print(("PASS " if cond else "FAIL ") + name + (f" | {extra}" if extra and not cond else ""))


def trk(i, src="audius", artist=None, title=None, genre=""):
    return {"id": f"{src}{i}", "source": src, "title": title or f"Track {i}",
            "artist": artist or f"A{i}", "duration": 120000, "duration_str": "2:00",
            "artwork_url": "", "genre": genre}


class FakeAU:
    """Счётчик вызовов + управляемые ответы."""
    def __init__(self, n_trend=6, n_ug=2, fail_trend=False):
        self.n_trend = n_trend
        self.n_ug = n_ug
        self.fail_trend = fail_trend
        self.calls = []          # (метод, жанр, период)

    def trending(self, genre=None, time_range="week", limit=20):
        self.calls.append(("trending", genre, time_range))
        if self.fail_trend:
            raise RuntimeError("datacenter block")
        return [trk(i, genre=genre or "") for i in range(min(limit, self.n_trend))]

    def underground(self, limit=10):
        self.calls.append(("underground", None, None))
        return [trk(100 + i) for i in range(min(limit, self.n_ug))]

    def search(self, q, limit=20):
        self.calls.append(("search", q, None))
        return [trk(200 + i, artist=q) for i in range(2)]


class FakeSC:
    client_id = "test-cid"

    def __init__(self):
        self.related_calls = []

    def get_related(self, track_id, limit=5):
        self.related_calls.append(track_id)
        return [trk(300 + i, src="soundcloud") for i in range(2)]


class FakeHH:
    def search(self, q, limit=20):
        return [trk(400 + i, src="hearthis") for i in range(2)]


# ============================================================
# Часть A: сборщик ленты
# ============================================================
print("--- Часть A: RecommendationsFeed ---")

au = FakeAU()
feed = RecommendationsFeed(au_api=au)
tracks = feed.get_feed(limit=32)
check("лента: тренды + андиграунд", len(tracks) == 8, len(tracks))
check("лента: у всех пунктов есть reason", all("reason" in t for t in tracks))
check("лента: тренды идут первыми", tracks[0]["reason"][0] == "trend")
check("лента: андиграунд в хвосте", tracks[-1]["reason"][0] == "underground")
check("лента: жанр передан в API", au.calls[0] == ("trending", None, "week"), au.calls[0])

# Дедуп: трек 0 в трендах и в андиграунде — второй экземпляр отброшен
class DupAU(FakeAU):
    def underground(self, limit=10):
        return [trk(0), trk(1)]  # пересекается с трендами
dup = RecommendationsFeed(au_api=DupAU(n_trend=3))
dup_tracks = dup.get_feed()
check("дедуп: дубль из андиграунда отброшен",
      len(dup_tracks) == 3 and len({(t["source"], t["id"]) for t in dup_tracks}) == 3)

# Исключения: избранное не попадает в ленту
ex = {("audius", "au0"), ("audius", "au1")}
t2 = RecommendationsFeed(au_api=FakeAU(n_trend=4)).get_feed(exclude=ex)
ids = {t["id"] for t in t2}
check("исключение: семена/избранное не в ленте", "au0" not in ids and "au1" not in ids)

# Персонализация: семя Audius -> поиск, причина similar с меткой семени
au3 = FakeAU()
f3 = RecommendationsFeed(au_api=au3)
seed = trk(900, artist="Fav Artist", title="My Song")
t3 = f3.refresh(seeds=[seed], exclude={("audius", "au900")})
check("персонализация: похожее первее трендов", t3[0]["reason"][0] == "similar", t3[0]["reason"])
check("персонализация: в причине метка семени",
      "Fav Artist — My Song" in t3[0]["reason"][1], t3[0]["reason"])
check("персонализация: семя само не в ленте",
      not any(t["id"] == "au900" for t in t3))
check("персонализация: поиск ходил по артисту",
      ("search", "Fav Artist") in [(c[0], c[1]) for c in au3.calls], au3.calls)

# SC related: семя SoundCloud -> related-эндпоинт
sc = FakeSC()
f4 = RecommendationsFeed(au_api=FakeAU(), sc_api=sc)
sc_seed = {"id": "sc123", "source": "soundcloud", "title": "SC Song",
           "artist": "SC Artist", "genre": ""}
t4 = f4.get_feed(seeds=[sc_seed])
check("SC related: похожие из related", sc.related_calls == ["sc123"], sc.related_calls)
check("SC related: причина similar",
      t4[0]["reason"][0] == "similar" and t4[0]["source"] == "soundcloud", t4[0]["reason"])

# Частичное падение: тренды упали — андиграунд спасает ленту
f5 = RecommendationsFeed(au_api=FakeAU(fail_trend=True))
t5 = f5.get_feed()
check("деградация: тренды упали, андиграунд жив", len(t5) == 2 and
      all(t["reason"][0] == "underground" for t in t5))

# Кривые треки отбрасываются
class JunkAU(FakeAU):
    def trending(self, genre=None, time_range="week", limit=20):
        return [{"no_id": 1}, {"id": "x"}, trk(7)]
junk = RecommendationsFeed(au_api=JunkAU()).get_feed()
check("мусор: треки без id/источника отброшены",
      len(junk) == 3 and "x" not in [t["id"] for t in junk],
      [t.get("id") for t in junk])

# TTL-кэш: второй get_feed без сети
au6 = FakeAU()
f6 = RecommendationsFeed(au_api=au6)
f6.get_feed()
n_before = len(au6.calls)
f6.get_feed()
check("TTL-кэш: перевкладка без сети", len(au6.calls) == n_before, f"{n_before}->{len(au6.calls)}")

# Другой жанр = другой ключ кэша (сеть ходит)
f6.get_feed(genre="Techno")
check("TTL-кэш: другой жанр -> новая сборка", len(au6.calls) > n_before)
check("TTL-кэш: жанр передан в trending",
      any(c[0] == "trending" and c[1] == "Techno" for c in au6.calls))

# refresh() игнорирует кэш
n_before = len(au6.calls)
f6.refresh()
check("refresh: пересборка мимо кэша", len(au6.calls) > n_before)

# clear_cache
f6.clear_cache()
f6.get_feed()
check("clear_cache: сброс дал сборку", len(au6.calls) > n_before + 1)

# Лимит
lim = RecommendationsFeed(au_api=FakeAU(n_trend=20, n_ug=8)).get_feed(limit=5)
check("лимит: капа", len(lim) == 5, len(lim))

# MAX_SEEDS: 7 семян -> взято MAX_SEEDS (v1.3.22: 4 — 2 избранных + 2 истории)
check("MAX_SEEDS: поднят до 4", MAX_SEEDS == 4, str(MAX_SEEDS))
au7 = FakeAU()
f7 = RecommendationsFeed(au_api=au7)
seeds = [trk(1000 + i, artist=f"X{i}") for i in range(7)]
f7.get_feed(seeds=seeds)
n_search = len([c for c in au7.calls if c[0] == "search"])
check("MAX_SEEDS: не больше 4 семян", n_search == MAX_SEEDS, n_search)

# История как семена: v1.3.22 передаёт прослушанные треки наравне с избранными,
# а всё услышанное приходит в exclude — лента не повторяет историю.
au_hist = FakeAU()
fh = RecommendationsFeed(au_api=au_hist)
hist = [trk(2000 + i, artist="Hist Artist", genre="Techno") for i in range(2)]
feed_hist = fh.get_feed(seeds=[hist[0], hist[1]], exclude={("audius", f"au{2000 + i}") for i in range(2)})
ids = [(t["source"], str(t["id"])) for t in feed_hist]
check("история: услышанные треки исключены из ленты",
      ("audius", "au2000") not in ids and ("audius", "au2001") not in ids, str(ids[:6]))
check("история: персонализация по истории работает",
      any("Hist Artist" in str(c[1]) for c in au_hist.calls if c[0] == "search"),
      str(au_hist.calls)[:120])

# Парсинг Audius trending (мок _request): параметры и поля трека
class MockReq(AudiusAPI):
    def __init__(self):
        self.saved = None

    def _request(self, path, params=None):
        self.saved = (path, dict(params or {}))
        return {"data": [{
            "id": "aa1", "title": "Song", "duration": 200,
            "genre": "Techno", "release_date": "2024-05-01",
            "user": {"name": "Producer"},
            "artwork": {"480x480": "http://art/480", "150x150": "http://art/150"},
        }]}

m = MockReq.__new__(MockReq)
m.saved = None
raw = m._request("/v1/tracks/trending", {"time": "month"})
parsed = [AudiusAPI._track_from_audius(x) for x in raw["data"]]
p = parsed[0]
check("Audius trending: парсинг полей",
      p["id"] == "aa1" and p["title"] == "Song" and p["artist"] == "Producer" and
      p["genre"] == "Techno" and p["year"] == "2024" and
      p["duration"] == 200000 and p["duration_str"] == "3:20" and
      p["artwork_url"] == "http://art/480" and p["source"] == "audius")
check("Audius trending: _fmt статический",
      AudiusAPI._fmt(61) == "1:01")

# Часть A итог
print(f"--- Часть A: {len([x for x in PASS])} OK, {len(FAIL)} FAIL ---")

# ============================================================
# Часть B: UI под Xvfb (полный LRed)
# ============================================================
print("--- Часть B: UI ленты ---")

CONFIG = os.path.join(MUSIC, "config.json")
FAV = os.path.join(MUSIC, "favorites.json")
FAV_BAK = FAV + ".bak"
HIST = os.path.join(MUSIC, "history.json")   # v1.3.22: история стала семенами ленты
cfg_bak = open(CONFIG, "rb").read() if os.path.exists(CONFIG) else None
fav_bak = open(FAV, "rb").read() if os.path.exists(FAV) else None
hist_bak = open(HIST, "rb").read() if os.path.exists(HIST) else None
sandbox_cfg = os.path.join(tempfile.mkdtemp(), "config.json")
with open(sandbox_cfg, "w", encoding="utf-8") as f:
    json.dump({"lang": "ru", "ui": {"theme": "dark", "icon_mode": "emoji"},
               "setup_done": True, "cache_limit_mb": 500,
               "soundcloud": {"client_id": "test-cid"}}, f)
# подменяем путь конфига: utils.load_config читает фиксированный путь,
# поэтому пишем прямо в него, бэкап восстановит после теста
with open(CONFIG, "w", encoding="utf-8") as f:
    json.dump({"lang": "ru", "ui": {"theme": "dark", "icon_mode": "emoji"},
               "setup_done": True, "cache_limit_mb": 500,
               "soundcloud": {"client_id": "test-cid"}}, f)
# Чистые избранное/история: с v1.3.22 история попадает в семена ленты,
# накопленный мусор менял размер фида и ломал проверки
with open(FAV, "w", encoding="utf-8") as f:
    f.write("[]")
with open(HIST, "w", encoding="utf-8") as f:
    f.write("[]")
if os.path.exists(FAV_BAK):
    os.remove(FAV_BAK)

root = tk.Tk()
root.geometry("960x820+20+20")
mp = M.LRed(root)


def pump(sec=0.4):
    end = time.time() + sec
    while time.time() < end:
        root.update()
        time.sleep(0.02)


# Подменяем сборщик ленты на фейковый (без сети)
fake_feed = RecommendationsFeed(au_api=FakeAU(n_trend=6, n_ug=2), sc_api=FakeSC())
mp.rec_feed = fake_feed
mp._feed_loaded = False
mp._feed_seq = 0
mp._feed_refreshing = False
pump()

check("вкладок 4 (v1.3.28 добавил Плейлисты)", mp.notebook.index("end") == 4,
      mp.notebook.index("end"))
check("вкладка 3 подписана Рекомендации",
      mp.notebook.tab(2, "text") == mp.t("rec_tab"), mp.notebook.tab(2, "text"))
check("вкладка 4 подписана Плейлисты",
      mp.notebook.tab(3, "text") == mp.t("pl_tab"), mp.notebook.tab(3, "text"))
check("кнопка обновить есть", getattr(mp, "rec_refresh_btn", None) is not None)
check("комбобокс жанра: все жанры + 21",
      len(mp.rec_genre_box.cget("values")) == 22,
      len(mp.rec_genre_box.cget("values")))
check("комбобокс периода: 3 значения",
      len(mp.rec_time_box.cget("values")) == 3)

# Ленивая загрузка: открыли вкладку -> фоновая сборка -> строки
mp.notebook.select(2)
mp._on_tab_changed()
pump(0.8)  # ждём фоновый поток + _ui очередь

check("ленивая загрузка: лента собрана", mp._feed_loaded)
check("ленивая загрузка: строки в дереве",
      len(mp.rec_tree.get_children()) == 8, len(mp.rec_tree.get_children()))
check("столбец «Почему»: заполнен",
      bool(mp.rec_tree.set(mp.rec_tree.get_children()[0], "reason")), "")
first_reason = mp.rec_tree.set(mp.rec_tree.get_children()[0], "reason")
check("столбец «Почему»: текст тренда",
      first_reason == mp.t("rec_reason_trend"), first_reason)
check("счётчик ленты", "8" in mp.rec_count_label.cget("text"), mp.rec_count_label.cget("text"))
check("статус-бар: счётчик ленты", "✨:8" in mp.status_label.cget("text"),
      mp.status_label.cget("text"))
n_calls = len(fake_feed.au_api.calls)
mp.notebook.select(0)
pump(0.2)
mp.notebook.select(2)
mp._on_tab_changed()
pump(0.3)
check("повторное открытие: без сети (TTL)", len(fake_feed.au_api.calls) == n_calls)

# Двойной клик = очередь из ленты
played = []
orig_play = mp.play_track
mp.play_track = lambda idx: played.append(idx)
child = mp.rec_tree.get_children()[1]
mp.rec_tree.selection_set(child)
mp._on_feed_double_click()
pump(0.2)
check("двойной клик: play_track вызван с индексом", played == [1], played)
check("двойной клик: лента стала очередью",
      len(mp.current_results) == 8 and mp.current_results[1]["id"] == mp._feed_results[1]["id"])
mp.play_track = orig_play

# Подсветка играющего трека в rec_tree
mp.player.is_playing = True
mp.current_track_idx = 1
mp._highlight_playing()
tags = mp.rec_tree.item(child, "tags")
check("подсветка: играющий пункт помечен в ленте", "playing" in tags, tags)
mp.player.is_playing = False
mp._highlight_playing()

# В избранное из ленты (через хендлер контекстного меню)
fav_before = len(mp.fav_mgr.get_all())
mp.rec_tree.selection_set(mp.rec_tree.get_children()[0])
mp._add_feed_to_fav()
pump(0.2)
check("в избранное из ленты: добавлено", len(mp.fav_mgr.get_all()) == fav_before + 1)
check("в избранное из ленты: статус", mp.t("fav_added")[:9] in mp.status_label.cget("text"),
      mp.status_label.cget("text"))

# О треке из ленты: окно открывается без ошибки
mp.rec_tree.selection_set(mp.rec_tree.get_children()[0])
try:
    mp._show_info_from_feed()
    ok_info = True
except Exception as e:
    ok_info = False
check("О треке из ленты: без исключения", ok_info)

# Смена жанра = пересборка с жанром (manual)
fake_feed.clear_cache()
mp.rec_genre_var.set(mp._genre_label("Techno"))
mp._on_feed_filter_change()
pump(0.8)
genre_calls = [c for c in fake_feed.au_api.calls if c[0] == "trending" and c[1] == "Techno"]
check("смена жанра: пересборка с Techno", len(genre_calls) >= 1, fake_feed.au_api.calls[-4:])
check("смена жанра: config.feed записан",
      mp.config.get("feed", {}).get("genre") == "Techno", mp.config.get("feed"))
check("смена периода: allTime парсится",
      mp._time_value(mp._time_label("allTime")) == "allTime")

# Тема: перекраска rec_tree без ошибок + зебра живая
before_bg = mp.rec_tree.tag_configure("even", "background")
try:
    mp._set_theme("cyber")
    ok_theme = True
except Exception as e:
    ok_theme = False
    print("theme err:", e)
check("тема: перекраска без исключений", ok_theme)
check("тема: зебра rec_tree перекрасилась",
      mp.rec_tree.tag_configure("even", "background") not in ("", None) and
      mp.rec_tree.tag_configure("even", "background") != before_bg,
      mp.rec_tree.tag_configure("even", "background"))
mp._set_theme("dark")

# Язык: en переписывает вкладку/фильтры/строки
mp._set_lang("en")
pump(0.3)
check("язык en: вкладка For You",
      mp.notebook.tab(2, "text") == mp.t("rec_tab") == "✨ For You",
      mp.notebook.tab(2, "text"))
check("язык en: жанры в en-значениях Audius",
      "Electronic" in mp.rec_genre_box.cget("values"), mp.rec_genre_box.cget("values"))
en_reason = mp.rec_tree.set(mp.rec_tree.get_children()[0], "reason")
check("язык en: строки «Почему» переписаны",
      en_reason == M.I18N["en"]["rec_reason_similar"].replace("{}", "") + "Fav Artist — My Song"
      or en_reason.startswith("Similar to:"), en_reason)
check("язык en: заголовок столбца",
      mp.rec_tree.heading("reason", "text") == "WHY IN FEED")
mp._set_lang("ru")
pump(0.3)
check("язык ru: вкладка вернулась",
      mp.notebook.tab(2, "text") == "✨ Рекомендации", mp.notebook.tab(2, "text"))
ru_reason = mp.rec_tree.set(mp.rec_tree.get_children()[0], "reason")
check("язык ru: строки переписаны обратно",
      ru_reason.startswith("Похоже на:"), ru_reason)

# Пустая лента: сообщение
mp._feed_done([], mp._feed_seq)
pump(0.2)
check("пустая лента: сообщение в счётчике",
      mp.rec_count_label.cget("text") == mp.t("rec_empty"), mp.rec_count_label.cget("text"))
check("пустая лента: строки очищены", len(mp.rec_tree.get_children()) == 0)

# Устаревшее поколение отбрасывается
mp._feed_seq += 1
mp._feed_done([trk(1)], mp._feed_seq - 1)
check("поколение: устаревший ответ отброшен", len(mp.rec_tree.get_children()) == 0)

root.destroy()

# config.feed переживает перезапуск
cfg_now = json.load(open(CONFIG, encoding="utf-8"))
check("персист: config.feed.genre после смены жанра",
      cfg_now.get("feed", {}).get("genre") == "Techno", cfg_now.get("feed"))
check("персист: config.feed.time", cfg_now.get("feed", {}).get("time") == "week",
      cfg_now.get("feed"))

# Восстановление конфига и избранного (песочница не должна пачкать репо)
try:
    if cfg_bak is not None:
        open(CONFIG, "wb").write(cfg_bak)
    else:
        os.remove(CONFIG)
except Exception as e:
    print("config restore:", e)
try:
    if fav_bak is not None:
        open(FAV, "wb").write(fav_bak)
    else:
        for p in (FAV, FAV_BAK):
            if os.path.exists(p):
                os.remove(p)
except Exception as e:
    print("favorites restore:", e)
try:
    if hist_bak is not None:
        open(HIST, "wb").write(hist_bak)
    elif os.path.exists(HIST):
        os.remove(HIST)
except Exception as e:
    print("history restore:", e)

print("\n" + "=" * 64)
# ============================================================
# v1.3.25: last_errors — честная причина пустой ленты
# ============================================================
class AllFailAU:
    def trending(self, genre=None, time_range="week", limit=20):
        raise RuntimeError("audius down")
    def underground(self, limit=10):
        raise RuntimeError("audius down")

f_err = RecommendationsFeed(au_api=AllFailAU())
got = f_err.get_feed()
check("v1325: все сети упали -> лента пуста", got == [], str(len(got)))
check("v1325: last_errors = trending+underground",
      "audius trending" in f_err.last_errors and "audius underground" in f_err.last_errors,
      str(f_err.last_errors))
f_ok = RecommendationsFeed(au_api=FakeAU(n_trend=4))
got = f_ok.get_feed()
check("v1325: успех -> last_errors пуст", got and f_ok.last_errors == [], str(f_ok.last_errors))
f_ok2 = RecommendationsFeed(au_api=FakeAU(fail_trend=True))
f_ok2.get_feed()
check("v1325: упал только тренд -> в last_errors один пункт",
      f_ok2.last_errors == ["audius trending"], str(f_ok2.last_errors))

print(f"RECOMMENDATIONS: {len(PASS)} OK, {len(FAIL)} FAIL из {len(PASS) + len(FAIL)}")
if FAIL:
    for name in FAIL:
        print("  FAIL:", name)
print("=" * 64)
sys.exit(1 if FAIL else 0)
