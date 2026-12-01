"""清理 tags.json：删掉图片已经不存在的条目。"""

import json
import os

STICKERS = r'C:\Users\17604\qqbot\stickers'
TAGS = os.path.join(STICKERS, 'tags.json')


def main():
    rows = json.load(open(TAGS, encoding='utf-8'))
    keep, dropped = [], []
    for row in rows:
        path = os.path.join(STICKERS, row['slug'] + '.png')
        if os.path.exists(path):
            keep.append(row)
        else:
            dropped.append(row['slug'])
    if dropped:
        json.dump(keep, open(TAGS, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(f'保留 {len(keep)} 条，清掉 {len(dropped)} 条')
    if dropped:
        print('删除的 slug:', ', '.join(dropped[:40]))


if __name__ == '__main__':
    main()
