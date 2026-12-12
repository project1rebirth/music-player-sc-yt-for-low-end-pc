#!/usr/bin/env python3
"""Поллинг сборки v1.3.28-31: Portable EXE (release_exe.yml) на четырёх тегах.
Run-id находятся автоматически по head_branch=тег, workflow=release_exe.yml.
В конце печатает релизы и ассеты каждого тега.

Запуск: python3 scripts/poll_1331.py [секунды_ожидания]"""
import json
import sys
import time
import urllib.request

REPO = "project1rebirth/LRed-Music-Player"
TAGS = ["v1.3.28", "v1.3.29", "v1.3.30", "v1.3.31"]
RUNS = {"Portable EXE": "release_exe.yml"}
# CI на main — разово, не мешает сборкам
CI_URL = f"https://api.github.com/repos/{REPO}/actions/workflows/ci.yml/runs?branch=main&per_page=1"


def get(url):
    req = urllib.request.Request(url, headers={
        "Authorization": "Bearer " + open("/tmp/.ghtoken").read().strip(),
        "Accept": "application/vnd.github+json",
        "User-Agent": "LRed-poll"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def discover_runs(workflow_path):
    """{tag: run_id} для последнего запуска workflow на каждом теге."""
    found = {}
    for page in range(1, 6):
        d = get(f"https://api.github.com/repos/{REPO}/actions/workflows/"
                f"{workflow_path}/runs?per_page=100&page={page}")
        for run in d.get("workflow_runs", []):
            hb, ev = run.get("head_branch"), run.get("event")
            if hb in TAGS and ev in ("push", "workflow_dispatch") and hb not in found:
                found[hb] = run["id"]
        if len(found) == len(TAGS) or not d.get("workflow_runs"):
            break
    return found


def main():
    deadline = time.time() + float(sys.argv[1] if len(sys.argv) > 1 else 570)
    tag_runs = {}
    for name, path in RUNS.items():
        tag_runs.update({t: None for t in TAGS})
        discovered = discover_runs(path)
        tag_runs.update(discovered)
        print(f"{name}: найдены запуски для {len(discovered)}/{len(TAGS)} тегов",
              flush=True)

    while True:
        lines, done = [], True
        for tag in TAGS:
            rid = tag_runs.get(tag)
            if not rid:
                lines.append(f"{tag}: run не найден")
                done = False
                continue
            try:
                d = get(f"https://api.github.com/repos/{REPO}/actions/runs/{rid}")
                lines.append(f"{tag}: {d['status']} / {d['conclusion']}")
                if d["status"] != "completed":
                    done = False
            except Exception as e:
                lines.append(f"{tag}: ERR {e}")
                done = False
        print(time.strftime("%H:%M:%S"), "|", " | ".join(lines), flush=True)
        if done or time.time() > deadline:
            break
        time.sleep(25)

    try:
        d = get(CI_URL)
        if d.get("workflow_runs"):
            r = d["workflow_runs"][0]
            print(f"\nCI на main ({r['head_sha'][:7]}): {r['status']} / {r['conclusion']}")
    except Exception as e:
        print("CI main: ERR", e)

    for tag in TAGS:
        try:
            rel = get(f"https://api.github.com/repos/{REPO}/releases/tags/{tag}")
            print(f"\nRELEASE {tag}:", rel.get("name"), "| draft:", rel.get("draft"),
                  "| url:", rel.get("html_url"))
            for a in rel.get("assets", []):
                print("  ASSET:", a["name"], round(a["size"] / 1048576, 1), "MB",
                      "downloads:", a["download_count"])
        except Exception:
            print(f"\nRELEASE {tag}: ещё нет")


if __name__ == "__main__":
    main()
