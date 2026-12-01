"""定期补热梗：抓热榜 → 让模型提炼新梗 → 追加进 memes.md。

用法：python refresh.py [--dry-run]
依赖：~/.dsh/.credentials.yaml 里的 XIAOMI_API_KEY（MiMo）。
"""

import argparse
import json
import os
import re
import sys
import urllib.parse
import urllib.request
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
MEMES = os.path.join(HERE, 'memes.md')
CANDIDATES = os.path.join(HERE, 'candidates.txt')
LOG = os.path.join(HERE, 'refresh.log')
CRED = os.path.expanduser('~/.dsh/.credentials.yaml')
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36'
API = 'https://api.xiaomimimo.com/v1/chat/completions'
MODEL = 'mimo-v2.6-flash'


def log(msg):
    with open(LOG, 'a', encoding='utf-8') as fh:
        fh.write(f"{datetime.now().strftime('%m-%d %H:%M:%S')} {msg}\n")


def get(url, headers=None, data=None, timeout=25):
    req = urllib.request.Request(url, data=data, headers={'User-Agent': UA, **(headers or {})})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode('utf-8', errors='ignore')


def fetch_bili():
    try:
        raw = get('https://api.bilibili.com/x/web-interface/popular?ps=50&pn=1',
                  {'Referer': 'https://www.bilibili.com/'})
        data = json.loads(raw)
        return [v.get('title', '') for v in data.get('data', {}).get('list', [])]
    except Exception as exc:  # noqa: BLE001
        log(f'bili err {exc}')
        return []


def fetch_douyin():
    try:
        raw = get('https://www.douyin.com/aweme/v1/web/hot/search/list/?device_platform=webapp&aid=6383&channel=channel_pc_web&detail_list=1',
                  {'Referer': 'https://www.douyin.com/'})
        data = json.loads(raw)
        return [x.get('word', '') for x in data.get('data', {}).get('word_list', [])[:40]]
    except Exception as exc:  # noqa: BLE001
        log(f'douyin err {exc}')
        return []


def fetch_baidu():
    try:
        raw = get('https://top.baidu.com/api/board?platform=wise&tab=realtime',
                  {'Referer': 'https://top.baidu.com/'})
        return list(dict.fromkeys(re.findall(r'"word":"([^"]{3,30})"', raw)))[:40]
    except Exception as exc:  # noqa: BLE001
        log(f'baidu err {exc}')
        return []


def api_key():
    try:
        with open(CRED, encoding='utf-8') as fh:
            for line in fh:
                if line.strip().startswith('XIAOMI_API_KEY:'):
                    return line.split(':', 1)[1].strip()
    except Exception:  # noqa: BLE001
        pass
    return ''


def existing_memes():
    out = []
    if not os.path.exists(MEMES):
        return out
    with open(MEMES, encoding='utf-8') as fh:
        for line in fh:
            line = line.strip()
            if line.startswith('- '):
                out.append(line[2:].split('：')[0].strip())
    return out


def call_llm(prompt, key):
    body = json.dumps({
        'model': MODEL,
        'messages': [
            {'role': 'system', 'content': '你是中文网络流行语编辑。只输出 JSON 数组本身，不要任何解释、不要代码围栏、不要前后缀。'},
            {'role': 'user', 'content': prompt},
        ],
        'temperature': 0.4,
        'max_completion_tokens': 4000,
        'reasoning_effort': 'low',
    }).encode('utf-8')
    req = urllib.request.Request(API, data=body, headers={
        'Authorization': f'Bearer {key}',
        'Content-Type': 'application/json',
    })
    with urllib.request.urlopen(req, timeout=90) as resp:
        data = json.loads(resp.read().decode('utf-8'))
    choice = data['choices'][0]
    content = choice['message'].get('content') or ''
    if not content:
        log('empty content, raw keys=' + ','.join(data.keys()) + ' finish=' + str(choice.get('finish_reason')))
    return content


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--signals-only', action='store_true')
    args = ap.parse_args()

    signals = []
    signals += [f'B站热门：{t}' for t in fetch_bili()[:25]]
    signals += [f'抖音热榜：{w}' for w in fetch_douyin()[:25]]
    signals += [f'百度热搜：{w}' for w in fetch_baidu()[:25]]
    if not signals:
        log('没有抓到任何热榜信号')
        print('no signals')
        return 1
    with open(CANDIDATES, 'w', encoding='utf-8') as fh:
        fh.write('# 候选热词（%s）\n' % datetime.now().strftime('%Y-%m-%d %H:%M'))
        fh.write('\n'.join(signals))

    if args.signals_only:
        log('signals only, %d 条' % len(signals))
        print('signals %d' % len(signals))
        return 0

    key = api_key()
    if not key:
        log('缺少 XIAOMI_API_KEY，只写了 candidates.txt')
        print('no key')
        return 2

    known = existing_memes()
    prompt = (
        '下面是当前热榜信号，以及我已经收录的梗名。\n'
        '请从热榜里识别出「确实在网络上流行、能当谈资用的中文网络梗」，'
        '补充我没收录的新梗，最多 6 条。\n'
        '每条格式：{"meme": "梗本身", "explain": "一句话解释（20字内）", "scene": "什么时候用（10字内）"}\n'
        '只输出 JSON 数组，不要多余文字。不要收录：人名、赛事名、纯新闻事件、广告词、地域黑、性别对立类梗。\n\n'
        '已收录：' + '、'.join(known[:80]) + '\n\n'
        '热榜信号：\n' + '\n'.join(signals[:70])
    )
    try:
        raw = call_llm(prompt, key)
    except Exception as exc:  # noqa: BLE001
        log(f'llm err {exc}')
        print('llm failed')
        return 3
    match = re.search(r'\[[\s\S]*\]', raw)
    if not match:
        log(f'no json in reply: {raw[:120]}')
        print('bad reply')
        return 4
    try:
        items = json.loads(match.group(0))
    except Exception as exc:  # noqa: BLE001
        log(f'json err {exc}')
        print('bad json')
        return 5

    known_set = {x.lower() for x in known}
    added = []
    for item in items:
        meme = str(item.get('meme', '')).strip()
        explain = str(item.get('explain', '')).strip()
        scene = str(item.get('scene', '')).strip()
        if not meme or not explain:
            continue
        if meme.lower() in known_set:
            continue
        known_set.add(meme.lower())
        added.append(f'- {meme}：{explain}（{scene}）' if scene else f'- {meme}：{explain}')

    if not added:
        log('没有新梗')
        print('nothing new')
        return 0
    if args.dry_run:
        print('\n'.join(added))
        return 0
    with open(MEMES, 'a', encoding='utf-8') as fh:
        fh.write(f"\n## 自动补充（{datetime.now().strftime('%Y-%m-%d')}）\n\n")
        fh.write('\n'.join(added) + '\n')
    log(f'added {len(added)}: ' + ' / '.join(a[2:12] for a in added))
    print(f'added {len(added)}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
