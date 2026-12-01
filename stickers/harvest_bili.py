"""去 B 站评论区捡鱼相关的表情包。

用法：
  python harvest_bili.py --keyword "鱼表情包" --videos 8 --test
流程：搜索 → 打开视频 → 滚评论区 → 抓评论图片 → 过滤尺寸 → 存 stickers/qXXX.png
"""

import argparse
import asyncio
import json
import os
import re
import sys
import urllib.parse
import urllib.request

from playwright.async_api import async_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
PROFILE = os.path.join(HERE, '..', 'douyin', 'profile')  # 复用已登录的浏览器 profile
OUT_DIR = HERE
META = os.path.join(HERE, 'harvest-meta.json')
UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36')


def load_meta():
    if os.path.exists(META):
        try:
            return json.load(open(META, encoding='utf-8'))
        except Exception:  # noqa: BLE001
            return {}
    return {}


def save_meta(meta):
    json.dump(meta, open(META, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)


async def collect_videos(page, keyword, limit):
    await page.goto(f'https://search.bilibili.com/all?keyword={urllib.parse.quote(keyword)}',
                    wait_until='domcontentloaded', timeout=60000)
    await page.wait_for_timeout(4000)
    links = await page.evaluate(
        """() => Array.from(document.querySelectorAll('a[href*="/video/BV"]'))
              .map(a => a.href).filter(h => /video\\/BV/.test(h))"""
    )
    seen = []
    for link in links:
        m = re.search(r'(BV[0-9A-Za-z]{10})', link)
        if m and m.group(1) not in seen:
            seen.append(m.group(1))
        if len(seen) >= limit:
            break
    return seen


async def harvest_video(page, bvid, meta):
    got = []
    try:
        await page.goto(f'https://www.bilibili.com/video/{bvid}', wait_until='domcontentloaded', timeout=60000)
        await page.wait_for_timeout(3500)
        for _ in range(5):
            await page.mouse.wheel(0, 900)
            await page.wait_for_timeout(1200)
        urls = await page.evaluate(
            """() => Array.from(document.querySelectorAll('img'))
                  .map(i => i.currentSrc || i.src)
                  .filter(u => u && u.includes('hdslb.com') && !u.includes('avatar'))"""
        )
        for u in urls:
            if u in meta:
                continue
            got.append(u)
    except Exception as exc:  # noqa: BLE001
        print('video err', bvid, str(exc)[:80])
    return got


def download(url, path):
    import io
    from PIL import Image
    req = urllib.request.Request(url, headers={'User-Agent': UA, 'Referer': 'https://www.bilibili.com/'})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = resp.read()
    except Exception:  # noqa: BLE001
        return False
    if len(data) < 3000 or len(data) > 800 * 1024:
        return False
    try:
        im = Image.open(io.BytesIO(data))
        im = im.convert('RGBA' if im.mode in ('P', 'RGBA') else 'RGB')
        if im.width > 620 or im.height > 620 or min(im.width, im.height) < 60:
            return False
        im.save(path, 'PNG')
        return True
    except Exception:  # noqa: BLE001
        return False


def image_size(path):
    try:
        from PIL import Image
        with Image.open(path) as im:
            return im.size
    except Exception:  # noqa: BLE001
        return (0, 0)


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--keyword', default='鱼表情包')
    ap.add_argument('--videos', type=int, default=8)
    ap.add_argument('--limit', type=int, default=30)
    args = ap.parse_args()

    meta = load_meta()
    saved = []
    async with async_playwright() as p:
        ctx = await p.chromium.launch_persistent_context(
            PROFILE, headless=False, user_agent=UA,
            viewport={'width': 1280, 'height': 860},
            args=['--disable-blink-features=AutomationControlled', '--mute-audio'],
        )
        page = ctx.pages[0] if ctx.pages else await ctx.new_page()
        bvids = await collect_videos(page, args.keyword, args.videos)
        print('videos', len(bvids), bvids[:5])
        for bvid in bvids:
            if len(saved) >= args.limit:
                break
            urls = await harvest_video(page, bvid, meta)
            for url in urls:
                if len(saved) >= args.limit:
                    break
                path = os.path.join(OUT_DIR, f'q{len(meta) + 1:03d}.png')
                try:
                    if not download(url, path):
                        continue
                except Exception:  # noqa: BLE001
                    continue
                w, h = image_size(path)
                meta[url] = {'file': os.path.basename(path), 'bvid': bvid, 'size': [w, h]}
                save_meta(meta)
                saved.append(path)
                print('saved', os.path.basename(path), w, h, bvid)
        await ctx.close()
    print('done', len(saved))


if __name__ == '__main__':
    asyncio.run(main())
