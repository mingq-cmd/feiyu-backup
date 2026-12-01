import json
import os
import re

INDEX = r'C:\Users\17604\qqbot\stickers\INDEX.md'
OUT = r'C:\Users\17604\qqbot\stickers\tags.json'

RULES = [
    ('happy', ['开心', '高兴', '笑', '乐', '得意', '赞', '好耶', '卖萌', '可爱', '摸肚', '吃饱', '饱饱', '强', '棒', '庆祝', '耶']),
    ('angry', ['生气', '怒', '怼', '骂', '鄙视', '嫌弃', '嘲讽', '威胁', '凶', '凶恶', '滚']),
    ('sad', ['委屈', '哭', '难过', '可怜', '破防', '伤心', '自闭', '求饶', '叹气']),
    ('flirt', ['害羞', '心动', '比心', '亲', '贴贴', '撩', '色', '喜欢', '表白']),
    ('confused', ['疑惑', '问号', '震惊', '啊这', '不懂', '懵', '懵逼', '啥', '呃']),
    ('tired', ['睡', '累', '瘫', '白饭', '摸鱼', '摆烂', '打瞌睡', '困', '躺']),
    ('meme', ['典', '急了', '绷', '6', '破防', '乐', '无语', '敷衍', '神了', '确实']),
]


def pick_tags(name):
    tags = set()
    for tag, words in RULES:
        for w in words:
            if w in name:
                tags.add(tag)
                break
    if not tags:
        tags.add('casual')
    return sorted(tags)


def main():
    rows = []
    with open(INDEX, encoding='utf-8') as fh:
        for line in fh:
            m = re.match(r'\|\s*(m\d+)\s*\|\s*([^|]+?)\s*\|\s*([^|]*?)\s*\|', line)
            if not m:
                continue
            slug, name, where = m.group(1), m.group(2).strip(), m.group(3).strip()
            rows.append({'slug': slug, 'name': name, 'where': where, 'tags': pick_tags(name)})
    with open(OUT, 'w', encoding='utf-8') as fh:
        json.dump(rows, fh, ensure_ascii=False, indent=1)
    print('tagged', len(rows))
    from collections import Counter
    c = Counter(t for r in rows for t in r['tags'])
    print(dict(c))


if __name__ == '__main__':
    main()
