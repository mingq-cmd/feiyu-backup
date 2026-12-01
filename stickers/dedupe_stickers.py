"""表情包去重：缩略图逐像素差（MAD），只报告；--apply 才删。

校准数据（32x32 灰度 MAD）：
  同一张图重新压缩      0.00   ← 该删
  同角色不同表情        21–29  ← 别删
  「摸五条鱼/摸三条鱼」  8.19   ← 别删（字不一样）
所以阈值取 3。
"""

import itertools
import json
import os
import sys

from PIL import Image

STICKERS = r'C:\Users\17604\qqbot\stickers'
TAGS = os.path.join(STICKERS, 'tags.json')
THRESHOLD = 3.0


def gray32(path):
    with Image.open(path) as im:
        return list(im.convert('L').resize((32, 32), Image.LANCZOS).getdata())


def mad(a, b):
    return sum(abs(x - y) for x, y in zip(a, b)) / len(a)


def main():
    apply = '--apply' in sys.argv
    files = sorted(f for f in os.listdir(STICKERS) if f.lower().endswith('.png') and not f.startswith('_'))
    sig, size = {}, {}
    for name in files:
        path = os.path.join(STICKERS, name)
        try:
            sig[name] = gray32(path)
            size[name] = os.path.getsize(path)
        except Exception as exc:  # noqa: BLE001
            print('skip', name, str(exc)[:40])
    names = list(sig)
    print(f'扫描 {len(names)} 张，阈值 MAD<{THRESHOLD}')

    parent = {n: n for n in names}

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    hits = 0
    for a, b in itertools.combinations(names, 2):
        if mad(sig[a], sig[b]) <= THRESHOLD:
            ra, rb = find(a), find(b)
            if ra != rb:
                parent[rb] = ra
            hits += 1

    groups = {}
    for n in names:
        groups.setdefault(find(n), []).append(n)
    dupes = [v for v in groups.values() if len(v) > 1]
    print(f'几乎相同的对 {hits}，重复组 {len(dupes)}')

    to_delete = []
    for members in sorted(dupes, key=len, reverse=True):
        members.sort(key=lambda n: size[n], reverse=True)
        keep, drop = members[0], members[1:]
        to_delete.extend(drop)
        print(f'  保留 {keep} ({size[keep]//1024}KB)  ← {", ".join(drop)}')

    if not to_delete:
        print('没有重复')
        return 0
    if not apply:
        print(f'\n可删 {len(to_delete)} 张。加 --apply 执行。')
        return 0

    for name in to_delete:
        os.remove(os.path.join(STICKERS, name))
    rows = json.load(open(TAGS, encoding='utf-8'))
    kept = [r for r in rows if os.path.exists(os.path.join(STICKERS, r['slug'] + '.png'))]
    json.dump(kept, open(TAGS, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(f'已删 {len(to_delete)} 张，索引 {len(rows)} → {len(kept)} 条')
    return 0


if __name__ == '__main__':
    sys.exit(main())
