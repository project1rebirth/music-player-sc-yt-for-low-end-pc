#!/usr/bin/env python3
"""Печатает VERSION из music_player/main.py — для CI-шагов Windows
(имя зипа/релиза). Без переноса строки в конце, чтобы подставлять в $() напрямую."""
import io
import os
import re
import sys

root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
src_path = os.path.join(root, "music_player", "main.py")
src = io.open(src_path, encoding="utf-8").read()
m = re.search(r'^VERSION\s*=\s*"([^"]+)"', src, re.M)
sys.stdout.write(m.group(1) if m else "0.0.0")
