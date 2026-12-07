# DEV: screenshot the chat page (needs: pip install playwright + a Chrome). Start app/server.py + dev/tools/fake_llm_server.py first.
CHROME = "/usr/bin/google-chrome"   # path to Chrome on this machine
import asyncio
from playwright.async_api import async_playwright
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(executable_path=CHROME)
        pg=await b.new_page(viewport={"width":1280,"height":760})
        errs=[]; pg.on("console", lambda m: errs.append(m.text) if m.type=="error" else None)
        await pg.goto("http://127.0.0.1:7860/"); await pg.wait_for_timeout(1500)
        await pg.fill("#q","สวัสดีครับ"); await pg.keyboard.press("Enter"); await pg.wait_for_timeout(1200)
        await pg.screenshot(path="/tmp/s4.png")
        print("console errors:",errs)
        await b.close()
asyncio.run(main())
