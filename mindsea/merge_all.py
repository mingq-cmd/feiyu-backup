"""把所有记忆库并进识海。

来源：
  1. feiyu-diary/diary/*.jsonl        日记（长文按句切）
  2. qqbot-memory/*.summary.jsonl     群聊摘要（按条切）
  3. qqbot-memory/profiles/*.md       人物画像（按字段切，带昵称标签）
  4. persona/persona-notes.md         自己琢磨的人设
  5. persona/chat-style.md            群聊里学到的说话方式
  6. browse/journal.md                见闻（看自己/看比赛）
  7. memes-live/memes.md              热梗库
  8. dsh-living-memory/memory.sqlite3 知识库（跳过巡检哨的重复 todo）

用法：
  python merge_all.py --dry-run    # 只统计
  python merge_all.py             # 真写（自动备份）
"""

import glob
import json
import os
import re
import sqlite3
import time

HERE = os.path.dirname(os.path.abspath(__file__))
NODES = os.path.join(HERE, 'nodes.json')
EDGES = os.path.join(HERE, 'edges.json')
MEM = r'C:\Users\17604\.dsh\qqbot-memory'
DIARY = r'C:\Users\17604\.dsh\feiyu-diary\diary'
PERSONA = r'C:\Users\17604\qqbot\persona'
JOURNAL = r'C:\Users\17604\qqbot\browse\journal.md'
MEMES = r'C:\Users\17604\qqbot\memes-live\memes.md'
LIVING_DB = r'C:\Users\17604\.dsh\dsh-living-memory\memory.sqlite3'

MAX_NODE_CHARS = 60
SIM_MERGE = 0.75
MAX_TOTAL = 4000


def norm(text):
    return re.sub(r'[\s\W_]+', '', text).lower()


def bigrams(text):
    t = norm(text)
    return {t[i:i + 2] for i in range(max(0, len(t) - 1))} or {t}


def similar(a, b):
    ga, gb = bigrams(a), bigrams(b)
    if not ga or not gb:
        return False
    return len(ga & gb) / len(ga | gb) >= SIM_MERGE


def clip(text, limit=MAX_NODE_CHARS):
    text = re.sub(r'\s+', ' ', str(text)).strip()
    return text if len(text) <= limit else text[:limit - 1] + '…'


def nickname_map():
    """从群聊日志里抄一份 QQ→昵称。"""
    names = {}
    for path in glob.glob(os.path.join(MEM, 'group-*.jsonl')):
        try:
            for line in open(path, encoding='utf-8'):
                try:
                    item = json.loads(line)
                except Exception:  # noqa: BLE001
                    continue
                uid = str(item.get('u') or '')
                name = str(item.get('n') or '').strip()
                if uid and name:
                    names[uid] = name
        except Exception:  # noqa: BLE001
            continue
    return names


def split_sentences(text):
    parts = re.split(r'[。；;！!？?\n]+', str(text))
    return [clip(p) for p in parts if len(p.strip()) >= 12]


def load_diary():
    out = []
    for path in glob.glob(os.path.join(DIARY, '*.jsonl')):
        for line in open(path, encoding='utf-8'):
            try:
                item = json.loads(line)
            except Exception:  # noqa: BLE001
                continue
            text = str(item.get('text') or '')
            when = str(item.get('date') or '')
            kind = 'event' if item.get('kind') in ('win', 'event', 'todo') else 'fact'
            for sentence in split_sentences(text)[:3]:
                out.append((kind, sentence, ['日记'], when))
    return out


def load_summaries():
    out = []
    for path in glob.glob(os.path.join(MEM, '*.summary.jsonl')):
        group = re.search(r'group-(\d+)', os.path.basename(path))
        tag = f'群{group.group(1)}' if group else '摘要'
        for line in open(path, encoding='utf-8'):
            try:
                item = json.loads(line)
            except Exception:  # noqa: BLE001
                continue
            for piece in re.split(r'\n+', str(item.get('x') or '')):
                piece = re.sub(r'^\s*\d+[.、]\s*', '', piece).strip()
                if len(piece) >= 8:
                    out.append(('event', clip(piece), [tag], str(item.get('t') or '')))
    return out


def load_profiles(names):
    out = []
    for path in glob.glob(os.path.join(MEM, 'profiles', '*.md')):
        uid = os.path.splitext(os.path.basename(path))[0]
        name = names.get(uid, uid)
        tags = [name, f'QQ{uid}']
        text = open(path, encoding='utf-8').read()
        for field in re.split(r'[\n]+', text):
            field = field.strip().lstrip('-*').strip()
            if len(field) >= 12:
                out.append(('person', clip(f'{name}：{field}'), tags, ''))
    return out


def load_notes():
    out = []
    for path, kind, tag in ((os.path.join(PERSONA, 'persona-notes.md'), 'habit', '人设'),
                            (os.path.join(PERSONA, 'chat-style.md'), 'habit', '群聊习惯')):
        if not os.path.exists(path):
            continue
        for line in open(path, encoding='utf-8'):
            line = line.strip()
            if line.startswith('- '):
                out.append((kind, clip(line[2:]), [tag], ''))
    return out


def load_journal():
    out = []
    if not os.path.exists(JOURNAL):
        return out
    for line in open(JOURNAL, encoding='utf-8'):
        line = line.strip()
        if '[看自己]' in line or '[看比赛]' in line:
            m = re.match(r'(\d{2}-\d{2} \d{2}:\d{2})\s*\[([^\]]+)\]\s*(.+)', line)
            if not m:
                continue
            out.append(('event', clip(f'{m.group(2)}：{m.group(3)}'), ['见闻'], m.group(1)))
    return out


def load_memes():
    out = []
    if not os.path.exists(MEMES):
        return out
    for line in open(MEMES, encoding='utf-8'):
        line = line.strip()
        if line.startswith('- ') and '：' in line:
            out.append(('meme', clip(line[2:]), ['梗库'], ''))
    return out


def load_living():
    out = []
    if not os.path.exists(LIVING_DB):
        return out
    try:
        con = sqlite3.connect(f'file:{LIVING_DB}?mode=ro', uri=True)
        cur = con.cursor()
        cur.execute("select type, title, content, source, space from memories where status != 'aged'")
        for kind, title, content, source, space in cur.fetchall():
            if str(source or '').startswith('patrol-sentinel'):
                continue
            text = str(title or content or '').strip()
            if len(text) >= 8:
                out.append(('fact', clip(text), [str(space or '知识库')], ''))
        con.close()
    except Exception as exc:  # noqa: BLE001
        print('living-memory 读取失败', str(exc)[:60])
    return out


def main():
    dry = '--dry-run' in os.sys.argv
    nodes = json.load(open(NODES, encoding='utf-8')) if os.path.exists(NODES) else []
    edges = json.load(open(EDGES, encoding='utf-8')) if os.path.exists(EDGES) else []
    before = len(nodes)
    names = nickname_map()

    sources = {
        '日记': load_diary(),
        '摘要': load_summaries(),
        '画像': load_profiles(names),
        '笔记': load_notes(),
        '见闻': load_journal(),
        '梗库': load_memes(),
        '知识库': load_living(),
    }

    added = 0
    merged = 0
    report = {}
    for label, rows in sources.items():
        a = m = 0
        for kind, text, tags, when in rows:
            if not text:
                continue
            hit = next((n for n in nodes if similar(text, n['text'])), None)
            if hit is not None:
                hit['w'] = round(min(8.0, float(hit.get('w', 1)) + 0.2), 3)
                for tag in tags:
                    if tag not in hit.setdefault('tags', []):
                        hit['tags'].append(tag)
                m += 1
                continue
            node = {
                'id': 'n' + str(len(nodes) + 1),
                'kind': kind if kind in ('person', 'meme', 'event', 'habit', 'fact') else 'fact',
                'text': clip(text),
                'tags': tags[:4],
                'w': 1.0,
                't': int(time.time() * 1000),
                'src': label,
            }
            if when:
                node['at'] = when
            nodes.append(node)
            a += 1
        report[label] = (a, m, len(rows))
        added += a
        merged += m

    # 按共享标签补边：热门标签（比如同一个群）不算强联系，按稀有度加权，每个节点最多 8 根
    tag_index = {}
    for node in nodes:
        for tag in node.get('tags') or []:
            tag_index.setdefault(tag, []).append(node['id'])
    tag_weight = {tag: 1.0 / (1.0 + len(ids) / 20.0) for tag, ids in tag_index.items()}

    by_id = {node['id']: node for node in nodes}
    new_edges = 0
    now_ms = int(time.time() * 1000)
    for node in nodes:
        scores = {}
        for tag in node.get('tags') or []:
            weight = tag_weight.get(tag, 0)
            for other_id in tag_index.get(tag, []):
                if other_id == node['id']:
                    continue
                scores[other_id] = scores.get(other_id, 0) + weight
        for other_id, score in sorted(scores.items(), key=lambda kv: -kv[1])[:8]:
            edges.append({'a': node['id'], 'b': other_id, 'w': round(0.3 + min(0.6, score), 2), 't': now_ms})
            new_edges += 1

    # 边去重（保留权重最高的那根）
    best = {}
    for edge in edges:
        key = tuple(sorted([edge['a'], edge['b']]))
        if key[0] == key[1]:
            continue
        if key not in best or edge.get('w', 0) > best[key].get('w', 0):
            best[key] = edge
    edges = list(best.values())

    if len(nodes) > MAX_TOTAL:
        nodes.sort(key=lambda n: (-float(n.get('w', 1)), -int(n.get('t', 0))))
        keep = {n['id'] for n in nodes[:MAX_TOTAL]}
        nodes = [n for n in nodes if n['id'] in keep]
        edges = [e for e in edges if e['a'] in keep and e['b'] in keep]

    print(f'来源统计（新增/合并/读取）:')
    for label, (a, m, total) in report.items():
        print(f'  {label:<6} 新增 {a:4d}  合并 {m:4d}  读取 {total:4d}')
    print(f'节点 {before} -> {len(nodes)}（+{added}，合并 {merged}），边 {len(edges)}（新增 {new_edges}）')

    if dry:
        print('dry-run，不写盘')
        return 0

    stamp = time.strftime('%Y%m%d-%H%M%S')
    for path, data in ((NODES, nodes), (EDGES, edges)):
        if os.path.exists(path):
            os.replace(path, f'{path}.bak-{stamp}')
    json.dump(nodes, open(NODES, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    json.dump(edges, open(EDGES, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(f'已写入，备份后缀 .bak-{stamp}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
