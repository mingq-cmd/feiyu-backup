"""校准：给候选对算多种距离，找出真重复的判别阈值。"""

import itertools
import os

from PIL import Image

STICKERS = r'C:\Users\17604\qqbot\stickers'
SIZE = 8


def bits(path):
    with Image.open(path) as im:
        small = im.convert('L').resize((SIZE + 1, SIZE), Image.LANCZOS)
        px = list(small.getdata())
    value = 0
    for row in range(SIZE):
        for col in range(SIZE):
            value = (value << 1) | (1 if px[row * (SIZE + 1) + col] > px[row * (SIZE + 1) + col + 1] else 0)
    return value


def gray32(path):
    with Image.open(path) as im:
        return im.convert('L').resize((32, 32), Image.LANCZOS)


def mean_abs(a, b):
    pa, pb = list(a.get_flattened_data() if hasattr(a, 'get_flattened_data') else a.getdata()), list(b.getdata())
    return sum(abs(x - y) for x, y in zip(pa, pb)) / len(pa)


def hamming(x, y):
    return bin(x ^ y).count('1')


PAIRS = [('q003', 'q004'), ('q003', 'q005'), ('q004', 'q005'),
         ('q058', 'q068'), ('q061', 'q059'), ('m01', 'm12'), ('m01', 'm02')]

for a, b in PAIRS:
    pa, pb = os.path.join(STICKERS, a + '.png'), os.path.join(STICKERS, b + '.png')
    if not (os.path.exists(pa) and os.path.exists(pb)):
        continue
    ha, hb = bits(pa), bits(pb)
    ga, gb = gray32(pa), gray32(pb)
    print(f'{a} vs {b}: dHash={hamming(ha, hb)}  MAD={mean_abs(ga, gb):.2f}  size={ga.size}')
