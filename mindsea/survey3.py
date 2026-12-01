import glob
import json
import os

print('== feiyu-diary 目录 ==')
for path in glob.glob(r'C:\Users\17604\.dsh\feiyu-diary\*'):
    kind = 'DIR' if os.path.isdir(path) else 'FILE'
    print(' ', kind, os.path.basename(path))
for path in glob.glob(r'C:\Users\17604\.dsh\feiyu-diary\diary\*'):
    print('   diary/ ', os.path.basename(path), os.path.getsize(path))

for path in glob.glob(r'C:\Users\17604\.dsh\feiyu-diary\diary\*.jsonl')[:1]:
    print('== 日记样例', os.path.basename(path), '==')
    for i, line in enumerate(open(path, encoding='utf-8')):
        if i >= 4:
            break
        print('  ', line.strip()[:240])

print('== 摘要样例 ==')
path = r'C:\Users\17604\.dsh\qqbot-memory\group-873820059.summary.jsonl'
for i, line in enumerate(open(path, encoding='utf-8')):
    if i >= 3:
        break
    print('  ', line.strip()[:200])

print('== 画像样例 ==')
files = glob.glob(r'C:\Users\17604\.dsh\qqbot-memory\profiles\**\*', recursive=True)
files = [f for f in files if os.path.isfile(f)]
print('  文件数', len(files))
for path in files[:2]:
    print('  --', os.path.basename(path))
    print('   ', open(path, encoding='utf-8').read()[:300].replace('\n', ' | '))
