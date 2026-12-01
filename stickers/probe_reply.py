import asyncio, os, json
from playwright.async_api import async_playwright
HERE = r'C:\Users\17604\qqbot\stickers'
PROFILE = os.path.join(HERE, '..', 'douyin', 'profile')
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0.0.0 Safari/537.36'
async def main():
    async with async_playwright() as p:
        ctx = await p.chromium.launch_persistent_context(PROFILE, headless=False, user_agent=UA,
            viewport={'width':1280,'height':860}, args=['--disable-blink-features=AutomationControlled','--mute-audio'])
        page = ctx.pages[0] if ctx.pages else await ctx.new_page()
        await page.goto('https://www.bilibili.com/video/BV1Qt4y1j74B/#reply', wait_until='domcontentloaded', timeout=60000)
        await page.wait_for_timeout(6000)
        for _ in range(8):
            await page.mouse.wheel(0, 1600)
            await page.wait_for_timeout(1500)
        data = {}
        for sel in ['.reply-item','.reply-list','#comment','.comment','.reply-content','.sub-reply-item']:
            try: data[sel] = await page.locator(sel).count()
            except Exception as e: data[sel] = str(e)[:50]
        data['imgs_in_reply'] = await page.evaluate("()=>Array.from(document.querySelectorAll('.reply-item img, .reply-content img')).map(i=>i.currentSrc||i.src).slice(0,10)")
        data['title'] = await page.title()
        open(os.path.join(HERE,'probe-reply.json'),'w',encoding='utf-8').write(json.dumps(data,ensure_ascii=False,indent=1))
        await page.screenshot(path=os.path.join(HERE,'probe-reply.png'))
        await ctx.close()
asyncio.run(main())
