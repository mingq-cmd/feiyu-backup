"""生成表情包总览图（缩略图网格，带 slug 标签）。"""

import json
import os

from PIL import Image, ImageDraw, ImageFont

STICKERS = r'C:\Users\17604\qqbot\stickers'
OUT = os.path.join(STICKERS, 'overview.png')
COLS, ROWS = 8, 6
CELL = 150
LABEL = 18


def font(size):
    for path in (r'C:\Windows\Fonts\msyh.ttc', r'C:\Windows\Fonts\msyhbd.ttc', r'C:\Windows\Fonts\simhei.ttf'):
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size)
            except Exception:  # noqa: BLE001
                continue
    return ImageFont.load_default()


def main():
    rows = json.load(open(os.path.join(STICKERS, 'tags.json'), encoding='utf-8'))
    have = []
    for row in rows:
        path = os.path.join(STICKERS, row['slug'] + '.png')
        if os.path.exists(path):
            have.append((row, path))
    # 抽各场景的代表：按标签轮流取
    buckets = {}
    for row, path in have:
        for tag in row.get('tags', []):
            buckets.setdefault(tag, []).append((row, path))
    picked, used = [], set()
    order = ['happy', 'meme', 'angry', 'sad', 'confused', 'tired', 'flirt', 'casual']
    idx = 0
    while len(picked) < COLS * ROWS:
        added = False
        for tag in order:
            bucket = buckets.get(tag, [])
            if idx < len(bucket):
                row, path = bucket[idx]
                if row['slug'] not in used:
                    picked.append((row, path))
                    used.add(row['slug'])
                    added = True
            if len(picked) >= COLS * ROWS:
                break
        idx += 1
        if not added:
            break
    f = font(LABEL)
    W, H = COLS * CELL, ROWS * (CELL + LABEL + 6)
    canvas = Image.new('RGB', (W, H), (28, 30, 36))
    draw = ImageDraw.Draw(canvas)
    for i, (row, path) in enumerate(picked):
        col, r = i % COLS, i // COLS
        x, y = col * CELL, r * (CELL + LABEL + 6)
        try:
            im = Image.open(path).convert('RGBA')
            im.thumbnail((CELL - 10, CELL - 10))
            bg = Image.new('RGBA', (CELL - 8, CELL - 8), (40, 43, 50, 255))
            bg.alpha_composite(im.resize(im.size), ((bg.width - im.width) // 2, (bg.height - im.height) // 2))
            canvas.paste(bg.convert('RGB'), (x + 4, y + 4))
        except Exception:  # noqa: BLE001
            continue
        draw.text((x + 6, y + CELL - 2), row['slug'], font=f, fill=(200, 210, 230))
    canvas.save(OUT)
    print('saved', OUT, len(picked), '张')


if __name__ == '__main__':
    main()
