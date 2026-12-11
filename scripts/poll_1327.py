#!/usr/bin/env python3
"""Поллинг сборки v1.3.27 (ренейм LRed): CI + Portable EXE на теге v1.3.27.
В конце печатает статусы, релиз и его ассеты."""
import json
import sys
import time
import urllib.request

REPO = "project1rebirth/LRed-Music-Player"
TAG_RUNS = {"CI": 48809986178, "Portable EXE": 48809986350}


def get(url):
    req = urllib.request.Request(url, headers={
        "Authorization": "Bearer " + open("/tmp/.ghtoken").read().strip(),
        "Accept": "application/vnd.github+json",
        "User-Agent": "LRed-poll"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


deadline = time.time() + float(sys.argv[1] if len(sys.argv) > 1 else 570)
while True:
    lines = []
    done = True
    for name, run_id in TAG_RUNS.items():
        try:
            d = get(f"https://api.github.com/repos/{REPO}/actions/runs/{run_id}")
            lines.append(f"{name}: {d['status']} / {d['conclusion']}")
            if d["status"] != "completed":
                done = False
        except Exception as e:
            lines.append(f"{name}: ERR {e}")
            done = False
    print(time.strftime("%H:%M:%S"), "|", " | ".join(lines), flush=True)
    if done or time.time() > deadline:
        break
    time.sleep(25)

try:
    rel = get(f"https://api.github.com/repos/{REPO}/releases/tags/v1.3.27")
    print("\nRELEASE:", rel.get("name"), "| draft:", rel.get("draft"),
          "| url:", rel.get("html_url"))
    for a in rel.get("assets", []):
        print("  ASSET:", a["name"], round(a["size"] / 1048576, 1), "MB",
              "downloads:", a["download_count"])
except Exception as e:
    print("release: ещё нет —", e)
