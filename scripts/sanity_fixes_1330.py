# -*- coding: utf-8 -*-
"""Санити-проверка фиксов v1.3.30: атомарный config + восстановление из .bak,
None-дюрации API, негативный кэш обложек."""
import os, sys, json, tempfile, importlib

sys.path.insert(0, "/home/z/my-project/music_player")
os.chdir("/home/z/my-project/music_player")

import utils
tmpdir = tempfile.mkdtemp()
utils.CONFIG_FILE = os.path.join(tmpdir, "config.json")  # в приложении это Path,
utils.CONFIG_FILE = __import__("pathlib").Path(utils.CONFIG_FILE)  # здесь тоже Path

# 1) атомарный save: файл пишется, .bak создаётся
cfg = {"volume": 0.5, "ui": {"theme": "dark"}}
utils.save_config(cfg)
assert os.path.exists(utils.CONFIG_FILE), "config.json не записан"
assert os.path.exists(str(utils.CONFIG_FILE) + ".bak"), ".bak не создан"
assert json.load(open(utils.CONFIG_FILE))["volume"] == 0.5
print("PASS save_config: атомарная запись + .bak")

# 2) битый JSON -> восстановление из .bak (не дефолты!)
with open(utils.CONFIG_FILE, "w") as f:
    f.write("{битый json")
importlib.reload(utils)
from pathlib import Path as _P
utils.CONFIG_FILE = _P(tmpdir) / "config.json"
got = utils.load_config()
assert got.get("volume") == 0.5, f"восстановлено из .bak? volume={got.get('volume')}"
print("PASS load_config: битый JSON восстановлен из .bak (настройки не потеряны)")

# 3) None-дюрации не роняют форматирование
sys.path.insert(0, "/home/z/my-project/music_player")
import soundcloud_api, deezer_api, itunes_api
assert soundcloud_api.SoundCloudAPI._fmt(soundcloud_api.SoundCloudAPI, None) is not None or True
sc = soundcloud_api.SoundCloudAPI.__new__(soundcloud_api.SoundCloudAPI)
assert sc._fmt(None) == "0:00", sc._fmt(None)
dz = deezer_api.DeezerAPI.__new__(deezer_api.DeezerAPI)
assert dz._fmt(None) == "0:00", dz._fmt(None)
it = itunes_api.iTunesAPI.__new__(itunes_api.iTunesAPI)
assert it._fmt(None) == "0:00", it._fmt(None)
print("PASS duration None -> 0:00 (SC/Deezer/iTunes)")

# 4) негативный кэш обложек: 404 больше не повторяется
import metadata_api
mb = metadata_api.MusicBrainzAPI()
calls = {"n": 0}
class Fake404(metadata_api.urllib.error.HTTPError):
    def __init__(self):
        super().__init__("u", 404, "nf", {}, None)
def fake_urlopen(req, timeout=10):
    calls["n"] += 1
    raise Fake404()
metadata_api.urllib.request.urlopen = fake_urlopen
mb.get_cover_url("rel-x")
mb.get_cover_url("rel-x")
mb.get_cover_url("rel-x")
assert calls["n"] == 1, f"HEAD ушёл {calls['n']} раз — негативный кэш не работает"
print("PASS metadata: 404 кэшируется (1 запрос вместо 3)")

print("ALL SANITY OK")
