"""
Юнит-тесты системы тем Music Player v1.3.17:
1) в каждой теме есть ВСЕ обязательные ключи и корректные hex-цвета
2) читабельность: контраст fg/bg по WCAG-подобной формуле
3) apply_theme мутирует COLORS, next_theme ходит по кругу
4) бренд-цвета сервисов не зависят от темы
5) валидатор validate_theme не пропускает битые палитры
"""
import os
import sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "music_player"))

import themes as TH

PASS, FAIL = [], []

def check(name, cond, extra=""):
    (PASS if cond else FAIL).append(name)
    print(("PASS " if cond else "FAIL ") + name + (f" | {extra}" if extra and not cond else ""))

# 1. Полнота палитр
check("9 тем в реестре", len(TH.THEMES) == 9, str(list(TH.THEMES.keys())))
check("THEME_ORDER совпадает с THEMES", set(TH.THEME_ORDER) == set(TH.THEMES.keys()))
check("THEME_ORDER без дублей", len(TH.THEME_ORDER) == len(set(TH.THEME_ORDER)))
for key, pal in TH.THEMES.items():
    problems = TH.validate_theme(pal)
    check(f"тема {key}: валидна", not problems, "; ".join(problems))

# 2. Контраст основных пар выше порога (уже в validate_theme, но проверим пороги явно)
for key, pal in TH.THEMES.items():
    r = TH.contrast_ratio(pal["fg"], pal["bg"])
    check(f"{key}: контраст fg/bg >= 4.5", r >= 4.5, f"{r:.2f}")
    r2 = TH.contrast_ratio(pal["fg_secondary"], pal["bg_secondary"])
    check(f"{key}: контраст fg2/bg2 >= 3.0", r2 >= 3.0, f"{r2:.2f}")

# 3. Зебра: цвет строго другой и виден глазу (1.02+), но не кричит (<=1.4)
for key, pal in TH.THEMES.items():
    zr = TH.contrast_ratio(pal["zebra"], pal["bg_secondary"])
    check(f"{key}: зебра отличима от фона списка", pal["zebra"].lower() != pal["bg_secondary"].lower())
    check(f"{key}: зебра мягкая (1.02..1.4)", 1.02 <= zr <= 1.4, f"{zr:.3f}")

# 4. apply_theme мутирует COLORS main.py
import main as M
check("apply_theme(light) -> COLORS.bg", TH.apply_theme("light") and M.COLORS["bg"] == TH.THEMES["light"]["bg"])
check("apply_theme(bogus) -> False", TH.apply_theme("нет такой") is False)
check("COLORS после фейка не изменился", M.COLORS["bg"] == TH.THEMES["light"]["bg"])

# 5. next_theme по кругу
check("next(light)=latte", TH.next_theme("light") == "latte")
check("next(latte)=ocean", TH.next_theme("latte") == "ocean")
check("next(forest)=gta6", TH.next_theme("forest") == "gta6")
check("next(gta6)=cyber", TH.next_theme("gta6") == "cyber")
check("next(cyber)=dark (замыкание круга)", TH.next_theme("cyber") == "dark")
check("next(bogus)=dark (безопасно)", TH.next_theme("bogus") == "dark")

# 6. Бренд-цвета не зависят от темы: 8 сервисов (v1.3.20 + HearThis/ccMixter), все hex
check("BRAND_COLORS: 8 сервисов", len(TH.BRAND_COLORS) == 8)
check("бренды hex", all(str(v).startswith("#") for v in TH.BRAND_COLORS.values()))

# 7. src_badges() в main.py: бейджи берут адаптированные варианты сервисных
#    цветов ТЕКУЩЕЙ темы (в dark/light accent = фирменный SoundCloud-оранжевый)
import importlib
importlib.reload(M)
_palette_before = dict(TH.COLORS)
check("src_badges(): 8 бейджей", len(M.src_badges()) == 8)
TH.apply_theme("light")
check("SC бейдж (light) = бренд-оранжевый",
      M.src_badges()["soundcloud"][1] == TH.BRAND_COLORS["soundcloud"])
TH.apply_theme("ocean")
_ocean_badge = M.src_badges()["soundcloud"][1]
check("SC бейдж на ocean = акцент темы (живая перекраска)",
      _ocean_badge == TH.COLORS["accent"] and _ocean_badge != TH.BRAND_COLORS["soundcloud"])
TH.COLORS.clear(); TH.COLORS.update(_palette_before)  # вернуть состояние скрипта
check("src_badges(): возврат к прежней палитре",
      M.src_badges()["soundcloud"][1] == _palette_before["accent"])

# 8. Валидатор ловит битые палитры
bad = dict(TH.THEMES["dark"])
del bad["accent"]
check("validate: ловит отсутствие ключа", any("accent" in p for p in TH.validate_theme(bad)))
bad2 = dict(TH.THEMES["dark"])
bad2["fg"] = "#gggggg"
check("validate: ловит не-hex", any("не hex" in p for p in TH.validate_theme(bad2)))
bad3 = dict(TH.THEMES["dark"])
bad3["fg"] = "#101010"  # почти как фон — нечитабельно
check("validate: ловит низкий контраст", any("контраст" in p for p in TH.validate_theme(bad3)))

# 9. Новые темы v1.3.17: латте — светлая, киберпанк — тёмная; не путаются местами
check("latte: светлая (bg светлее fg)",
      TH.contrast_ratio(TH.THEMES["latte"]["fg"], TH.THEMES["latte"]["bg"]) > 7)
check("cyber: тёмная с кислотным акцентом",
      TH.THEMES["cyber"]["bg"] in ("#070b09",)
      and TH.THEMES["cyber"]["accent"].lower() == "#00e87b")
check("9 тем дают 9 разных bg (сетка галереи не имеет повторов)",
      len({pal["bg"].lower() for pal in TH.THEMES.values()}) == 9)

print(f"\n===== ИТОГ: PASS={len(PASS)} FAIL={len(FAIL)} =====")
for f in FAIL:
    print("  FAIL:", f)
sys.exit(1 if FAIL else 0)
