"""Browser acceptance against the actual published JSON (no replay or fabricated data)."""
import json
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
data = json.loads((ROOT/'live/latest.json').read_text())
class Quiet(SimpleHTTPRequestHandler):
    def log_message(self,*args): pass

server=ThreadingHTTPServer(('127.0.0.1',0),partial(Quiet,directory=str(ROOT)))
threading.Thread(target=server.serve_forever,daemon=True).start()
try:
    with sync_playwright() as p:
        browser=p.chromium.launch(args=['--no-sandbox'])
        page=browser.new_page(viewport={'width':1440,'height':900})
        errors=[]
        page.on('pageerror',lambda e:errors.append(str(e)))
        page.route('https://raw.githubusercontent.com/**',lambda r:r.abort())
        # All three endpoints unavailable: no synthetic scores or blank crash.
        for pattern in ('**/live/latest.json','**/live/v23-baseline.json'):
            page.route(pattern,lambda r:r.abort())
        page.goto(f'http://127.0.0.1:{server.server_port}/')
        page.get_by_text('没有可用快照',exact=True).wait_for()
        assert page.get_by_role('link',name='打开完整历史报告').is_visible()
        assert page.locator('.opp').count()==0
        # Recover the actual pinned public snapshot via retry, with raw still unavailable.
        page.unroute('**/live/latest.json')
        page.get_by_role('button',name='↻ 刷新数据').click()
        page.get_by_role('heading',name='值得优先验证的方向').wait_for()
        assert page.locator('header').get_by_text('站点快照',exact=False).is_visible()
        assert page.locator('.opp').count()==len(data['intelligence']['candidates'])
        assert page.get_by_role('link',name='打开完整历史报告').count()==0
        for label,heading in [('市场需求','供需证据映射'),('增长赢家','新产品商业观察'),
                              ('新线索','场景复核队列'),('我的关注','关注与验证进度'),
                              ('数据与研究底库','数据源验收与覆盖')]:
            page.get_by_role('button',name=label,exact=False).first.click()
            page.get_by_role('heading',name=heading,exact=False).first.wait_for()
        assert page.locator('.source-health-row').count()==len(data['sourceHealth']['rows'])
        page.get_by_role('button',name='机会雷达',exact=False).first.click()
        # Refresh outage must preserve the loaded snapshot with conspicuous error.
        page.route('**/live/latest.json',lambda r:r.abort())
        page.get_by_role('button',name='↻ 刷新数据').click()
        page.get_by_role('link',name='打开完整历史报告').wait_for()
        assert page.locator('.opp').count()==len(data['intelligence']['candidates'])
        assert not errors,errors
        browser.close()
        print('PASS: actual published JSON / every tab / total outage / retry / loaded snapshot retained')
finally:
    server.shutdown()
