import json
import os

BASE = r'C:\Users\17604\qqbot\stickers\tags.json'
VLM = r'C:\Users\17604\qqbot\stickers\tags-vlm.json'

SCENE_MAP = {
    '开心': 'happy',
    '生气': 'angry',
    '委屈': 'sad',
    '害羞': 'flirt',
    '疑惑': 'confused',
    '累': 'tired',
    '梗': 'meme',
    '日常': 'casual',
}


def main():
    rows = json.load(open(BASE, encoding='utf-8'))
    vlm = {}
    if os.path.exists(VLM):
        vlm = json.load(open(VLM, encoding='utf-8'))
    merged = 0
    for row in rows:
        info = vlm.get(row['slug'])
        if not info:
            continue
        merged += 1
        tags = set(row.get('tags', []))
        for scene in info.get('scenes', []):
            mapped = SCENE_MAP.get(scene)
            if mapped:
                tags.add(mapped)
        row['tags'] = sorted(tags)
        if info.get('use'):
            row['use'] = info['use']
    json.dump(rows, open(BASE, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('merged', merged, 'of', len(rows))


if __name__ == '__main__':
    main()
