# 브라우저 3개로 한 판을 끝까지 진행해 보는 테스트 (playwright 필요)
import subprocess, time, os, sys, re
from playwright.sync_api import sync_playwright
PORT='3111'
env=dict(os.environ, PORT=PORT, EVENT_MS='60', RECAP_MS='500')
root=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
srv=subprocess.Popen(['node','server.js'],cwd=root,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
time.sleep(1.2)
errs=[]; out=sys.argv[1] if len(sys.argv)>1 else '/tmp'
try:
    with sync_playwright() as p:
        b=p.chromium.launch()
        def block_fonts(route): route.abort()
        pages=[]
        for i in range(3):
            pg=b.new_context(viewport={'width':1440,'height':810}).new_page()
            pg.route('**/fonts.googleapis.com/**',block_fonts)
            pg.on('pageerror',lambda e,i=i:errs.append(f'p{i}: {e}'))
            pg.on('console',lambda m,i=i: errs.append(f'p{i}: {m.text}') if m.type=='error' and 'fonts' not in m.text and 'ERR_FAILED' not in m.text else None)
            pg.goto(f'http://localhost:{PORT}/'); pg.click('#go'); pg.click('#go2'); pages.append(pg)
        A,B,C=pages
        A.click('#mk'); A.wait_for_selector('#nick'); code=re.search(r'room=(\w+)',A.url).group(1)
        for pg in (B,C): pg.fill('#code',code); pg.click('#jn'); pg.wait_for_selector('#nick')
        for pg,n,ch in ((A,'감자튀김','son'),(B,'고구마','young'),(C,'옥수수','son')):
            pg.fill('#nick',n); pg.click(f'[data-ch="{ch}"]'); pg.wait_for_timeout(400)
        B.fill('#chatin','빨리 골라라'); B.press('#chatin','Enter')
        for pg in (B,C): pg.click('#ready')
        A.wait_for_timeout(500); A.screenshot(path=f'{out}/m1_lobby.png')
        assert not A.locator('#ready').is_disabled(), A.inner_text('#lhint')
        A.click('#ready'); A.wait_for_selector('#tray')
        shot=set(); done=False
        for it in range(200):
            if A.locator('#again').count(): done=True; break
            if A.locator('#fin').count() and A.locator('#fin').is_visible():
                A.screenshot(path=f'{out}/m3_twist.png'); A.click('#fin'); A.wait_for_timeout(300)
            for k,pg in enumerate(pages):
                if pg.locator('[data-a="atk"]:not([disabled])').count() and pg.locator('#tray:not([disabled])').count()==0 and 'now' in (pg.locator('.step').first.get_attribute('class') or ''):
                    c=pg.locator('.card:not([disabled])')
                    if c.count(): c.nth(k % c.count()).click()
                    a='exp' if (k==1 and 'x' not in shot and pg.locator('[data-a="exp"]:not([disabled])').count()) else ('lob' if k==2 else 'atk')
                    if a=='exp': shot.add('x')
                    pg.click(f'[data-a="{a}"]'); pg.wait_for_timeout(120)
                    if k==0 and 'r' not in shot: shot.add('r'); pg.screenshot(path=f'{out}/m2_roll.png')
                    if pg.locator('#tray:not([disabled])').count(): pg.click('#tray')
            A.wait_for_timeout(250)
            if 'v' not in shot and B.locator('.rollbox:not(.old)').count(): shot.add('v'); B.screenshot(path=f'{out}/m2b_reveal.png')
            if 'f' not in shot and C.locator('#app.final #tray').count() and C.locator('#overlay').is_hidden(): shot.add('f'); C.screenshot(path=f'{out}/m4_final.png')
        B.wait_for_timeout(300); B.screenshot(path=f'{out}/m5_verdict.png')
        print('finished', done, 'room', code)
        if done:
            A.click('#again'); B.wait_for_selector('#nick'); print('back to lobby ok')
        b.close()
finally:
    srv.terminate()
print('errors', errs)
