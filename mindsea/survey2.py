import glob
import json
import os
import sqlite3

print('== living-memory memories 表结构 ==')
db = r'C:\Users\17604\.dsh\dsh-living-memory\memory.sqlite3'
con = sqlite3.connect(db)
cur = con.cursor()
cur.execute('pragma table_info(memories)')
for row in cur.fetchall():
    print('  ', row[1], row[2])
cur.execute('select * from memories limit 3')
cols = [d[0] for d in cur.description]
for row in cur.fetchall():
    print('  ---')
    for k, v in zip(cols, row):
        s = str(v)
        print('   ', k, '=', s[:120])
con.close()

print('== feiyu-diary/diary 目录 ==')
for path in glob.glob(r'C:\Users\17604\.dsh\feiyu-diary\diary\*'):
    print('  ', os.path.basename(path), os.path.getsize(path))
for path in glob.glob(r'C:\Users\17604\.dsh\feiyu-diary\diary\*.jsonl')[:1]:
    print('  样例', os.path.basename(path))
    for i, line in enumerate(open(path, encoding='utf-8')):
        if i >= 3:
            break
        print('   ', line.strip()[:220])

print('== 摘要格式 ==')
path = r'C:\Users\17604\.dsh\qqbot-memory\group-873820059.summary.jsonl'
for i, line in enumerate(open(path, encoding='utf-8')):
    if i >= 3:
        break
    print('  ', line.strip()[:200])

print('== 画像格式 ==')
files = glob.glob(r'C:\Users\17604\.dsh\qqbot-memory\profiles\*')
print('  文件数', len(files))
for path in files[:3]:
    print('  --', os.path.basename(path))
    print('   ', open(path, encoding='utf-8').read()[:200].replace('\n', ' | '))
