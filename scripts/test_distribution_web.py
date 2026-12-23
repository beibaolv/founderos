"""Browser acceptance and read-only source policy regression."""
import json, threading
from pathlib import Path
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
data=json.loads((ROOT/'distribution-data.js').read_text().split('=',1)[1].rstrip().rstrip(';'))
snap=json.loads((ROOT/'live/latest.json').read_text())
ids={c['id'] for c in data['channels']}
assert len(ids)==len(data['channels'])==58
assert set(snap['sourcePolicy']['daily']+snap['sourcePolicy']['manualReview']+snap['sourcePolicy']['inactive'])<=ids
assert {c['id'] for c in snap['intelligence']['candidates']}=={p['id'] for p in data['plans'] if p['id']!='tradeguard'}
assert all(set(p['channels'])<=ids for p in data['plans'])
assert set(snap['sourcePolicy']['daily'])=={a['source'] for a in snap['audits']}
assert len(snap['sourceHealth']['rows'])==6
server=ThreadingHTTPServer(('127.0.0.1',0),partial(SimpleHTTPRequestHandler,directory=str(ROOT)))
threading.Thread(target=server.serve_forever,daemon=True).start()
try:
    with sync_playwright() as p:
        browser=p.chromium.launch(args=['--no-sandbox'])
        page=browser.new_page(viewport={'width':1440,'height':900})
        errors=[]
        page.on('pageerror',lambda e:errors.append(str(e)))
        url=f'http://127.0.0.1:{server.server_port}/'
        page.goto(url)
        page.get_by_role('link',name='推广渠道').click()
        page.locator('.channel').first.wait_for()
        assert page.locator('.channel').count()==58
        page.locator('#search').fill('Product Hunt')
        assert page.locator('.channel').count()==1
        card=page.locator('.channel')
        assert '$0 基础发布' in card.inner_text()
        card.locator('summary').click()
        card.get_by_label('Product Hunt 实验产品').select_option('TradeGuard')
        for name,value in [('有效访问（去重）','20'),('激活用户','5'),('现金支出 $','10'),('归因收入 $','15'),('工时','2'),('观察期间','TEST ONLY')]:
            card.get_by_label('Product Hunt '+name,exact=True).fill(value)
        card.get_by_role('button',name='保存本地记录').click()
        assert '25.0%' in card.locator('output').inner_text()
        assert '$2.00' in card.locator('output').inner_text()
        assert '50.0%' in card.locator('output').inner_text()
        page.reload()
        page.locator('#search').fill('Product Hunt')
        card=page.locator('.channel')
        card.locator('summary').click()
        assert card.get_by_label('Product Hunt 实验产品').input_value()=='TradeGuard'
        assert card.get_by_label('Product Hunt 激活用户').input_value()=='5'
        card.get_by_label('Product Hunt 激活用户').fill('21')
        card.get_by_role('button',name='保存本地记录').click()
        assert '不能超过' in card.locator('output').inner_text()
        card.get_by_role('button',name='清除记录').click()
        assert '未测量' in card.locator('output').inner_text()
        page.locator('#reset').click()
        page.locator('#product').select_option('TradeGuard')
        page.locator('#cost').select_option('免费')
        assert page.locator('.channel').count()>0
        assert page.locator('.channel').count()<58
        page.locator('#search').fill('no-results-421123')
        assert page.get_by_text('没有符合条件的渠道。请调整筛选。').is_visible()
        page.get_by_role('button',name='机会 × 获客').click()
        assert page.locator('[data-opportunity]').count()==8
        page.locator('[data-opportunity="qa"]').get_by_role('button',name='Show HN · 免费').click()
        assert page.locator('.channel[data-id="hnshow"]').count()==1
        page.get_by_role('button',name='TradeGuard 实战').click()
        assert sum(int(r.inner_text()) for r in page.locator('.mix-row > span').all())==100
        page.reload()
        assert page.locator('#tradeguard').is_visible()
        for view in ['catalog','opportunities','tradeguard']:
            page.locator(f'[data-view="{view}"]').click()
            page.set_viewport_size({'width':390,'height':844})
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'),view
        assert not errors,errors
        browser.close()
        print('PASS distribution: 50 archived + 8 added / filter / acquisition / local ROI + persistence / validation / mobile / navigation')
finally: server.shutdown()
