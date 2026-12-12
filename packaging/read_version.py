#!/usr/bin/env python3
"""Печатает версию для CI-шагов Windows (имя зипа/релиза). Без переноса
строки в конце, чтобы подставлять в $() напрямую.

Приоритет: имя тега сборки (GITHUB_REF=refs/tags/vX.Y.Z, включая
workflow_dispatch по тегу) — релиз тега всегда называется именем тега,
даже если константу VERSION в main.py забыли поднять (случай v1.3.30:
сборка тега назвала себя 1.3.29 и перезаписала чужой ассет). Локальные
запуски и dispatch на ветке берут константу VERSION из music_player/main.py."""
import io
import os
import re
import sys

m = re.match(r"^refs/tags/v(\d+\.\d+\.\d+)$", os.environ.get("GITHUB_REF", ""))
if m:
    sys.stdout.write(m.group(1))
    sys.exit()

root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
src_path = os.path.join(root, "music_player", "main.py")
src = io.open(src_path, encoding="utf-8").read()
m = re.search(r'^VERSION\s*=\s*"([^"]+)"', src, re.M)
sys.stdout.write(m.group(1) if m else "0.0.0")
