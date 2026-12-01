import json

P = r'C:\Users\17604\qqbot\stickers'
rows = json.load(open(P + r'\tags.json', encoding='utf-8'))
tag_cn = {'happy': '开心', 'angry': '生气', 'sad': '委屈', 'flirt': '害羞',
          'confused': '疑惑', 'tired': '累', 'meme': '梗', 'casual': '日常'}
lines = [
    '# 大肥鱼表情包索引',
    '',
    f'共 {len(rows)} 张（按场景标签）。用法：onebot_reply 的 images 填 slug，插件自动补全地址。',
    '',
    '| slug | 用途 | 场景 |',
    '|---|---|---|',
]
for r in rows:
    use = (r.get('use') or r.get('name') or '').replace('|', '/')[:24]
    tags = '/'.join(tag_cn.get(t, t) for t in r.get('tags', []))
    lines.append(f"| {r['slug']} | {use} | {tags} |")
open(P + r'\INDEX.md', 'w', encoding='utf-8').write('\n'.join(lines) + '\n')
print('INDEX.md 重建完成，', len(rows), '条')
