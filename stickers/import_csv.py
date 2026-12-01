"""把整理好的 stickers.csv 写回 tags.json。

用法：
  python import_csv.py           # 先看会改什么（dry-run）
  python import_csv.py --write   # 真写，自动备份

规则：
  - 只认 CSV 里 slug 对应的图；tags 用空格分隔，会翻译成英文场景词（跟插件一致）
  - 名称/用途留空表示删掉那两项
  - tags 里的中文也会保留（插件按英文词路由，中文只用于阅读）
"""

import csv
import json
import os
import shutil
import time

HERE = r'C:\Users\17604\qqbot\stickers'
CSV_IN = os.path.join(HERE, 'stickers.csv')
TAGS = os.path.join(HERE, 'tags.json')

# 中文 -> 插件用的英文场景词
SCENE = {
    '日常': 'casual', '开心': 'happy', '生气': 'angry', '委屈': 'sad',
    '疑惑': 'confused', '累': 'tired', '梗': 'meme', '无语': 'speechless',
    '害羞': 'shy', '撒娇': 'cute', '怼人': 'roast', '震惊': 'shock',
    '哭': 'cry', '睡觉': 'sleep', '吃饭': 'eat', '游戏': 'game',
}


def main():
    import sys
    write = '--write' in sys.argv
    if not os.path.exists(CSV_IN):
        print('没有 stickers.csv，先跑 export_library.py')
        return 2
    rows = list(csv.DictReader(open(CSV_IN, encoding='utf-8-sig', newline='')))
    old = {}
    if os.path.exists(TAGS):
        for item in json.load(open(TAGS, encoding='utf-8')):
            old[item.get('slug')] = item

    entries = []
    changed = 0
    for row in rows:
        slug = (row.get('slug') or '').strip()
        if slug == '':
            continue
        tags_raw = (row.get('tags') or '').replace(',', ' ').split()
        tags = []
        for tag in tags_raw:
            mapped = SCENE.get(tag, tag)
            if mapped not in tags:
                tags.append(mapped)
        archived = (row.get('archived') or '').strip().lower() in ('yes', 'y', '1', 'true', '是') or len(tags) == 0
        entry = {
            'slug': slug,
            'name': (row.get('name') or '').strip(),
            'where': (row.get('where') or '').strip() or old.get(slug, {}).get('where', ''),
            'tags': tags,
            'use': (row.get('use') or '').strip(),
        }
        if archived:
            entry['archived'] = True
        entries.append(entry)
        if old.get(slug) != entry:
            changed += 1

    print(f'CSV {len(rows)} 行，有效 {len(entries)} 条，变化 {changed} 条')
    if not write:
        for entry in entries:
            if old.get(entry['slug']) != entry:
                print('  改:', entry['slug'], entry['name'][:12], '/', entry['use'][:18], '/', ' '.join(entry['tags']))
        print('dry-run，加 --write 才写')
        return 0

    stamp = time.strftime('%Y%m%d-%H%M%S')
    if os.path.exists(TAGS):
        shutil.copy2(TAGS, f'{TAGS}.bak-{stamp}')
    json.dump(entries, open(TAGS, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(f'已写回 tags.json（备份 .bak-{stamp}）')
    print('别忘了跑 rebuild_index.py 刷新 INDEX.md，再重载插件')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
