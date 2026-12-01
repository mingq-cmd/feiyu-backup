"""从自家群聊里挖「新冒出来的说法」——比外网榜单靠谱，因为群里在用的才是真梗。

做法：
  基线 = 过去 30 天里较早的部分；近期 = 最近 7 天
  找「近期出现多、基线几乎没有」的 2-6 字短语（TF-IDF 思路的简化版）

用法：python collect_chat_terms.py --days 7
"""

import argparse
import glob
import json
import math
import os
import re
import time
from collections import Counter

MEM = r'C:\Users\17604\.dsh\qqbot-memory'
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'chat-term-candidates.txt')
SELF_ID = '572776234'

STOP = set('的了我你他她它这那在有就不吗吧啊么呢什怎样很美很没要说会能对想去做个把被让给从到和与'
           '一个什么怎么就是没有我们他们自己可以不行知道为什么这样一下东西时候现在还是应该可能已经')
FUNC = set('的了我你他她它这那在有就不吗吧啊么呢什怎样很美很没要说会能对想去做个把被让给从到和与')


def load_messages(start_ms, end_ms):
    rows = []
    for path in glob.glob(os.path.join(MEM, 'group-*.jsonl')):
        try:
            with open(path, encoding='utf-8') as fh:
                for line in fh:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        item = json.loads(line)
                    except Exception:  # noqa: BLE001
                        continue
                    at = int(float(item.get('t') or 0))
                    if at < start_ms or at >= end_ms:
                        continue
                    if str(item.get('u')) == SELF_ID:
                        continue
                    text = str(item.get('x') or '').strip()
                    if 2 <= len(text) <= 24:
                        rows.append(text)
        except Exception:  # noqa: BLE001
            continue
    return rows


def ngrams(texts, sizes=(2, 3, 4, 5, 6)):
    counts = Counter()
    for text in texts:
        clean = re.sub(r'[^\u4e00-\u9fa5A-Za-z0-9]', '', text)
        if len(clean) < 2:
            continue
        for size in sizes:
            for i in range(0, max(0, len(clean) - size + 1)):
                gram = clean[i:i + size]
                if gram in STOP:
                    continue
                if gram[0] in FUNC or gram[-1] in FUNC:
                    continue
                counts[gram] += 1
    return counts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--days', type=int, default=7)
    ap.add_argument('--baseline-days', type=int, default=30)
    ap.add_argument('--top', type=int, default=40)
    args = ap.parse_args()

    now = int(time.time() * 1000)
    recent_start = now - args.days * 86400000
    base_start = now - (args.days + args.baseline_days) * 86400000

    recent = load_messages(recent_start, now)
    baseline = load_messages(base_start, recent_start)
    print(f'近期 {len(recent)} 条 / 基线 {len(baseline)} 条')

    rc = ngrams(recent)
    bc = ngrams(baseline)
    total_recent = max(1, len(recent))
    total_base = max(1, len(baseline))

    scored = []
    for gram, count in rc.items():
        if count < 3:
            continue
        base_rate = bc.get(gram, 0) / total_base
        recent_rate = count / total_recent
        lift = recent_rate / (base_rate + 1e-6) if base_rate > 0 else 99.0
        if lift < 2.5 and bc.get(gram, 0) > count:
            continue
        score = count * math.log1p(lift)
        scored.append((score, gram, count, bc.get(gram, 0)))
    scored.sort(reverse=True)

    rows = scored[: args.top]
    stamp = time.strftime('%Y-%m-%d %H:%M')
    with open(OUT, 'w', encoding='utf-8') as fh:
        fh.write(f'# 群聊新词候选 {stamp}（近 {args.days} 天 vs 前 {args.baseline_days} 天）\n')
        fh.write('# 格式：短语 | 近期次数 | 基线次数 | 提升倍数\n')
        for score, gram, count, base in rows:
            lift = (count / total_recent) / (base / total_base + 1e-6) if base else 99
            fh.write(f'{gram}\t{count}\t{base}\t{lift:.1f}\n')
    print(f'候选 {len(rows)} 条 -> {OUT}')
    for score, gram, count, base in rows[:20]:
        print(f'  {gram}  近期{count} 基线{base}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
