"""识海：把群聊里值得记的东西抽成节点 + 连边，自己衰减、自己合并。

数据：
  mindsea/nodes.json     节点 {id, kind, text, tags[], w, t, src}
  mindsea/edges.json     边   {a, b, w, t}
  mindsea/state.json     上次消化位置、统计

用法：
  python consolidate.py            # 消化增量
  python consolidate.py --status
  python consolidate.py --seed     # 忽略游标，从头啃最近 3000 条
"""

import glob
import json
import os
import re
import sys
import time
import urllib.request
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
MEM = r'C:\Users\17604\.dsh\qqbot-memory'
NODES = os.path.join(HERE, 'nodes.json')
EDGES = os.path.join(HERE, 'edges.json')
STATE = os.path.join(HERE, 'state.json')
KEYFILE = r'C:\Users\17604\qqbot\persona\.xiaomi-key'
API = 'https://api.xiaomimimo.com/v1/chat/completions'
MODEL = 'mimo-v2.6-flash'
SELF_ID = '572776234'

BATCH = 400          # 一次喂多少条聊天
MAX_NEW = 8          # 一次最多新增几个节点
DECAY = 0.97         # 每次消化全体衰减
SIM_MERGE = 0.72     # 相似度合并阈值
W_FLOOR = 0.12       # 低于这个权重的老节点会被遗忘
FORGET_DAYS = 21     # 超过这么多天且权重低，才算该忘


def key():
    try:
        return open(KEYFILE, encoding='utf-8-sig').read().strip()
    except Exception:  # noqa: BLE001
        return ''


def load(path, default):
    if not os.path.exists(path):
        return default
    try:
        return json.load(open(path, encoding='utf-8'))
    except Exception:  # noqa: BLE001
        return default


def save(path, data):
    tmp = path + '.tmp'
    json.dump(data, open(tmp, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    os.replace(tmp, path)


def norm(text):
    return re.sub(r'[\s\W_]+', '', text).lower()


def bigrams(text):
    t = norm(text)
    return {t[i:i + 2] for i in range(max(0, len(t) - 1))} or {t}


def similar(a, b, threshold=SIM_MERGE):
    ga, gb = bigrams(a), bigrams(b)
    if not ga or not gb:
        return False
    return len(ga & gb) / len(ga | gb) >= threshold


def read_increment(state, seed=False):
    files = sorted(glob.glob(os.path.join(MEM, 'group-*.jsonl')),
                   key=lambda p: os.path.getmtime(p), reverse=True)[:4]
    lines = []
    for path in files:
        name = os.path.basename(path)
        rows = []
        for line in open(path, encoding='utf-8'):
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except Exception:  # noqa: BLE001
                continue
        start = 0 if seed else int(state.get(name, max(0, len(rows) - BATCH)))
        if seed:
            start = max(0, len(rows) - 3000)
        for r in rows[start:]:
            text = str(r.get('x') or '').strip()
            if not text or str(r.get('u')) == SELF_ID:
                continue
            if text.startswith('[face') or text.startswith('[图片') or len(text) > 80:
                continue
            lines.append(f"{r.get('n', '?')}: {text}")
        state[name] = len(rows)
    return lines


def ask(text_lines):
    joined = '\n'.join(text_lines[-BATCH:])
    prompt = (
        '下面是QQ群聊天片段。请挑出**值得长期记住**的信息，最多 6 条，输出 JSON 数组，元素格式：\n'
        '{"kind":"person|meme|event|habit|fact","text":"一句话","tags":["相关人名或主题"]}\n'
        '标准：\n'
        '- person：某个群友的稳定特征/偏好/近况（如「某某在玩DNF，主玩白手」）\n'
        '- meme：群里在用的梗/黑话（如「他们管掉线叫尸体功能」）\n'
        '- event：一起发生过的事（如「周五晚上一起打团打到三点」）\n'
        '- habit：群的习惯（如「半夜聊游戏，早上人少」）\n'
        '- fact：其他客观事实\n'
        '不要记：寒暄、单条无意义消息、一次性的数字、骂人内容。\n'
        '宁少勿滥。没有值得记的就输出 []。\n\n' + joined
    )
    body = json.dumps({
        'model': MODEL,
        'messages': [
            {'role': 'system', 'content': '你是长期记忆整理员，只输出 JSON 数组，不要解释。'},
            {'role': 'user', 'content': prompt},
        ],
        'max_completion_tokens': 1600,
        'reasoning_effort': 'low',
        'temperature': 0.2,
    }).encode('utf-8')
    req = urllib.request.Request(API, data=body, headers={
        'Authorization': 'Bearer ' + key(), 'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=120) as resp:
        data = json.loads(resp.read().decode('utf-8'))
    content = (data['choices'][0]['message'].get('content') or '').strip()
    m = re.search(r'\[[\s\S]*\]', content)
    if not m:
        return []
    try:
        return json.loads(m.group(0))
    except Exception:  # noqa: BLE001
        return []


def backfill(window=BATCH, max_windows=40):
    """把历史聊天按窗倒着啃一遍，把识海养厚。"""
    nodes = load(NODES, [])
    edges = load(EDGES, [])
    files = sorted(glob.glob(os.path.join(MEM, 'group-*.jsonl')),
                   key=lambda p: os.path.getmtime(p), reverse=True)[:4]
    now = int(time.time() * 1000)
    added = merged = 0
    t0 = time.time()
    for path in files:
        rows = []
        for line in open(path, encoding='utf-8'):
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except Exception:  # noqa: BLE001
                continue
        lines = []
        for r in rows[-window * max_windows:]:
            text = str(r.get('x') or '').strip()
            if not text or str(r.get('u')) == SELF_ID:
                continue
            if text.startswith('[face') or text.startswith('[图片') or len(text) > 80:
                continue
            lines.append(f"{r.get('n', '?')}: {text}")
        windows = [lines[i:i + window] for i in range(0, len(lines), window)][:max_windows]
        for idx, chunk in enumerate(reversed(windows)):
            if len(chunk) < 60:
                continue
            raw = ask(chunk)
            for item in raw:
                text = str(item.get('text') or '').strip()
                tags = [str(t) for t in (item.get('tags') or [])][:5]
                if not text or len(text) > 60:
                    continue
                hit = next((n for n in nodes if similar(text, n['text'])), None)
                if hit is not None:
                    hit['w'] = round(min(6.0, hit['w'] + 0.3), 3)
                    hit['t'] = now
                    merged += 1
                    continue
                node = {'id': 'n' + str(len(nodes) + 1), 'kind': str(item.get('kind') or 'fact'),
                        'text': text, 'tags': tags, 'w': 1.0, 't': now, 'src': os.path.basename(path)}
                if node['kind'] not in ('person', 'meme', 'event', 'habit', 'fact'):
                    node['kind'] = 'fact'
                nodes.append(node)
                added += 1
                for other in nodes[:-1]:
                    if set(tags) & set(other.get('tags') or []):
                        edges.append({'a': node['id'], 'b': other['id'], 'w': 0.5, 't': now})
            save(NODES, nodes)
            save(EDGES, edges)
            print(f'  {os.path.basename(path)} {idx + 1}/{len(windows)}：节点 {len(nodes)}，耗时 {int(time.time() - t0)}s', flush=True)
    save(NODES, nodes)
    save(EDGES, edges)
    print(f'backfill 完成：新增 {added}，合并 {merged}，节点 {len(nodes)}，边 {len(edges)}')
    return 0


def main():
    if '--backfill' in sys.argv:
        return backfill()
    if '--backfill-fast' in sys.argv:
        return backfill(window=250, max_windows=12)
    state = load(STATE, {})
    nodes = load(NODES, [])
    edges = load(EDGES, [])
    seed = '--seed' in sys.argv

    if '--status' in sys.argv:
        kinds = Counter(n['kind'] for n in nodes)
        strong = [n for n in nodes if n['w'] >= 1.0]
        print(f'节点 {len(nodes)}（强 {len(strong)}）｜边 {len(edges)}｜类型 {dict(kinds)}')
        for n in sorted(nodes, key=lambda x: -x['w'])[:8]:
            print(f"  [{n['kind']}] w={n['w']:.2f} {n['text'][:40]}")
        return 0

    lines = read_increment(state, seed)
    print(f'新聊天 {len(lines)} 条')
    if len(lines) < 40 and not seed:
        print('太少，跳过')
        save(STATE, state)
        return 0

    raw = ask(lines) if lines else []
    print(f'模型抽出 {len(raw)} 条候选')

    now = int(time.time() * 1000)
    # 衰减 + 遗忘
    for n in nodes:
        n['w'] = round(n['w'] * DECAY, 4)
    before = len(nodes)
    nodes = [n for n in nodes if not (n['w'] < W_FLOOR and (now - n['t']) > FORGET_DAYS * 86400000)]
    forgot = before - len(nodes)

    added, merged = 0, 0
    for item in raw:
        text = str(item.get('text') or '').strip()
        kind = str(item.get('kind') or 'fact')
        tags = [str(t) for t in (item.get('tags') or [])][:5]
        if not text or len(text) > 60:
            continue
        hit = next((n for n in nodes if similar(text, n['text'])), None)
        if hit is not None:
            hit['w'] = round(min(5.0, hit['w'] + 0.35), 3)
            hit['t'] = now
            merged += 1
            continue
        node = {
            'id': 'n' + str(len(nodes) + added + 1),
            'kind': kind if kind in ('person', 'meme', 'event', 'habit', 'fact') else 'fact',
            'text': text,
            'tags': tags,
            'w': 1.0,
            't': now,
            'src': 'chat',
        }
        nodes.append(node)
        added += 1
        # 连边：跟同期新增/已有的共享 tags 的节点连
        for other in nodes[:-1]:
            shared = set(tags) & set(other.get('tags') or [])
            if shared:
                edges.append({'a': node['id'], 'b': other['id'], 'w': round(0.4 + 0.2 * len(shared), 2), 't': now})

    # 边衰减 + 去重（同一对只留一根，权重累加）
    best = {}
    for e in edges:
        pair = tuple(sorted([e['a'], e['b']]))
        e['w'] = round(e['w'] * DECAY, 3)
        cur = best.get(pair)
        if cur is None or e['w'] > cur['w']:
            best[pair] = e
    edges = [e for e in best.values() if e['w'] >= 0.15]

    save(NODES, nodes)
    save(EDGES, edges)
    save(STATE, state)

    kinds = Counter(n['kind'] for n in nodes)
    print(f'新增 {added}，合并 {merged}，遗忘 {forgot}｜现有节点 {len(nodes)}，边 {len(edges)}，类型 {dict(kinds)}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
