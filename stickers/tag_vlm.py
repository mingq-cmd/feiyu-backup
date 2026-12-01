"""用视觉模型给 227 张表情包打标签（情绪 + 场合 + 一句话用途）。

输出：stickers/tags-vlm.json  →  { "m124": {"mood": "...", "scenes": ["..."], "use": "..."} }
"""

import base64
import json
import os
import re
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor

STICKERS = r'C:\Users\17604\qqbot\stickers'
OUT = os.path.join(STICKERS, 'tags-vlm.json')
CRED = os.path.expanduser('~/.dsh/.credentials.yaml')
API = 'https://api.xiaomimimo.com/v1/chat/completions'
MODEL = 'mimo-v2.6-flash'
SCENES = '开心,生气,委屈,害羞,疑惑,累,梗,日常'

SYSTEM = '你是表情包标注员。只输出一行 JSON，不要解释。'


def api_key():
    with open(CRED, encoding='utf-8') as fh:
        for line in fh:
            if line.strip().startswith('XIAOMI_API_KEY:'):
                return line.split(':', 1)[1].strip()
    return ''


def load_done():
    if not os.path.exists(OUT):
        return {}
    try:
        with open(OUT, encoding='utf-8') as fh:
            return json.load(fh)
    except Exception:  # noqa: BLE001
        return {}


def tag_one(slug, path, key):
    b64 = base64.b64encode(open(path, 'rb').read()).decode()
    prompt = (
        '这张表情包：用一句话说它表达什么（15字内），并从这些标签里选 1-2 个：'
        + SCENES +
        '。输出 JSON：{"use":"...","scenes":["..."]}'
    )
    body = json.dumps({
        'model': MODEL,
        'messages': [
            {'role': 'system', 'content': SYSTEM},
            {'role': 'user', 'content': [
                {'type': 'image_url', 'image_url': {'url': 'data:image/png;base64,' + b64}},
                {'type': 'text', 'text': prompt},
            ]},
        ],
        'max_completion_tokens': 800,
        'reasoning_effort': 'low',
        'temperature': 0.2,
    }).encode('utf-8')
    req = urllib.request.Request(API, data=body, headers={
        'Authorization': 'Bearer ' + key,
        'Content-Type': 'application/json',
    })
    with urllib.request.urlopen(req, timeout=120) as resp:
        data = json.loads(resp.read().decode('utf-8'))
    content = (data['choices'][0]['message'].get('content') or '').strip()
    match = re.search(r'\{[\s\S]*\}', content)
    if match:
        try:
            return json.loads(match.group(0))
        except Exception:  # noqa: BLE001
            pass
    # 兜底：模型用散文回答时，从文字里猜标签
    if not content:
        return None
    guess = [s for s in ['开心', '生气', '委屈', '害羞', '疑惑', '累', '梗', '日常'] if s in content]
    return {'use': content[:30], 'scenes': guess[:2] or ['日常']}


def main():
    key = api_key()
    if not key:
        print('no key')
        return 1
    files = sorted(f for f in os.listdir(STICKERS) if re.match(r'm\d+\.png$', f))
    done = load_done()
    todo = [f for f in files if f[:-4] not in done]
    print(f'total {len(files)}, done {len(done)}, todo {len(todo)}')
    lock = __import__('threading').Lock()

    def work(name):
        slug = name[:-4]
        try:
            result = tag_one(slug, os.path.join(STICKERS, name), key)
            if result is None:
                import time as _t; _t.sleep(1)
                result = tag_one(slug, os.path.join(STICKERS, name), key)
        except Exception as exc:  # noqa: BLE001
            result = None
            print('err', slug, str(exc)[:80])
        if result is not None:
            with lock:
                done[slug] = {
                    'use': str(result.get('use', ''))[:40],
                    'scenes': [str(x) for x in result.get('scenes', [])][:2],
                }
        with lock:
            with open(OUT, 'w', encoding='utf-8') as fh:
                json.dump(done, fh, ensure_ascii=False, indent=1)
        return slug

    start = time.time()
    with ThreadPoolExecutor(max_workers=5) as pool:
        list(pool.map(work, todo))
    print(f'done in {int(time.time() - start)}s, tagged {len(done)}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
