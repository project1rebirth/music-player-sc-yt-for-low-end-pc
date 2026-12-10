"""Прямые пробы iTunes / Deezer / Bandcamp: отличить блок датацентра от бага плеера."""
import os
import sys
import requests

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "music_player"))

# iTunes напрямую
r = requests.get("https://itunes.apple.com/search",
                 params={"term": "daft punk", "media": "music", "entity": "song", "limit": 5},
                 timeout=15)
print("iTunes:", r.status_code, "resultCount =", r.json().get("resultCount"))

# Deezer напрямую
try:
    r2 = requests.get("https://api.deezer.com/search", params={"q": "daft punk", "limit": 5}, timeout=15)
    print("Deezer:", r2.status_code, str(r2.text)[:70])
except Exception as e:
    print("Deezer EXC:", type(e).__name__, str(e)[:80])

# Bandcamp: поиск работает, но страница трека?
from bandcamp_api import BandcampAPI

bc = BandcampAPI()
res = bc.search("ambient", limit=3)
if res:
    u = res[0].get("url", "")
    try:
        r3 = requests.get(u, headers={"User-Agent": "Mozilla/5.0"}, timeout=15)
        signs = ["blocked", "captcha", "OriginShield", "denied", "cloudflare", "just a moment"]
        head = r3.text[:4000].lower()
        found = [s for s in signs if s in head]
        has_stream = ("streamUrl" in r3.text) or ('"file"' in r3.text)
        print("BC page:", r3.status_code, "len:", len(r3.text), "signs:", found[:3], "| has stream:", has_stream)
        print("BC url:", u[:90])
    except Exception as e:
        print("BC EXC:", type(e).__name__, str(e)[:80])
else:
    print("BC: поиск пуст")
