"""自动体检：把最近的机器人回复拿去打分，找出跑题/敷衍/像 AI 的，总结成教训。

用法：
  python audit_replies.py --pairs 120            # 抽查并出报告
  python audit_replies.py --pairs 120 --rules    # 顺便沉淀成教训规则

产出：
  training/audit-latest.json   逐条结论
  training/audit.md            人看的报告
"""

import argparse
import glob
import json
import os
import re
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
MEM = r'C:\Users\17604\.dsh\qqbot-memory'
LESSONS = r'C:\Users\17604\qqbot\persona\lessons.md'
KEYFILE = r'C:\Users\17604\qqbot\persona\.xiaomi-key'
API = 'https://api.xiaomimimo.com/v1/chat/completions'
MODEL = 'mimo-v2.6-flash'
BATCH = 8

RUBRIC = (
    '你要评估一个 QQ 群聊机器人（网名大鱼/小肥鱼，贴吧语感，短句）的回复质量。\n'
    '对每一组「对方说 → 它回」给一个判定，只能选：\n'
    'ok（接得上、像人话）\n'
    'off_topic（答非所问、没接住对方的话）\n'
    'vague（空泛没信息，比如"确实""还行"却没有内容）\n'
    'ai_smell（像客服/AI，说教、总结、给建议、书面语）\n'
    'cold（在对方需要回应时只丢一个敷衍的词）\n'
    '输出 JSON 数组：[{"i":序号,"v":"判定","why":"15字内"}]，不要解释。\n\n'
)


def key():
    try:
        return open(KEYFILE, encoding='utf-8-sig').read().strip()
    except Exception:  # noqa: BLE001
        return ''


def load_pairs(limit):
    pairs = []
    for path in glob.glob(os.path.join(MEM, 'group-*.jsonl')):
        group = re.search(r'group-(\d+)', os.path.basename(path))
        name = group.group(1) if group else '?'
        rows = []
        for line in open(path, encoding='utf-8'):
            try:
                rows.append(json.loads(line))
            except Exception:  # noqa: BLE001
                continue
        rows.sort(key=lambda r: int(float(r.get('t') or 0)))
        for i, row in enumerate(rows):
            is_self = str(row.get('u')) == 'self' or str(row.get('n')) == '我'
            if not is_self:
                continue
            text = str(row.get('x') or '').strip()
            if len(text) < 2 or text.startswith('[图片'):
                continue
            ctx = []
            for j in range(i - 1, max(-1, i - 4), -1):
                prev = rows[j]
                if str(prev.get('u')) == 'self':
                    continue
                ctx.append(f"{prev.get('n', '?')[:8]}: {str(prev.get('x') or '')[:40]}")
            if not ctx:
                continue
            pairs.append({
                'group': name,
                't': int(float(row.get('t') or 0)),
                'ctx': ' / '.join(reversed(ctx))[-90:],
                'reply': text[:60],
            })
    pairs.sort(key=lambda p: -p['t'])
    return pairs[:limit]


def ask_batch(api_key, batch):
    lines = []
    for i, pair in enumerate(batch, 1):
        lines.append(f'{i}. 对方说：{pair["ctx"]}\n   它回：{pair["reply"]}')
    body = json.dumps({
        'model': MODEL,
        'messages': [
            {'role': 'system', 'content': '你是对话质量评审，只输出 JSON 数组。'},
            {'role': 'user', 'content': RUBRIC + '\n'.join(lines)},
        ],
        'max_completion_tokens': 2000,
        'reasoning_effort': 'low',
        'temperature': 0.1,
    }).encode('utf-8')
    req = urllib.request.Request(API, data=body, headers={
        'Authorization': 'Bearer ' + api_key, 'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=150) as resp:
        data = json.loads(resp.read().decode('utf-8', errors='ignore'))
    content = (data['choices'][0]['message'].get('content') or '').strip()
    match = re.search(r'\[[\s\S]*\]', content)
    if not match:
        return []
    try:
        return json.loads(match.group(0))
    except Exception:  # noqa: BLE001
        return []


def summarize_patterns(api_key, failures):
    if not failures:
        return []
    sample = '\n'.join(f'- 对方: {f["ctx"]}\n  它回: {f["reply"]}\n  问题: {f["why"]}' for f in failures[:40])
    prompt = (
        '下面是一个 QQ 机器人失败的回复样本。请归纳出 3–5 条**可执行的改法**，20 字内一条。\n'
        '要求：针对共同模式，不针对单条；写成「遇到 X 就 Y」。只输出 JSON 数组：["规则1","规则2"]\n\n' + sample
    )
    body = json.dumps({
        'model': MODEL,
        'messages': [
            {'role': 'system', 'content': '你是对话教练，只输出 JSON 数组。'},
            {'role': 'user', 'content': prompt},
        ],
        'max_completion_tokens': 1200,
        'reasoning_effort': 'low',
        'temperature': 0.3,
    }).encode('utf-8')
    req = urllib.request.Request(API, data=body, headers={
        'Authorization': 'Bearer ' + api_key, 'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=120) as resp:
        data = json.loads(resp.read().decode('utf-8', errors='ignore'))
    content = (data['choices'][0]['message'].get('content') or '').strip()
    match = re.search(r'\[[\s\S]*\]', content)
    if not match:
        return []
    try:
        rules = json.loads(match.group(0))
    except Exception:  # noqa: BLE001
        return []
    return [str(r).strip() for r in rules if str(r).strip()][:5]


def append_rules(rules):
    if not rules:
        return 0
    existing = []
    if os.path.exists(LESSONS):
        existing = [line[2:].strip() for line in open(LESSONS, encoding='utf-8') if line.startswith('- ')]
    added = 0
    with open(LESSONS, 'a', encoding='utf-8') as fh:
        for rule in rules:
            if rule in existing:
                continue
            fh.write(f'- {rule}\n')
            added += 1
    return added


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--pairs', type=int, default=120)
    ap.add_argument('--rules', action='store_true')
    ap.add_argument('--from-latest', action='store_true', help='不重新抽查，直接用上次结果提炼规则')
    args = ap.parse_args()

    api_key = key()
    if api_key == '':
        print('没有 key')
        return 2

    if args.from_latest:
        latest = os.path.join(HERE, "audit-latest.json")
        if not os.path.exists(latest):
            print("没有上次结果")
            return 2
        results = json.load(open(latest, encoding="utf-8"))
        failures = [r for r in results if r.get("v") in ("off_topic", "ai_smell", "vague", "cold")]
        print(f"读上次结果 {len(results)} 条，失败 {len(failures)} 条")
        rules = summarize_patterns(api_key, failures)
        added = append_rules(rules)
        print(f"沉淀规则 {added} 条:")
        for rule in rules:
            print("  -", rule)
        return 0

    pairs = load_pairs(args.pairs)
    print(f'取到 {len(pairs)} 组对话')
    results = []
    for start in range(0, len(pairs), BATCH):
        batch = pairs[start:start + BATCH]
        try:
            verdicts = ask_batch(api_key, batch)
        except Exception as exc:  # noqa: BLE001
            print('批次失败', str(exc)[:60])
            continue
        for item in verdicts:
            idx = int(item.get('i', 0)) - 1
            if 0 <= idx < len(batch):
                pair = dict(batch[idx])
                pair['v'] = str(item.get('v') or '').strip()
                pair['why'] = str(item.get('why') or '')[:30]
                results.append(pair)
        print(f'  已评 {min(start + BATCH, len(pairs))}/{len(pairs)}')

    counts = {}
    for item in results:
        counts[item['v']] = counts.get(item['v'], 0) + 1
    failures = [r for r in results if r['v'] in ('off_topic', 'ai_smell', 'vague', 'cold')]

    stamp = time.strftime('%Y-%m-%d %H:%M')
    report = os.path.join(HERE, 'audit.md')
    with open(report, 'w', encoding='utf-8') as fh:
        fh.write(f'# 回复体检 {stamp}\n\n')
        fh.write(f'抽查 {len(results)} 条，其中合格 {counts.get("ok", 0)} 条\n\n')
        for label, name in (('off_topic', '答非所问'), ('ai_smell', '像AI'), ('vague', '空泛'), ('cold', '敷衍')):
            fh.write(f'- {name}: {counts.get(label, 0)}\n')
        fh.write('\n## 失败样本\n')
        for item in failures[:25]:
            fh.write(f'- [{item["v"]}] 对方：{item["ctx"][:60]}\n  它回：{item["reply"]}\n  问题：{item["why"]}\n')
    json.dump(results, open(os.path.join(HERE, 'audit-latest.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('统计', counts)
    print('报告 ->', report)

    if args.rules and failures:
        rules = summarize_patterns(api_key, failures)
        added = append_rules(rules)
        print(f'沉淀规则 {added} 条:')
        for rule in rules:
            print('  -', rule)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
