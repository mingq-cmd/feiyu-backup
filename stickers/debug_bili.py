import asyncio
import json
import os

from playwright.async_api import async_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
PROFILE = os.path.join(HERE, '..', 'douyin', 'profile')
UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36')


async def main():
    async with async_playwright() as p:
        ctx = await p.chromium.launch_persistent_context(
            PROFILE, headless=False, user_agent=UA,
            viewport={'width': 1280, 'height': 860},
            args=['--disable-blink-features=AutomationControlled', '--mute-audio'],
        )
        page = ctx.pages[0] if ctx.pages else await ctx.new_page()
        await page.goto('https://www.bilibili.com/video/BV1mF1qYqEF3', wait_until='domcontentloaded', timeout=60000)
        await page.wait_for_timeout(4000)
        for _ in range(6):
            await page.mouse.wheel(0, 1400)
            await page.wait_for_timeout(1500)
        info = {}
        for sel in ['.reply-item', '#comment .reply-item', '.reply-content img', '.reply-item img',
                    '#comment img', 'img[src*="bfs/face"]', '.comment-container']:
            try:
                info[sel] = await page.locator(sel).count()
            except Exception as exc:  # noqa: BLE001
                info[sel] = str(exc)[:60]
        info['sample_comment_imgs'] = await page.evaluate(
            """() => Array.from(document.querySelectorAll('.reply-item img, .comment-container img'))
                  .map(i => i.currentSrc || i.src).slice(0, 10)"""
        )
        info['all_bfs_imgs'] = await page.evaluate(
            """() => Array.from(document.querySelectorAll('img'))
                  .map(i => i.currentSrc || i.src)
                  .filter(u => u.includes('hdslb.com/bfs') && !u.includes('face')).slice(0, 15)"""
        )
        open(os.path.join(HERE, 'debug-bili.json'), 'w', encoding='utf-8').write(
            json.dumps(info, ensure_ascii=False, indent=1))
        await page.screenshot(path=os.path.join(HERE, 'debug-bili.png'))
        await ctx.close()


asyncio.run(main())
