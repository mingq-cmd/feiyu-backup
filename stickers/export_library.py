"""把表情包库导成「能整理」的两份东西：
  1. stickers.csv    —— 每张一行：slug / 文件名 / 名称 / 用途 / 标签 / 尺寸 / 大小
  2. overview.png    —— 缩略图总览（带 slug 编号，方便对照）

整理流程：改 stickers.csv 的「名称/用途/标签」三列 → 跑 import_csv.py 写回 tags.json。
"""

import csv
import json
import os

from PIL import Image, ImageDraw, ImageFont

HERE = r'C:\Users\17604\qqbot\stickers'
TAGS = os.path.join(HERE, 'tags.json')
CSV_OUT = os.path.join(HERE, 'stickers.csv')
PNG_OUT = os.path.join(HERE, 'overview.png')

COLS = 10
THUMB = 150
PAD = 8
LABEL_H = 30


def load_tags():
    if not os.path.exists(TAGS):
        return []
    return json.load(open(TAGS, encoding='utf-8'))


def files():
    out = {}
    for name in os.listdir(HERE):
        base, ext = os.path.splitext(name)
        if base in ('overview', 'stickers'):
            continue
        if ext.lower() in ('.png', '.jpg', '.jpeg', '.gif', '.webp'):
            out.setdefault(base, name)
    return out


def font(size):
    for path in (r'C:\Windows\Fonts\msyh.ttc', r'C:\Windows\Fonts\msyhbd.ttc', r'C:\Windows\Fonts\simhei.ttf'):
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                continue
    return ImageFont.load_default()


def main():
    entries = load_tags()
    by_slug = {e.get('slug'): e for e in entries}
    existing = files()

    rows = []
    for base, fname in sorted(existing.items()):
        entry = by_slug.get(base, {})
        path = os.path.join(HERE, fname)
        try:
            with Image.open(path) as im:
                width, height = im.size
        except Exception:
            width = height = 0
        rows.append({
            'slug': base,
            'file': fname,
            'name': entry.get('name', ''),
            'use': entry.get('use', ''),
            'tags': ' '.join(entry.get('tags') or []),
            'where': entry.get('where', ''),
            'archived': 'yes' if entry.get('archived') is True else '',
            'size': f'{width}x{height}',
            'kb': round(os.path.getsize(path) / 1024, 1),
        })

    with open(CSV_OUT, 'w', encoding='utf-8-sig', newline='') as fh:
        writer = csv.DictWriter(fh, fieldnames=['slug', 'file', 'name', 'use', 'tags', 'where', 'archived', 'size', 'kb'])
        writer.writeheader()
        writer.writerows(rows)
    print(f'CSV: {len(rows)} 张 -> {CSV_OUT}')

    # 缩略图总览
    cell = THUMB + PAD * 2
    cell_h = THUMB + LABEL_H + PAD * 2
    cols = COLS
    rows_n = (len(rows) + cols - 1) // cols
    canvas = Image.new('RGB', (cols * cell, rows_n * cell_h), (18, 20, 26))
    draw = ImageDraw.Draw(canvas)
    small = font(15)
    for index, row in enumerate(rows):
        cx = (index % cols) * cell
        cy = (index // cols) * cell_h
        draw.rectangle([cx + 2, cy + 2, cx + cell - 2, cy + cell_h - 2], outline=(40, 44, 54))
        path = os.path.join(HERE, row['file'])
        try:
            with Image.open(path) as im:
                im = im.convert('RGBA')
                im.thumbnail((THUMB, THUMB))
                if im.mode == 'RGBA':
                    bg = Image.new('RGBA', im.size, (30, 32, 40, 255))
                    bg.alpha_composite(im)
                    im = bg.convert('RGB')
                canvas.paste(im, (cx + PAD + (THUMB - im.width) // 2, cy + PAD + (THUMB - im.height) // 2))
        except Exception:
            pass
        label = row['slug']
        draw.text((cx + PAD, cy + PAD + THUMB + 4), label, fill=(210, 215, 225), font=small)
    canvas.save(PNG_OUT)
    print(f'总览: {canvas.size} -> {PNG_OUT}')


if __name__ == '__main__':
    main()
