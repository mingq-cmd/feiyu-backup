"""错题本：把一次答得不好的回复，变成一条长期的规则。

用法：
  python add_mistake.py --bad "慢两秒" --why "他问的是为什么答非所问，没正面回答" --ctx "@鱼鱼鱼 为什么现在会出现我问你答非所问"
  python add_mistake.py --list
  python add_mistake.py --prune      # 手动清理过长的规则

产出：
  training/mistakes.jsonl   每条错题原文
  persona/lessons.md        提炼后的规则（注入 prompt）
"""

import argparse
import json
import os
import re
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
MISTAKES = os.path.join(HERE, 'mistakes.jsonl')
LESSONS = r'C:\Users\17604\qqbot\persona\lessons.md'
KEYFILE = r'C:\Users\17604\qqbot\persona\.xiaomi-key'
API = 'https://api.xiaomimimo.com/v1/chat/completions'
MODEL = 'mimo-v2.6-flash'
MAX_LESSONS = 22


def key():
    try:
        return open(KEYFILE, encoding='utf-8-sig').read().strip()
    except Exception:  # noqa: BLE001
        return ''


def norm(text):
    return re.sub(r'[\s\W_]+', '', str(text)).lower()


def bigrams(text):
    t = norm(text)
    return {t[i:i + 2] for i in range(max(0, len(t) - 1))} or {t}


def similar(a, b, threshold=0.6):
    ga, gb = bigrams(a), bigrams(b)
    if not ga or not gb:
        return False
    return len(ga & gb) / len(ga | gb) >= threshold


def existing_rules():
    if not os.path.exists(LESSONS):
        return []
    return [line[2:].strip() for line in open(LESSONS, encoding='utf-8') if line.startswith('- ')]


def ask_rule(bad, why, ctx):
    api_key = key()
    if api_key == '':
        return ''
    prompt = (
        '这是一个 QQ 机器人的一次失败回复。请把它变成一条**可执行的长期规则**，20 字内。\n'
        '要求：针对根因，不针对这一次的具体内容；写成「遇到 X 就/别 Y」或「X 时必须 Y」。\n'
        '只输出规则本身，不要解释，不要引号。\n\n'
        f'对方说：{ctx}\n'
        f'它回：{bad}\n'
        f'错在哪：{why}\n'
    )
    body = json.dumps({
        'model': MODEL,
        'messages': [
            {'role': 'system', 'content': '你是对话质量教练，只输出一条规则。'},
            {'role': 'user', 'content': prompt},
        ],
        'max_completion_tokens': 800,
        'reasoning_effort': 'low',
        'temperature': 0.2,
    }).encode('utf-8')
    try:
        req = urllib.request.Request(API, data=body, headers={
            'Authorization': 'Bearer ' + api_key, 'Content-Type': 'application/json'})
        with urllib.request.urlopen(req, timeout=90) as resp:
            data = json.loads(resp.read().decode('utf-8', errors='ignore'))
        text = (data['choices'][0]['message'].get('content') or '').strip()
        return re.sub(r'\s*\n\s*', ' ', text).strip(' "\'「」')
    except Exception as exc:  # noqa: BLE001
        print('模型提炼失败', str(exc)[:60])
        return ''


def add_rule(rule):
    if not rule:
        return False
    rules = existing_rules()
    if any(similar(rule, old) for old in rules):
        print('已有类似规则，跳过:', rule)
        return False
    os.makedirs(os.path.dirname(LESSONS), exist_ok=True)
    if not os.path.exists(LESSONS):
        with open(LESSONS, 'w', encoding='utf-8') as fh:
            fh.write('# 教训（从错题里提炼，优先级高于风格规则）\n\n')
    with open(LESSONS, 'a', encoding='utf-8') as fh:
        fh.write(f'- {rule}\n')
    rules.append(rule)
    if len(rules) > MAX_LESSONS:
        head = '# 教训（从错题里提炼，优先级高于风格规则）\n\n'
        keep = rules[-MAX_LESSONS:]
        with open(LESSONS, 'w', encoding='utf-8') as fh:
            fh.write(head + '\n'.join(f'- {r}' for r in keep) + '\n')
        print(f'规则超过 {MAX_LESSONS} 条，裁掉最早的')
    return True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--bad', help='它当时的回复')
    ap.add_argument('--why', help='错在哪')
    ap.add_argument('--ctx', default='', help='对方当时说的')
    ap.add_argument('--rule', help='直接指定规则，跳过模型提炼')
    ap.add_argument('--list', action='store_true')
    ap.add_argument('--prune', action='store_true')
    args = ap.parse_args()

    if args.list:
        rules = existing_rules()
        print(f'现有 {len(rules)} 条教训:')
        for rule in rules:
            print('  -', rule)
        return 0

    if args.prune:
        rules = existing_rules()
        head = '# 教训（从错题里提炼，优先级高于风格规则）\n\n'
        with open(LESSONS, 'w', encoding='utf-8') as fh:
            fh.write(head + '\n'.join(f'- {r}' for r in rules[-MAX_LESSONS:]) + '\n')
        print(f'已裁到 {min(len(rules), MAX_LESSONS)} 条')
        return 0

    if not args.bad:
        print('至少给 --bad')
        return 2

    os.makedirs(HERE, exist_ok=True)
    with open(MISTAKES, 'a', encoding='utf-8') as fh:
        fh.write(json.dumps({
            'at': time.strftime('%Y-%m-%d %H:%M'),
            'ctx': args.ctx,
            'bad': args.bad,
            'why': args.why or '',
        }, ensure_ascii=False) + '\n')

    rule = args.rule or ask_rule(args.bad, args.why or '', args.ctx)
    if not rule:
        print('没提炼出规则，错题已记账')
        return 1
    added = add_rule(rule)
    print(('新增教训：' if added else '未新增：') + rule)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
