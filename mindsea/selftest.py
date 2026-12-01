"""识海自检：用几个查询验证召回是否合理（不依赖机器人进程）。"""

import json
import math
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
NODES = os.path.join(HERE, 'nodes.json')
EDGES = os.path.join(HERE, 'edges.json')


def grams(text):
    clean = re.sub(r'[\s\W_]+', '', str(text or '')).lower()
    out = {clean[i:i + 2] for i in range(max(0, len(clean) - 1))}
    if not out and clean:
        out.add(clean)
    return out


def coverage(query, target):
    if not query:
        return 0.0
    return sum(1 for g in query if g in target) / len(query)


def recall(text, nodes, edges, limit=4):
    query = grams(text)
    now = max((n['t'] for n in nodes), default=0)
    scored = []
    for node in nodes:
        target = grams(node['text'] + ' ' + ' '.join(node.get('tags') or []))
        overlap = coverage(query, target)
        if overlap <= 0.12:
            continue
        age = max(0.0, (now - node.get('t', now)) / 86400000)
        recency = math.exp(-age / 14)
        weight = min(1.0, node.get('w', 1) / 2)
        scored.append((0.6 * overlap + 0.22 * recency + 0.18 * weight, node, overlap))
    scored.sort(key=lambda x: -x[0])
    top = scored[:limit]
    lines = [f"{n['text']}  (score {s:.2f}, overlap {o:.2f})" for s, n, o in top]
    if top:
        node = top[0][1]
        linked = sorted([e for e in edges if e['a'] == node['id'] or e['b'] == node['id']],
                        key=lambda e: -e.get('w', 0))
        if linked:
            other_id = linked[0]['b'] if linked[0]['a'] == node['id'] else linked[0]['a']
            for cand in nodes:
                if cand['id'] == other_id:
                    lines.append(f"联想 → {cand['text']}")
                    break
    return lines


def main():
    nodes = json.load(open(NODES, encoding='utf-8')) if os.path.exists(NODES) else []
    edges = json.load(open(EDGES, encoding='utf-8')) if os.path.exists(EDGES) else []
    print(f'识海：节点 {len(nodes)}，边 {len(edges)}\n')
    queries = ['v叔 产粥', '华为 卡', '三角洲 账号', '烧烤 涨价', '我中午吃什么'] if len(sys.argv) < 2 else sys.argv[1:]
    for q in queries:
        print(f'查「{q}」:')
        lines = recall(q, nodes, edges)
        if not lines:
            print('  （没翻到）')
        for line in lines:
            print('  -', line)
        print()


if __name__ == '__main__':
    main()
