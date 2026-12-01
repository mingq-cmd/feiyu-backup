"""从 B 站热门视频的弹幕里挖梗（统计筛 → 模型判）。

两步：
  1. 统计：跨视频高频 n-gram，过掉情绪噪音
  2. 判梗：把统计结果交给模型，让它挑真正能接话的梗/黑话/口头禅

用法：python collect_danmaku.py --videos 24
"""

import argparse
import json
import os
import random
import re
import time
import urllib.request
from collections import Counter, defaultdict

import dm_proto

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'danmaku-candidates.txt')
MEMES = os.path.join(HERE, 'memes.md')
KEYFILE = r'C:\Users\17604\qqbot\persona\.xiaomi-key'
API = 'https://api.xiaomimimo.com/v1/chat/completions'
MODEL = 'mimo-v2.6-flash'
UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36')
HEADERS = {'User-Agent': UA, 'Referer': 'https://www.bilibili.com/'}

# 情绪噪音 / 通用词：统计阶段先剔掉，别浪费模型注意力
NOISE = {
    '哈哈', '哈哈哈', '哈哈哈哈', '啊啊', '啊啊啊', '啊啊啊啊', '好可爱', '可爱', '好看', '好听',
    '笑死', '泪目', '绝了', '牛逼', '厉害', '什么', '真的', '这个', '那个', '就是', '没有',
    '可以', '不行', '知道', '为什么', '怎么', '这样', '一下', '一个', '我们', '他们', '自己',
    '有点', '感觉', '觉得', '东西', '时候', '现在', '还是', '应该', '可能', '已经', '开始',
    '前排', '打卡', '来了', '第一', '高能', '前方', '空降', '宝藏', '恭喜', '宝藏视频',
    '太可爱', '太好', '太帅', '好家伙', '真不错', '不错', '好评', '满分', '笑死我',
}


def key():
    try:
        return open(KEYFILE, encoding='utf-8-sig').read().strip()
    except Exception:  # noqa: BLE001
        return ''


def http_json(url, timeout=25):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode('utf-8', errors='ignore'))


def popular(limit):
    data = http_json(f'https://api.bilibili.com/x/web-interface/popular?ps={min(limit, 50)}&pn=1')
    out = []
    for item in (data.get('data') or {}).get('list') or []:
        cid = item.get('cid')
        if cid:
            out.append({'bvid': item.get('bvid'), 'cid': cid,
                        'title': str(item.get('title') or '')[:24]})
    return out


def harvest(videos):
    per_video = []
    for idx, video in enumerate(videos, 1):
        lines = []
        for seg in range(1, 3):
            try:
                lines.extend(dm_proto.fetch(video['cid'], video['cid'], seg))
            except Exception:  # noqa: BLE001
                break
            time.sleep(0.2)
        lines = [l.strip() for l in lines if 2 <= len(l.strip()) <= 24]
        per_video.append((video, lines))
        print(f'  [{idx}/{len(videos)}] {video["bvid"]} 弹幕 {len(lines)} 条')
    return per_video


FUNC_CHARS = set('的了我你他她它这那在有就不吗吧啊么呢什怎样很美很没要说会能对想去做个把被让给从到和与')


def looks_like_fragment(gram):
    """过滤掉「还有」「这是」「了吗」这类语法碎片。"""
    if len(gram) < 2:
        return True
    if gram in NOISE:
        return True
    # 首字或尾字是虚词，基本是碎片
    if gram[0] in FUNC_CHARS or gram[-1] in FUNC_CHARS:
        return True
    if sum(1 for ch in gram if ch in FUNC_CHARS) >= len(gram) - 1:
        return True
    return False


def stats(per_video, sizes=(2, 3, 4, 5)):
    counts = Counter()
    spread = defaultdict(set)
    for video, lines in per_video:
        here = set()
        for line in lines:
            clean = re.sub(r'[^\u4e00-\u9fa5A-Za-z0-9]', '', line)
            if len(clean) < 2:
                continue
            for size in sizes:
                for i in range(0, max(0, len(clean) - size + 1)):
                    gram = clean[i:i + size]
                    if looks_like_fragment(gram):
                        continue
                    counts[gram] += 1
                    here.add(gram)
        for gram in here:
            spread[gram].add(video['bvid'])
    rows = [(gram, counts[gram], len(spread[gram])) for gram in counts
            if len(spread[gram]) >= 2 and counts[gram] >= 4]
    rows.sort(key=lambda r: (-r[2], -r[1]))
    # 去掉被更长短语包含的碎片
    keep = []
    for gram, count, videos_n in rows:
        if any(gram != other and gram in other for other, _, _ in rows[:200]):
            continue
        keep.append((gram, count, videos_n))
    return keep[:120]


def ask_model(candidates):
    api_key = key()
    if api_key == '':
        print('没有 key，无法判梗')
        return []
    listed = '\n'.join(f'{g}（{c}次/{v}个视频）' for g, c, v in candidates)
    prompt = (
        '下面是 B 站热门视频弹幕里跨视频高频出现的短语（带次数和出现视频数）。\n'
        '请判断哪些是**真的网络梗/黑话/群体口头禅**，最多 5 个。\n'
        '判定标准：\n'
        '- 是「有特定语境、能拿去接话」的说法，不是字面通用词\n'
        '- 例：可以收「急了」「绷不住了」「世一上」，不能收「好看」「真的」「一个」\n'
        '- 不要人名、广告、歌词、剧情复述\n'
        '- 每个给一句为什么（15 字内）\n'
        '输出 JSON：[{"phrase":"...","why":"..."}]，一个都没有就输出 []\n\n' + listed
    )
    body = json.dumps({
        'model': MODEL,
        'messages': [
            {'role': 'system', 'content': '你是网络黑话观察员，只输出 JSON 数组。'},
            {'role': 'user', 'content': prompt},
        ],
        'max_completion_tokens': 1600,
        'reasoning_effort': 'low',
        'temperature': 0.2,
    }).encode('utf-8')
    try:
        req = urllib.request.Request(API, data=body, headers={
            'Authorization': 'Bearer ' + api_key, 'Content-Type': 'application/json'})
        with urllib.request.urlopen(req, timeout=150) as resp:
            data = json.loads(resp.read().decode('utf-8', errors='ignore'))
        content = (data['choices'][0]['message'].get('content') or '').strip()
    except Exception as exc:  # noqa: BLE001
        print('模型调用失败', str(exc)[:80])
        return []
    match = re.search(r'\[[\s\S]*\]', content)
    if not match:
        return []
    try:
        items = json.loads(match.group(0))
    except Exception:  # noqa: BLE001
        return []
    return [i for i in items if isinstance(i, dict) and i.get('phrase')]


def existing_memes():
    if not os.path.exists(MEMES):
        return set()
    words = set()
    for line in open(MEMES, encoding='utf-8'):
        line = line.strip()
        if line.startswith('- '):
            head = re.split(r'[：:]', line[2:], 1)[0]
            for part in re.split(r'[/／]', head):
                words.add(part.strip())
    return {w for w in words if w}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--videos', type=int, default=20)
    args = ap.parse_args()

    videos = popular(args.videos)
    print(f'热门视频 {len(videos)} 个')
    per_video = harvest(videos)
    total = sum(len(lines) for _, lines in per_video)
    candidates = stats(per_video)
    print(f'弹幕 {total} 条，统计候选 {len(candidates)} 个')

    picks = ask_model(candidates)
    known = existing_memes()
    rows = []
    for item in picks:
        phrase = str(item.get('phrase') or '').strip()[:20]
        why = str(item.get('why') or '').strip()[:40]
        if not phrase or phrase in known or phrase in NOISE:
            continue
        rows.append((phrase, why))

    stamp = time.strftime('%Y-%m-%d %H:%M')
    with open(OUT, 'w', encoding='utf-8') as fh:
        fh.write(f'# 弹幕候选 {stamp}（{len(videos)} 个视频 / {total} 条弹幕）\n')
        fh.write('# 格式：短语 | 为什么是梗\n')
        for phrase, why in rows:
            fh.write(f'{phrase}\t{why}\n')
    print(f'候选 {len(rows)} 条 -> {OUT}')
    for phrase, why in rows:
        print(f'  {phrase} —— {why}')
    print('统计前 15：')
    for gram, count, videos_n in candidates[:15]:
        print(f'  {gram} {count}次/{videos_n}视频')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
