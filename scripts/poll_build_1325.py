"""Поллинг сборки exe v1.3.25: статус + результат + скачивание зипа и SHA256."""
import hashlib
import json
import os
import subprocess
import time
import urllib.request

REPO = "project1rebirth/music-player-sc-yt-for-low-end-pc"
TOKEN = open("/tmp/.ghtoken").read().strip()
H = {
    "Authorization": "Bearer " + TOKEN,
    "Accept": "application/vnd.github+json",
    "User-Agent": "release-poll",
}


def get(url):
    req = urllib.request.Request(url, headers=H)
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode())


sha = subprocess.run(["git", "-C", "/home/z/my-project", "rev-parse", "HEAD"],
                     capture_output=True, text=True, check=True).stdout.strip()
print("target head_sha:", sha[:10], flush=True)

run_id = None
for attempt in range(40):
    try:
        data = get(f"https://api.github.com/repos/{REPO}/actions/runs?per_page=8")
    except Exception as e:
        print(f"[{attempt}] api error: {e}", flush=True)
        time.sleep(20)
        continue
    for run in data.get("workflow_runs", []):
        ok_sha = run.get("head_sha") == sha
        ok_path = run.get("path") == ".github/workflows/release_exe.yml"
        if ok_sha and ok_path:
            run_id = run["id"]
            print(f"[{attempt}] run {run_id}: status={run['status']} "
                  f"conclusion={run.get('conclusion')}", flush=True)
            if run["status"] == "completed":
                print("DONE:", run.get("conclusion"), flush=True)
                break
    if run_id:
        # перечитываем статус конкретного run
        cur = get(f"https://api.github.com/repos/{REPO}/actions/runs/{run_id}")
        if cur.get("status") == "completed":
            print("FINAL:", cur.get("conclusion"), flush=True)
            break
    time.sleep(20)

if not run_id:
    print("run not found")
    raise SystemExit(1)

# Релиз-ассет
for attempt in range(20):
    rel = get(f"https://api.github.com/repos/{REPO}/releases/tags/v1.3.25")
    assets = [a for a in rel.get("assets", []) if a["name"].endswith(".zip")]
    if assets:
        a = assets[0]
        print("asset attached:", a["name"], a["size"], a["browser_download_url"])
        break
    print(f"[{attempt}] asset not attached yet, waiting...")
    time.sleep(20)
else:
    print("no zip asset — сборка не прикрепила файл")
    raise SystemExit(1)

req = urllib.request.Request(a["browser_download_url"], headers=H)
with urllib.request.urlopen(req, timeout=600) as r:
    data = r.read()
print("zip size:", len(data))
h = hashlib.sha256(data).hexdigest()
print("SHA256:", h)
with open("/tmp/mp25.zip", "wb") as f:
    f.write(data)
import zipfile  # noqa: E402
z = zipfile.ZipFile("/tmp/mp25.zip")
names = z.namelist()
print("entries:", len(names), "| top-level:", sorted(set(n.split("/")[0] for n in names)))
