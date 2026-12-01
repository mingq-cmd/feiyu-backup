"""从 B 站专栏/动态里收鱼表情包图片。

用法：python harvest_articles.py [关键词]
流程：搜索专栏 → 逐篇打开 → 抓正文图片 → 过滤尺寸 → 存 qXXX.png
"""

import asyncio
import io
import json
import os
import re
import sys
import urllib.parse
import urllib.request

from playwright.async_api import async_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
PROFILE = os.path.join(HERE, 'bili-profile')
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


def save_image(url, path):
    from PIL import Image
    try:
        req = urllib.request.Request(url, headers={'User-Agent': UA, 'Referer': 'https://www.bilibili.com/'})
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = resp.read()
    except Exception:  # noqa: BLE001
        return None
    if len(data) < 3000 or len(data) > 900 * 1024:
        return None
    try:
        im = Image.open(io.BytesIO(data))
        if im.width > 700 or im.height > 700 or min(im.width, im.height) < 60:
            return None
        im = im.convert('RGBA' if im.mode == 'P' else 'RGB')
        im.save(path, 'PNG')
        return im.size
    except Exception:  # noqa: BLE001
        return None


async def run(keyword, max_articles, max_save):
    meta = load_meta()
    saved = 0
    async with async_playwright() as p:
        ctx = await p.chromium.launch_persistent_context(
            PROFILE, headless=True, user_agent=UA,
            viewport={'width': 1280, 'height': 900},
            args=['--disable-blink-features=AutomationControlled', '--mute-audio'],
        )
        page = ctx.pages[0] if ctx.pages else await ctx.new_page()
        for kind in ('article', 'video'):
            if saved >= max_save:
                break
            try:
                await page.goto(f'https://search.bilibili.com/{kind}?keyword=' + urllib.parse.quote(keyword),
                                wait_until='domcontentloaded', timeout=60000)
                await page.wait_for_timeout(4500)
                for _ in range(2):
                    await page.mouse.wheel(0, 1200)
                    await page.wait_for_timeout(1000)
            except Exception as exc:  # noqa: BLE001
                print('search err', kind, str(exc)[:60])
                continue
            links = await page.evaluate(
                """() => Array.from(document.querySelectorAll('a[href*="/read/cv"], a[href*="/video/BV"]')).map(a => a.href)"""
            )
            uniq = []
            for link in links:
                if link not in uniq:
                    uniq.append(link)
            print(f'[{kind}] 结果 {len(uniq)}')
            for link in uniq[:max_articles]:
                if saved >= max_save:
                    break
                try:
                    await page.goto(link, wait_until='domcontentloaded', timeout=60000)
                    await page.wait_for_timeout(2500)
                    for _ in range(3):
                        await page.mouse.wheel(0, 1500)
                        await page.wait_for_timeout(900)
                    urls = await page.evaluate(
                        """() => Array.from(document.querySelectorAll('img'))
                              .map(i => i.currentSrc || i.src)
                              .filter(u => u && u.includes('hdslb.com/bfs') && !u.includes('face') && !u.includes('cover'))
                        """
                    )
                except Exception as exc:  # noqa: BLE001
                    print('  open err', str(exc)[:50])
                    continue
                for url in urls:
                    if url in meta or saved >= max_save:
                        continue
                    path = os.path.join(HERE, f'q{len(meta) + 1:03d}.png')
                    size = save_image(url, path)
                    if size is None:
                        continue
                    meta[url] = {'file': os.path.basename(path), 'from': link, 'size': list(size), 'kw': keyword}
                    json.dump(meta, open(META, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
                    saved += 1
                    print('  saved', os.path.basename(path), size)
        await ctx.close()
    print('done', saved)


if __name__ == '__main__':
    kw = sys.argv[1] if len(sys.argv) > 1 else '鱼表情包'
    asyncio.run(run(kw, 8, 30))
