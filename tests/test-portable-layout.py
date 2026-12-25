#!/usr/bin/env python3
"""Render the production LuCI view in a real browser, with only fs.exec/loader fixtures.
Run: python3 tests/test-portable-layout.py [--theme-css /path/to/argon/base.css --theme-css .../admin.css]
Needs Playwright and Chromium. No router, services, external web requests or user backups.
"""
import argparse
from pathlib import Path
from shutil import which

from playwright.sync_api import sync_playwright

BASE = Path(__file__).resolve().parents[1] / 'htdocs/luci-static/resources/view/tvguard'
FIXTURE = """
function renderView(source, platform) {
    function E(tag, attrs, children) {
        const node = document.createElement(tag);
        for (const [name, value] of Object.entries(attrs || {})) {
            if (typeof value === 'function') node.addEventListener(name, value);
            else node.setAttribute(name, value);
        }
        for (const child of [].concat(children || [])) node.append(child);
        return node;
    }
    const view = { extend:o => o };
    const rpc = { async exec(tool, args) {
        window.calls.push(args);
        const warning=args[2]==='learning'?'learning':args[3]==='plain'?'keys':'none';
        const replies = { status:platform+' · 持久存储就绪',begin:'a'.repeat(32),append:'',
          inspect:'1'.repeat(64)+' '+warning+' 来源：'+platform+'；文件包含：学习文件 3、Bark 推送 ID 2 个；本次恢复（'+args[2]+'）：Bark 推送 ID '+(warning==='none'?2:0)+' 个', apply:'已恢复', undo:'已撤销' };
        return { code:Object.hasOwn(replies,args[0]) ? 0 : 1, stdout:replies[args[0]] || '' };
    }};
    const page = new Function('view','fs','ui','E','L',source)(view,rpc,{},E,{resource:()=>'http://tvg.test/panel.css'});
    window.calls = [];
    return page.load().then(status => document.getElementById('view').append(page.render(status)));
}
"""
def run(browser, width, scheme, args):
    height = 900
    ctx = browser.new_context(viewport={'width':width,'height':height},color_scheme=scheme,locale='zh-CN')
    page = ctx.new_page()
    css = (BASE / 'panel.css').read_text()
    theme = '\n'.join(f.read_text() for f in args.theme_css)
    shell = '<meta name="viewport" content="width=device-width,initial-scale=1"><style>'+theme+'''
      body{font-family:system-ui,"Noto Sans CJK SC",sans-serif;margin:0;padding:16px;color:#263244;background:#fafbfc}
      @media(prefers-color-scheme:dark){body{color:#e0e5ef;background:#20252c}}
      </style><main id="maincontent"><div class="container"><div id="view"></div></div></main>'''
    def route(r):
        if r.request.url == 'http://tvg.test/': r.fulfill(body=shell,content_type='text/html; charset=utf-8')
        elif r.request.url.startswith('http://tvg.test/panel.css?'): r.fulfill(body=css,content_type='text/css')
        else: r.abort()
    page.route('**/*',route)
    page.goto('http://tvg.test/'); page.add_script_tag(content=FIXTURE)
    platform = 'x86' if width > 700 else 'n1'
    page.evaluate('([source,platform])=>renderView(source,platform)',[(BASE/'backup.js').read_text(),platform])
    page.wait_for_function("getComputedStyle(document.querySelector('.tvg-layout')).display === 'grid'")
    def by_role(role,name): return page.get_by_role(role,name=name,exact=True)
    assert page.locator('.tvg-pill').inner_text() == '持久存储已就绪'
    for n, name in [(1,'TV Guard · 备份与恢复'),(2,'导出备份'),(2,'导入恢复')]:
        title=page.get_by_role('heading',level=n,name=name,exact=True)
        assert title.is_visible()
        # Argon's native header::after paints a solid navigation strip over card headings.
        assert title.evaluate("e=>!e.closest('header')")
    inspect, apply = by_role('button','检查备份'), by_role('button','确认恢复')
    assert inspect.is_disabled() and apply.is_disabled()
    assert not by_role('button','恢复导入前快照').is_visible()
    cards=page.locator('.tvg-layout > section')
    c0,c1 = (cards.nth(i).bounding_box() for i in range(2))
    # Cards always share both edges and use their natural heights. Group *fields* side by side on wide screens.
    assert c1['y'] >= c0['y']+c0['height'] and abs(c1['x']-c0['x']) < 2
    assert abs(c0['width']-c1['width']) < 2 and c0['width'] <= 840
    groups = cards.first.locator('.tvg-backup-options > div')
    scope, keys = (groups.nth(i).bounding_box() for i in range(2))
    if width > 700: assert abs(scope['y']-keys['y']) < 2 and keys['x'] >= scope['x']+scope['width']
    else: assert keys['y'] >= scope['y']+scope['height'] and abs(scope['x']-keys['x']) < 2
    assert c1['height'] > c0['height'] + 10
    if args.screenshots and width == 390:
        Path(args.screenshots).mkdir(parents=True,exist_ok=True)
        page.locator('body').click(position={'x':2,'y':2})
        page.screenshot(path=Path(args.screenshots)/f'TVGuard-stacked-{width}-{scheme}.png',full_page=True)
    for which_side in ['export','import']:
        selector = '#tvg-backup-'+which_side
        mode, box = page.locator(selector+'-mode'), page.locator(selector+'-keys')
        label = page.locator('label[for="'+selector[1:]+'-keys"]')
        assert box.is_disabled() and not box.is_checked()
        mode.select_option('portable')
        cb,txt,labelr = box.bounding_box(),label.locator('span').bounding_box(),label.bounding_box()
        line_height = float(label.locator('span').evaluate("e=>getComputedStyle(e).lineHeight.slice(0,-2)"))
        assert abs((cb['y']+cb['height']/2)-(txt['y']+line_height/2)) < 2, (width,scheme,cb,txt)
        assert labelr['height']>=44 and txt['x'] >= cb['x']+cb['width'] and not box.is_disabled()
        label.locator('span').click(); assert box.is_checked()
        assert mode.bounding_box()['width'] <= c0['width']
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.locator('#tvg-backup-file').set_input_files({'name':'synthetic.tvgb','mimeType':'application/octet-stream','buffer':b'test'})
    assert inspect.is_enabled() and apply.is_disabled()
    inspect.click();page.wait_for_function("!Array.from(document.querySelectorAll('button')).find(b=>b.textContent==='确认恢复').disabled")
    assert '检查通过' in cards.nth(1).locator('.tvg-message').inner_text()
    assert page.locator('.tvg-backup-warning').is_hidden()
    if args.screenshots and width == 1280:
        Path(args.screenshots).mkdir(parents=True,exist_ok=True)
        page.locator('body').click(position={'x':2,'y':2})
        page.screenshot(path=Path(args.screenshots)/f'TVGuard-stacked-{width}-{scheme}.png',full_page=True)
    page.once('dialog',lambda d:d.dismiss());apply.click();assert not page.evaluate("calls.some(x=>x[0]==='apply')")
    mode=page.locator('#tvg-backup-import-mode');mode.select_option('learning')
    assert apply.is_disabled() and not page.locator('#tvg-backup-import-keys').is_checked()
    inspect.click()
    warning=page.locator('.tvg-backup-warning')
    warning.wait_for(state='visible')
    assert warning.is_visible() and '本次仅恢复学习记录' in warning.inner_text()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    # The dialog must explain the omitted data, not just say 'are you sure'.
    dialogs=[]
    def accept_narrow(d):
        dialogs.append(d.message)
        d.accept()
    page.once('dialog',accept_narrow);apply.click()
    page.wait_for_function("calls.some(x=>x[0]==='apply' && x[3]==='learning' && x[4]==='plain' && x[5]==='narrow')")
    assert '观看历史、设置、配对和通知内容均不会导入' in dialogs[0]
    assert apply.is_disabled()
    page.locator('summary').click();undo=by_role('button','恢复导入前快照');assert undo.is_visible()
    page.once('dialog',lambda d:d.dismiss());undo.click();assert not page.evaluate("calls.some(x=>x[0]==='undo')")
    print(f'PASS: {width}px {scheme} / {platform}, no overflow, aligned checkbox/label, gated review & confirmation',flush=True)
    ctx.close()

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--theme-css',action='append',default=[],type=Path)
    p.add_argument('--screenshots',type=Path)
    p.add_argument('--chromium',default=which('chromium') or which('google-chrome'))
    args=p.parse_args()
    with sync_playwright() as api:
        browser=api.chromium.launch(executable_path=args.chromium)
        for width in [320,390,768,1280]:
            for scheme in ['light','dark']:run(browser,width,scheme,args)
        browser.close()
