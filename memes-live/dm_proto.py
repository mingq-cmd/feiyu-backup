"""从 B 站 seg.so（protobuf）里硬抠弹幕文本。

不依赖 protobuf 库：DanmakuElem 的 content 是 field 7 (string)，
编码为 tag=0x3A + varint 长度 + UTF-8 字节。扫描这个模式即可。
"""

import re
import urllib.request

UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36')
HEADERS = {'User-Agent': UA, 'Referer': 'https://www.bilibili.com/'}


def read_varint(buf, index):
    shift = 0
    value = 0
    while index < len(buf):
        byte = buf[index]
        index += 1
        value |= (byte & 0x7F) << shift
        if not byte & 0x80:
            break
        shift += 7
        if shift > 28:
            return None, index
    return value, index


def parse(raw):
    out = []
    index = 0
    limit = len(raw)
    while index < limit - 2:
        if raw[index] != 0x3A:  # field 7, wire type 2
            index += 1
            continue
        length, after = read_varint(raw, index + 1)
        if length is None or length < 1 or length > 120 or after + length > limit:
            index += 1
            continue
        chunk = raw[after:after + length]
        try:
            text = chunk.decode('utf-8')
        except Exception:  # noqa: BLE001
            index += 1
            continue
        if re.search(r'[\u4e00-\u9fa5]', text) and not re.search(r'[\x00-\x08\x0b-\x1f]', text):
            out.append(text)
            index = after + length
        else:
            index += 1
    return out


def fetch(oid, pid, segment=1):
    url = (f'https://api.bilibili.com/x/v2/dm/web/seg.so?type=1&oid={oid}'
           f'&pid={pid}&segment_index={segment}')
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=25) as resp:
        return parse(resp.read())


if __name__ == '__main__':
    import sys
    oid = sys.argv[1] if len(sys.argv) > 1 else '279786'
    pid = sys.argv[2] if len(sys.argv) > 2 else oid
    lines = fetch(oid, pid)
    print(f'{len(lines)} 条')
    for line in lines[:15]:
        print(' ', line)
