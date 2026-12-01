"""生成壁纸：深蓝渐变 + 识海纹理 + 鲸鱼娘立绘（右侧），左侧留空放图标。"""

import os

from PIL import Image, ImageDraw, ImageFilter

W, H = 1920, 1080
CHARA = r'C:\Users\17604\.dsh\profiles\desktop\node_modules\dsh-whale-widget\assets\DSniang02.png'
MINDSEA = r'C:\Users\17604\qqbot\mindsea\mindsea.png'
OUT = r'C:\Users\17604\qqbot\wallpapers\whale-1920.png'


def gradient():
    img = Image.new('RGB', (W, H), (10, 14, 24))
    d = ImageDraw.Draw(img)
    for y in range(H):
        t = y / H
        r = int(9 + 16 * t)
        g = int(13 + 22 * t)
        b = int(24 + 40 * t)
        d.line([(0, y), (W, y)], fill=(r, g, b))
    # 右上角加一点冷光
    glow = Image.new('L', (W, H), 0)
    ImageDraw.Draw(glow).ellipse([W * 0.55, -H * 0.35, W * 1.15, H * 0.75], fill=90)
    glow = glow.filter(ImageFilter.GaussianBlur(180))
    light = Image.new('RGB', (W, H), (40, 70, 130))
    img = Image.composite(light, img, glow)
    return img


def texture(base):
    if not os.path.exists(MINDSEA):
        return base
    net = Image.open(MINDSEA).convert('RGB')
    net = net.resize((W, int(net.height * W / net.width)), Image.LANCZOS)
    top = max(0, net.height - H)
    net = net.crop((0, top, W, top + H))
    net = net.filter(ImageFilter.GaussianBlur(1.2))
    return Image.blend(base, net, 0.07)


def character(base):
    art = Image.open(CHARA).convert('RGBA')
    # 只取右下角的人物
    box = (int(art.width * 0.48), int(art.height * 0.50), art.width, art.height)
    art = art.crop(box)
    target_h = int(H * 1.02)
    art = art.resize((int(art.width * target_h / art.height), target_h), Image.LANCZOS)

    # 人物背后柔光
    glow = Image.new('L', (W, H), 0)
    gx = W - art.width // 2 - 40
    gy = H - art.height // 2
    ImageDraw.Draw(glow).ellipse([gx - art.width, gy - art.height // 2, gx + art.width, gy + art.height // 2], fill=110)
    glow = glow.filter(ImageFilter.GaussianBlur(120))
    base = Image.composite(Image.new('RGB', (W, H), (30, 52, 96)), base, glow)

    canvas = base.convert('RGBA')
    canvas.alpha_composite(art, (W - art.width - 30, H - art.height + 10))
    return canvas.convert('RGB')


def main():
    img = gradient()
    img = texture(img)
    img = character(img)
    # 底部压暗，任务栏区域更干净
    shade = Image.new('L', (W, H), 0)
    ImageDraw.Draw(shade).rectangle([0, int(H * 0.88), W, H], fill=90)
    shade = shade.filter(ImageFilter.GaussianBlur(60))
    img = Image.composite(Image.new('RGB', (W, H), (6, 9, 16)), img, shade)
    img.save(OUT)
    print('已生成', OUT, os.path.getsize(OUT) // 1024, 'KB', img.size)


if __name__ == '__main__':
    main()
