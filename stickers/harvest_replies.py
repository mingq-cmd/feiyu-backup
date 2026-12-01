"""从 B 站「养鱼」类视频的评论区收图（走 API，不开视频页）。

流程：搜索页拿 BV（Playwright）→ view API 拿 aid → 评论 API 拿 content.pictures → 下载过滤。
"""

import asyncio
import io
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request

from playwright.async_api import async_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
PROFILE = os.path.join(HERE, 'bili-profile')
META = os.path.join(HERE, 'harvest-meta.json')
UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36')
HEADERS = {'User-Agent': UA, 'Referer': 'https://www.bilibili.com/'}


def api(url):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=25) as resp:
        return json.loads(resp.read().decode('utf-8', errors='ignore'))


def load_meta():
    if os.path.exists(META):
        try:
            return json.load(open(META, encoding='utf-8'))
        except Exception:  # noqa: BLE001
            return {}
    return {}


def save_meta(meta):
    json.dump(meta, open(META, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)


async def search_bvids(keyword, limit):
    async with async_playwright() as p:
        ctx = await p.chromium.launch_persistent_context(
            PROFILE, headless=True, user_agent=UA,
            viewport={'width': 1280, 'height': 860},
            args=['--disable-blink-features=AutomationControlled', '--mute-audio'],
        )
        page = ctx.pages[0] if ctx.pages else await ctx.new_page()
        await page.goto('https://search.bilibili.com/all?keyword=' + urllib.parse.quote(keyword),
                        wait_until='domcontentloaded', timeout=60000)
        await page.wait_for_timeout(5000)
        for _ in range(3):
            await page.mouse.wheel(0, 1200)
            await page.wait_for_timeout(1000)
        links = await page.evaluate(
            """() => Array.from(document.querySelectorAll('a[href*="/video/BV"]')).map(a => a.href)"""
        )
        await ctx.close()
    out = []
    for link in links:
        m = re.search(r'(BV[0-9A-Za-z]{10})', link)
        if m and m.group(1) not in out:
            out.append(m.group(1))
        if len(out) >= limit:
            break
    return out


def video_pictures(bvid):
    """拿一个视频评论区里的图片 URL。"""
    pics = []
    try:
        view = api(f'https://api.bilibili.com/x/web-interface/view?bvid={bvid}')
        if view.get('code') != 0:
            return pics
        aid = view['data']['aid']
    except Exception:  # noqa: BLE001
        return pics
    for pn in (1, 2):
        try:
            data = api(f'https://api.bilibili.com/x/v2/reply?type=1&oid={aid}&sort=2&ps=20&pn={pn}')
            if data.get('code') != 0:
                continue
            for reply in data.get('data', {}).get('replies') or []:
                for pic in (reply.get('content') or {}).get('pictures') or []:
                    src = pic.get('img_src')
                    if src:
                        pics.append(src)
                for sub in reply.get('replies') or []:
                    for pic in (sub.get('content') or {}).get('pictures') or []:
                        src = pic.get('img_src')
                        if src:
                            pics.append(src)
        except Exception:  # noqa: BLE001
            continue
        time.sleep(0.4)
    return pics


def save_image(url, path):
    from PIL import Image
    try:
        req = urllib.request.Request(url, headers=HEADERS)
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = resp.read()
    except Exception:  # noqa: BLE001
        return None
    if len(data) < 3000 or len(data) > 800 * 1024:
        return None
    try:
        im = Image.open(io.BytesIO(data))
        im = im.convert('RGBA' if im.mode == 'P' else 'RGB')
        if im.width > 620 or im.height > 620 or min(im.width, im.height) < 60:
            return None
        im.save(path, 'PNG')
        return im.size
    except Exception:  # noqa: BLE001
        return None


def main():
    keywords = ['养鱼', '养鱼日常', '鱼缸']
    limit_videos = 12
    max_save = 40
    if len(sys.argv) > 1:
        keywords = [sys.argv[1]]
    meta = load_meta()
    saved = 0
    for kw in keywords:
        if saved >= max_save:
            break
        bvids = asyncio.run(search_bvids(kw, limit_videos))
        print(f'[{kw}] videos={len(bvids)}')
        for bvid in bvids:
            if saved >= max_save:
                break
            pics = video_pictures(bvid)
            if not pics:
                continue
            print(f'  {bvid} 评论图 {len(pics)}')
            for url in pics:
                if url in meta or saved >= max_save:
                    continue
                path = os.path.join(HERE, f'q{len(meta) + 1:03d}.png')
                size = save_image(url, path)
                if size is None:
                    continue
                meta[url] = {'file': os.path.basename(path), 'bvid': bvid, 'size': list(size), 'kw': kw}
                save_meta(meta)
                saved += 1
                print('   saved', os.path.basename(path), size)
    print('done', saved)


if __name__ == '__main__':
    main()
