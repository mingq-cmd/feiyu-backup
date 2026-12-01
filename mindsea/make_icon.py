"""生成大肥鱼识海图标：Q 版大肥鱼头像 → 圆角方形 ico（多尺寸）。"""

import os

from PIL import Image, ImageDraw

SRC = r'C:\Users\17604\qqbot\stickers\m14.png'
OUT = r'C:\Users\17604\qqbot\mindsea\fish.ico'
PNG_PREVIEW = r'C:\Users\17604\qqbot\mindsea\fish.png'
SIZE = 512
RADIUS = int(SIZE * 0.22)
PAD = int(SIZE * 0.04)


def round_mask(size, radius):
    mask = Image.new('L', (size, size), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, size - 1, size - 1], radius=radius, fill=255)
    return mask


def build():
    art = Image.open(SRC).convert('RGBA')
    # 裁掉四周多余留白，再等比缩放到画布内
    bbox = art.convert('RGB').point(lambda v: 0 if v > 245 else 255).getbbox()
    if bbox:
        art = art.crop(bbox)
    inner = SIZE - PAD * 2
    art.thumbnail((inner, inner), Image.LANCZOS)

    canvas = Image.new('RGBA', (SIZE, SIZE), (0, 0, 0, 0))
    plate = Image.new('RGBA', (SIZE, SIZE), (255, 255, 255, 255))
    canvas.paste(plate, (0, 0), round_mask(SIZE, RADIUS))
    canvas.alpha_composite(art, ((SIZE - art.width) // 2, (SIZE - art.height) // 2))

    # 一圈细边，深色桌面上也能看出轮廓
    draw = ImageDraw.Draw(canvas)
    draw.rounded_rectangle([1, 1, SIZE - 2, SIZE - 2], radius=RADIUS,
                           outline=(70, 96, 160, 255), width=int(SIZE * 0.012))
    canvas.putalpha(Image.composite(canvas.getchannel('A'), Image.new('L', (SIZE, SIZE), 0),
                                    round_mask(SIZE, RADIUS)))
    canvas.save(PNG_PREVIEW)

    sizes = [(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (16, 16)]
    canvas.save(OUT, format='ICO', sizes=sizes)
    print('图标已生成：', OUT, os.path.getsize(OUT), 'bytes')
    print('预览：', PNG_PREVIEW)


if __name__ == '__main__':
    build()
