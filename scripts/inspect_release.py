"""Промо-пак: скачать релиз v1.3.25, снять SHA256 и структуру зипа (API с токеном)."""
import hashlib
import json
import os
import urllib.request
import zipfile

REPO = "project1rebirth/music-player-sc-yt-for-low-end-pc"
URL = (
    f"https://github.com/{REPO}/releases/download/v1.3.25/"
    "MusicPlayer_v1.3.25_win64_portable.zip"
)

HEADERS = {"User-Agent": "promo-prep"}
if os.path.exists("/tmp/.ghtoken"):
    HEADERS["Authorization"] = "Bearer " + open("/tmp/.ghtoken").read().strip()


def api(url):
    req = urllib.request.Request(url, headers=HEADERS)
    return json.load(urllib.request.urlopen(req, timeout=60))


rel = api(f"https://api.github.com/repos/{REPO}/releases/tags/v1.3.25")
print("release:", rel["name"], "published_at:", rel["published_at"])
for a in rel["assets"]:
    print("asset:", a["name"], a["size"], a["browser_download_url"])

req = urllib.request.Request(URL, headers=HEADERS)
data = urllib.request.urlopen(req, timeout=300).read()
print("zip size:", len(data))
h = hashlib.sha256(data).hexdigest()
print("sha256:", h)
with open("/tmp/mp24.zip", "wb") as f:
    f.write(data)

z = zipfile.ZipFile("/tmp/mp24.zip")
names = z.namelist()
print("entries:", len(names))
top = sorted(set(n.split("/")[0] for n in names))
print("top-level:", top)
exes = [n for n in names if n.lower().endswith(".exe")]
print("exes:", exes[:12])
roots = [n for n in names if "/" not in n][:10]
print("root files:", roots)
