"""给缺索引的几张图补标签（q095 / q121）。"""

import base64
import json
import os
import re
import urllib.request

D = r'C:\Users\17604\qqbot\stickers'
TAGS = os.path.join(D, 'tags.json')
KEYFILE = r'C:\Users\17604\qqbot\persona\.xiaomi-key'
TARGETS = ['q095', 'q121']
SCENE_MAP = {'开心': 'happy', '生气': 'angry', '委屈': 'sad', '害羞': 'flirt',
             '疑惑': 'confused', '累': 'tired', '梗': 'meme', '日常': 'casual'}


def key():
    return open(KEYFILE, encoding='utf-8-sig').read().strip()


def tag(path):
    b64 = base64.b64encode(open(path, 'rb').read()).decode()
    prompt = ('判断这张图能不能当聊天表情包。能的话给：一句 15 字内的用途，'
              '再从 开心,生气,委屈,害羞,疑惑,累,梗,日常 里选 1-2 个。'
              '只输出 JSON：{"sticker":true,"use":"...","scenes":["..."]}')
    body = json.dumps({
        'model': 'mimo-v2.6-flash',
        'messages': [{'role': 'user', 'content': [
            {'type': 'image_url', 'image_url': {'url': 'data:image/png;base64,' + b64}},
            {'type': 'text', 'text': prompt},
        ]}],
        'max_completion_tokens': 1200,
        'reasoning_effort': 'low',
    }).encode('utf-8')
    req = urllib.request.Request('https://api.xiaomimimo.com/v1/chat/completions', data=body,
                                 headers={'Authorization': 'Bearer ' + key(), 'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=120) as resp:
        data = json.loads(resp.read().decode('utf-8'))
    text = (data['choices'][0]['message'].get('content') or '').strip()
    m = re.search(r'\{[\s\S]*\}', text)
    return json.loads(m.group(0)) if m else None


def main():
    rows = json.load(open(TAGS, encoding='utf-8'))
    have = {r['slug'] for r in rows}
    for slug in TARGETS:
        if slug in have:
            print('已有', slug)
            continue
        path = os.path.join(D, slug + '.png')
        if not os.path.exists(path):
            print('缺文件', slug)
            continue
        info = tag(path)
        if not info or info.get('sticker') is False:
            print('判定不是表情包', slug, info)
            continue
        tags = sorted({SCENE_MAP[s] for s in info.get('scenes', []) if s in SCENE_MAP} or {'casual'})
        rows.append({'slug': slug, 'name': info.get('use', '')[:20], 'where': 'B站收集',
                     'tags': tags, 'use': info.get('use', '')[:40]})
        print('补充', slug, info.get('use'), tags)
    json.dump(rows, open(TAGS, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('索引现在', len(rows), '条')


if __name__ == '__main__':
    main()
