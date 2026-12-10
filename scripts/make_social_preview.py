#!/usr/bin/env python3
"""Social preview репозитория (1280x640, ratio 2:1, <1 МБ).

Тёмный фон в духе темы cyber, акценты циан/магента, без эмодзи:
заголовок, подзаголовок, чипы источников, чипы фич, ссылка на репо.
Выход: download/social_preview_1280x640.png
"""
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 1280, 640
BG = (13, 17, 23)          # #0d1117
PANEL = (22, 27, 34)       # #161b22
WHITE = (240, 246, 252)
GREY = (139, 148, 158)     # #8b949e
CYAN = (0, 229, 255)
MAGENTA = (255, 45, 120)

F_BOLD = "/usr/share/fonts/truetype/chinese/NotoSansSC-Bold.ttf"
F_REG = "/usr/share/fonts/truetype/chinese/NotoSansSC-Regular.ttf"


def font(path, size):
    return ImageFont.truetype(path, size)


def chip_w(draw, text, f, pad_x=26):
    b = draw.textbbox((0, 0), text, font=f)
    return b[2] - b[0] + pad_x * 2, b[3] - b[1]


def draw_chips(draw, items, y, f_path, size=25, h=46, radius=23, gap=14,
               max_w=1152, margin_l=64):
    """Чипы с автовписыванием: сначала сжимаем паддинг, потом кегль —
    пока ряд не влезет в max_w. Ряд прижат к левому полю."""
    pad_x = 26
    while True:
        f = font(f_path, size)
        widths = []
        for text, _c in items:
            w, _ = chip_w(draw, text, f, pad_x)
            widths.append(w)
        total = sum(widths) + gap * (len(items) - 1)
        if total <= max_w:
            break
        if pad_x > 14:
            pad_x -= 2
            continue
        size -= 1
        h = max(38, h - 1)
        radius = h // 2
    f = font(f_path, size)
    x = margin_l
    for (text, color), w in zip(items, widths):
        draw.rounded_rectangle([x, y, x + w, y + h], radius=radius,
                               fill=PANEL, outline=color, width=2)
        b = draw.textbbox((0, 0), text, font=f)
        tx = x + (w - (b[2] - b[0])) // 2 - b[0]
        ty = y + (h - (b[3] - b[1])) // 2 - b[1]
        draw.text((tx, ty), text, font=f, fill=color)
        x += w + gap


def main():
    # база + мягкие световые пятна
    img = Image.new("RGB", (W, H), BG)
    glow = Image.new("RGB", (W, H), BG)
    gd = ImageDraw.Draw(glow)
    gd.ellipse([-260, -300, 520, 420], fill=(0, 70, 84))       # циановое пятно слева-сверху
    gd.ellipse([820, 260, 1620, 980], fill=(84, 14, 40))       # магентовое справа-снизу
    glow = glow.filter(ImageFilter.GaussianBlur(130))
    img = Image.blend(img, glow, 0.55)
    draw = ImageDraw.Draw(img)

    # тонкая сетка-наклонка для фактуры (едва заметная)
    line = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ld = ImageDraw.Draw(line)
    for x in range(-H, W, 46):
        ld.line([(x, H), (x + H, 0)], fill=(255, 255, 255, 7), width=1)
    img = Image.alpha_composite(img.convert("RGBA"), line).convert("RGB")
    draw = ImageDraw.Draw(img)

    # декоративный «play» треугольник слева от заголовка
    tx, ty, s = 64, 96, 44
    draw.polygon([(tx, ty), (tx, ty + 2 * s), (tx + int(s * 1.7), ty + s)],
                 fill=CYAN)

    f_title = font(F_BOLD, 104)
    draw.text((tx + int(s * 1.7) + 34, 88), "MUSIC PLAYER", font=f_title,
              fill=WHITE)

    f_sub = font(F_REG, 36)
    draw.text((64, 236), "Лёгкий музыкальный плеер для слабых ПК — 2–4 ГБ ОЗУ",
              font=f_sub, fill=GREY)

    f_chip = font(F_REG, 25)
    sources = [
        ("YouTube", CYAN), ("SoundCloud", MAGENTA), ("Bandcamp", CYAN),
        ("Deezer", MAGENTA), ("iTunes", CYAN), ("Audius", MAGENTA),
        ("HearThis", CYAN), ("ccMixter", MAGENTA),
    ]
    draw_chips(draw, sources, 320, F_REG, 25)

    features = [
        ("Синхронный текст как в Spotify", CYAN), ("9 тем", MAGENTA),
        ("Эквалайзер", CYAN), ("Рекомендации", MAGENTA),
        ("Повтор трека", CYAN), ("Portable EXE", MAGENTA),
    ]
    draw_chips(draw, features, 400, F_REG, 25)

    # разделитель
    draw.line([(64, 500), (W - 64, 500)], fill=(48, 54, 61), width=2)

    f_url = font(F_BOLD, 23)
    draw.text((64, 542), "github.com/project1rebirth/music-player-sc-yt-for-low-end-pc",
              font=f_url, fill=WHITE)
    f_note = font(F_REG, 21)
    note = "8 источников • 0 API-ключей"
    nw = draw.textbbox((0, 0), note, font=f_note)[2]
    # не даём заметке наехать на ссылку: если тесно — прячем заметку
    url_w = draw.textbbox((0, 0), "github.com/project1rebirth/music-player-sc-yt-for-low-end-pc",
                          font=f_url)[2]
    if 64 + url_w + 24 + nw <= W - 64:
        draw.text((W - 64 - nw, 546), note, font=f_note, fill=GREY)

    out = "/home/z/my-project/download/social_preview_1280x640.png"
    img.save(out, optimize=True)
    # контроль: не пустой, не слишком большой
    import os
    px = img.convert("L")
    import statistics
    print("размер файла КБ:", os.path.getsize(out) // 1024)
    print("средняя яркость:", round(statistics.fmean(px.getdata()), 1))


if __name__ == "__main__":
    main()
