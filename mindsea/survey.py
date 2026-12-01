import glob
import json
import os
import sqlite3


def size(path):
    try:
        return os.path.getsize(path)
    except Exception:
        return 0


print('== feiyu-diary ==')
for path in glob.glob(r'C:\Users\17604\.dsh\feiyu-diary\*'):
    print('  ', os.path.basename(path), size(path))

print('== qqbot-memory ==')
summ = glob.glob(r'C:\Users\17604\.dsh\qqbot-memory\*.summary.jsonl')
prof_dirs = glob.glob(r'C:\Users\17604\.dsh\qqbot-memory\profiles\*')
print('  summary 文件', len(summ), 'profile 条目', len(prof_dirs))

print('== living-memory ==')
db = r'C:\Users\17604\.dsh\dsh-living-memory\memory.sqlite3'
if os.path.exists(db):
    con = sqlite3.connect(db)
    cur = con.cursor()
    cur.execute("select name from sqlite_master where type='table'")
    tables = [row[0] for row in cur.fetchall()]
    print('  表:', tables)
    for table in tables:
        try:
            cur.execute('select count(*) from ' + table)
            print('    ', table, cur.fetchone()[0])
        except Exception:
            print('    ', table, 'ERR')
    con.close()

print('== mindsea ==')
nodes = json.load(open(r'C:\Users\17604\qqbot\mindsea\nodes.json', encoding='utf-8'))
print('  nodes', len(nodes))

print('== 样例 ==')
sample_path = glob.glob(r'C:\Users\17604\.dsh\feiyu-diary\*.jsonl')
for path in sample_path[:2]:
    print('--', os.path.basename(path))
    for i, line in enumerate(open(path, encoding='utf-8')):
        if i >= 2:
            break
        print('   ', line.strip()[:200])
