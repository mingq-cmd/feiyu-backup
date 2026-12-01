"""给收来的 q*.png 打标签，非表情包的剔除。"""

import base64
import json
import os
import re
import urllib.request
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
TAGS = os.path.join(HERE, 'tags.json')
CRED = os.path.expanduser('~/.dsh/.credentials.yaml')
API = 'https://api.xiaomimimo.com/v1/chat/completions'
MODEL = 'mimo-v2.6-flash'
SCENES = '开心,生气,委屈,害羞,疑惑,累,梗,日常'


def api_key():
    with open(CRED, encoding='utf-8') as fh:
        for line in fh:
            if line.strip().startswith('XIAOMI_API_KEY:'):
                return line.split(':', 1)[1].strip()
    return ''


def tag_one(path, key):
    b64 = base64.b64encode(open(path, 'rb').read()).decode()
    prompt = (
        '判断这张图能不能当聊天表情包用。能的话：用一句话说它表达什么（15字内），并从 '
        + SCENES + ' 里选1-2个。不能（截图/广告/纯文字/无关照片）就回 {"sticker": false}。'
        '只输出 JSON：{"sticker":true,"use":"...","scenes":["..."]}'
    )
    body = json.dumps({
        'model': MODEL,
        'messages': [
            {'role': 'system', 'content': '你是表情包标注员，只输出 JSON。'},
            {'role': 'user', 'content': [
                {'type': 'image_url', 'image_url': {'url': 'data:image/png;base64,' + b64}},
                {'type': 'text', 'text': prompt},
            ]},
        ],
        'max_completion_tokens': 700,
        'reasoning_effort': 'low',
        'temperature': 0.2,
    }).encode('utf-8')
    req = urllib.request.Request(API, data=body, headers={
        'Authorization': 'Bearer ' + key, 'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=120) as resp:
        data = json.loads(resp.read().decode('utf-8'))
    content = (data['choices'][0]['message'].get('content') or '').strip()
    m = re.search(r'\{[\s\S]*\}', content)
    if not m:
        return None
    try:
        return json.loads(m.group(0))
    except Exception:  # noqa: BLE001
        return None


def main():
    key = api_key()
    rows = json.load(open(TAGS, encoding='utf-8'))
    known = {r['slug'] for r in rows}
    files = sorted(f for f in os.listdir(HERE) if re.match(r'q\d+\.png$', f))
    results = {}
    lock = __import__('threading').Lock()

    def work(name):
        try:
            res = tag_one(os.path.join(HERE, name), key)
        except Exception as exc:  # noqa: BLE001
            print('err', name, str(exc)[:60])
            return
        with lock:
            results[name] = res

    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(work, files))

    added = 0
    for name, res in sorted(results.items()):
        if not res or res.get('sticker') is False:
            continue
        slug = name[:-4]
        if slug in known:
            continue
        scenes_map = {'开心': 'happy', '生气': 'angry', '委屈': 'sad', '害羞': 'flirt',
                      '疑惑': 'confused', '累': 'tired', '梗': 'meme', '日常': 'casual'}
        tags = sorted({scenes_map[s] for s in res.get('scenes', []) if s in scenes_map} or {'casual'})
        rows.append({'slug': slug, 'name': res.get('use', '')[:30], 'where': 'B站收集',
                     'tags': tags, 'use': res.get('use', '')[:40]})
        added += 1
    json.dump(rows, open(TAGS, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    rejected = [n for n, r in results.items() if not r or r.get('sticker') is False]
    print('added', added, 'rejected', len(rejected))
    for name in rejected[:10]:
        print('  reject', name)


if __name__ == '__main__':
    main()
