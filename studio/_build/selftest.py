import asyncio,json,sys
from playwright.async_api import async_playwright
VP=[(1440,900),(1000,760),(820,1180),(375,667),(568,320)]
BASE='http://localhost:8765/studio/'
async def run(p,w,h,rm):
    b=await p.chromium.launch(args=['--use-angle=swiftshader','--enable-unsafe-swiftshader','--ignore-gpu-blocklist','--autoplay-policy=no-user-gesture-required'])
    c=await b.new_context(viewport={'width':w,'height':h},reduced_motion='reduce' if rm else 'no-preference',device_scale_factor=1,has_touch=w<700)
    pg=await c.new_page(); errs=[];bad=[];ext=[]
    pg.on('pageerror',lambda e:errs.append(str(e)))
    pg.on('console',lambda m:errs.append('console:'+m.text) if m.type=='error' else None)
    pg.on('response',lambda r:bad.append(f'{r.status} {r.url}') if r.status>=400 else None)
    pg.on('request',lambda r:ext.append(r.url) if not r.url.startswith('http://localhost:8765') and not r.url.startswith('data:') and not r.url.startswith('blob:') else None)
    await pg.goto(BASE,wait_until='networkidle'); await pg.wait_for_timeout(8000)
    tag=f'{w}x{h}'+('_rm' if rm else '')
    await pg.screenshot(path=f'/workspace/work/ncd/shots/{tag}_home.png')
    # click a jellyfish / module button
    btns=await pg.evaluate("Array.from(document.querySelectorAll('button')).map(b=>b.innerText.trim()).filter(Boolean).slice(0,40)")
    try:
        await pg.get_by_text('作品库',exact=False).first.click(timeout=3000); await pg.wait_for_timeout(2500)
        await pg.screenshot(path=f'/workspace/work/ncd/shots/{tag}_fan.png')
    except Exception as e: errs.append('click:'+str(e)[:120])
    await b.close()
    return {'vp':tag,'errors':errs,'bad':bad,'ext':ext,'buttons':btns}
async def main():
    async with async_playwright() as p:
        for w,h,rm in [(*v,False) for v in VP]+[(1440,900,True),(375,667,True)]:
            r=await run(p,w,h,rm); r.pop('buttons'); print(json.dumps(r,ensure_ascii=False),flush=True)
asyncio.run(main())
