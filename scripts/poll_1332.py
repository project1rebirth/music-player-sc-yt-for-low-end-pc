#!/usr/bin/env python3
"""Поллинг сборки v1.3.32: Portable EXE на теге + релиз + флаг Latest.
Запуск: python3 scripts/poll_1332.py [секунды]"""
import json
import sys
import time
import urllib.request

REPO = "project1rebirth/LRed-Music-Player"
TAG = "v1.3.32"


def get(url):
    req = urllib.request.Request(url, headers={
        "Authorization": "Bearer " + open("/tmp/.ghtoken").read().strip(),
        "Accept": "application/vnd.github+json",
        "User-Agent": "LRed-poll"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def find_run():
    d = get(f"https://api.github.com/repos/{REPO}/actions/workflows/release_exe.yml/runs?per_page=30")
    for run in d.get("workflow_runs", []):
        if run.get("head_branch") == TAG and run.get("event") in ("push", "workflow_dispatch"):
            return run
    return None


def main():
    deadline = time.time() + float(sys.argv[1] if len(sys.argv) > 1 else 570)
    run = find_run()
    while True:
        if run is None:
            run = find_run()
        if run is None:
            print(time.strftime("%H:%M:%S"), "запуск ещё не появился", flush=True)
        else:
            rid = run["id"]
            jobs = get(f"https://api.github.com/repos/{REPO}/actions/runs/{rid}/jobs")
            j = jobs["jobs"][0]
            step = next((s["name"] for s in j.get("steps", [])
                         if s["status"] != "completed" and s["conclusion"] is None), "—")
            print(time.strftime("%H:%M:%S"), f"{TAG}: {j['status']} / {j['conclusion']}",
                  "| шаг:", step, flush=True)
            if j["status"] == "completed":
                break
        if time.time() > deadline:
            break
        time.sleep(20)
        if run is not None:
            run = {"id": run["id"]}

    # релиз + Latest
    time.sleep(8)
    try:
        rel = get(f"https://api.github.com/repos/{REPO}/releases/tags/{TAG}")
        print(f"RELEASE {TAG}:", rel.get("name"), "| draft:", rel.get("draft"))
        for a in rel.get("assets", []):
            print("  ASSET:", a["name"], round(a["size"] / 1048576, 1), "MB")
        latest = get(f"https://api.github.com/repos/{REPO}/releases/latest")
        print("Latest:", latest.get("tag_name"))
    except Exception as e:
        print("release: ещё нет —", e)


if __name__ == "__main__":
    main()
