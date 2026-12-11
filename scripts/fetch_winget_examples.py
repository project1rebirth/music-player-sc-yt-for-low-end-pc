"""Ground truth: реальные installer.yaml zip+portable из winget-pkgs (токен в заголовках)."""
import json
import os
import urllib.request

UA = {"User-Agent": "promo-prep"}
if os.path.exists("/tmp/.ghtoken"):
    UA["Authorization"] = "Bearer " + open("/tmp/.ghtoken").read().strip()
PKG = "microsoft/winget-pkgs"


def fetch(url):
    req = urllib.request.Request(url, headers=UA)
    return urllib.request.urlopen(req, timeout=60).read().decode()


for pkg in ["cmder.cmder", "Gyan.FFmpeg"]:
    try:
        listing = json.loads(
            fetch(f"https://api.github.com/repos/{PKG}/contents/manifests/{pkg[0]}/{pkg}")
        )
        versions = [x["name"] for x in listing if x["type"] == "dir"]
        print("=" * 10, pkg, "versions tail:", versions[-3:])
        latest = versions[-1]
        base = f"https://raw.githubusercontent.com/{PKG}/master/manifests/{pkg[0]}/{pkg}/{latest}"
        for cand in (f"{pkg}.installer.yaml", f"{pkg}.{latest}.installer.yaml"):
            try:
                print("--- file:", cand)
                print(fetch(f"{base}/{cand}")[:2200])
                break
            except Exception as e:  # noqa: BLE001
                print("no", cand, e)
    except Exception as e:  # noqa: BLE001
        print("ERR", pkg, e)
