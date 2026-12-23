"""Browser smoke tests against built static assets, actual historical fallback (no fake metrics)."""
import sys, threading, os, json
from functools import partial
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
class Quiet(SimpleHTTPRequestHandler):
    def log_message(self,*args):pass
    def do_GET(self):
        # Offline replay of pinned actual observations + current manual review.
        # Never persist replay as a fresh live collection.
        if os.getenv('FOUNDEROS_TEST_LATEST')=='1' and self.path=='/live/latest.json':
            from product_watch import build
            data=json.loads((ROOT/'live/latest.json').read_text())
            history=[json.loads(f.read_text()) for f in sorted((ROOT/'live/history').glob('*.json'))]
            from analyze import build as analyze
            data['intelligence']=analyze(data,history)
            data['productWatch']=build(history,as_of=data['asOf'][:10])
            from source_health import build as health_build
            data['sourceHealth']=health_build(data,[json.loads(f.read_text()) for f in sorted((ROOT/'live/history').glob('*.json'))])
            from semantic_review import build as semantic_build
            data['discovery']['semanticReview']=semantic_build(data)
            if 'sourcePolicy' in data:
                from collect import focus_sources
                focus_sources(data)
            body=json.dumps(data,ensure_ascii=False).encode()
            self.send_response(200);self.send_header('Content-Type','application/json; charset=utf-8');self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
            return
        super().do_GET()
server=ThreadingHTTPServer(('127.0.0.1',0),partial(Quiet,directory=str(ROOT)))
threading.Thread(target=server.serve_forever,daemon=True).start()
url=f'http://127.0.0.1:{server.server_port}/'
with sync_playwright() as p:
    browser=p.chromium.launch(args=['--no-sandbox'],**({'executable_path':os.environ['CHROMIUM_PATH']} if os.environ.get('CHROMIUM_PATH') else {}))
    page=browser.new_page(viewport={'width':1440,'height':900})
    errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
    page.route('https://raw.githubusercontent.com/**',lambda r:r.abort())
    latest=os.getenv('FOUNDEROS_TEST_LATEST')=='1'
    if not latest:page.route('**/live/latest.json',lambda r:r.abort())
    page.goto(url)
    page.get_by_role('heading',name='值得优先验证的方向').wait_for()
    assert page.locator('.opp').count()==(8 if latest else 7)
    page.get_by_label('机会状态').select_option('RESEARCH')
    assert page.locator('.opp').count()==(4 if latest else 3)
    page.get_by_label('机会状态').select_option('all')
    page.get_by_role('button',name='深入分析 →').first.click()
    page.get_by_role('dialog').wait_for()
    assert page.get_by_role('heading',name='六项机会门槛').is_visible()
    if latest:
        matrix=page.get_by_role('region',name='逐门槛证据矩阵')
        assert matrix.locator('.gate-detail').count()==7
        assert '已验证通过 0/6' in matrix.inner_text()
        matrix.get_by_text('付费证明',exact=True).click()
        payment=matrix.locator('.gate-detail').filter(has=page.get_by_text('付费证明',exact=True))
        assert '背景/间接线索' in payment.inner_text()
        assert payment.get_by_role('link',name='U1 · 建筑商发票到工程 draw ↗').is_visible()
        matrix.get_by_text('八维评分（独立于硬门槛）',exact=True).click()
        assert matrix.get_by_text('真实需求 · 权重 20%').is_visible()
        assert matrix.get_by_text('UNKNOWN',exact=True).count()>=8
        assert matrix.get_by_text('已测量 0/8',exact=False).is_visible()
    else:
        assert page.get_by_text('历史快照未包含逐门槛证据核验',exact=False).is_visible()
    page.get_by_role('button',name='☆ 加入关注').click()
    page.get_by_label('个人验证阶段').select_option('研究中')
    page.get_by_role('button',name='生成并复制 Brainstorm Prompt').click()
    page.wait_for_timeout(200)
    assert page.get_by_role('button',name='已复制 Prompt ✓').count() or page.get_by_label('手动复制 Prompt').count()
    page.get_by_label('关闭详情').click()
    page.get_by_role('button',name='我的关注').click()
    assert page.locator('.opp').count()==1
    page.reload();page.get_by_role('heading',name='关注与验证进度').wait_for()
    assert page.locator('.opp').count()==1
    page.get_by_role('button',name='深入分析 →').click()
    assert page.get_by_label('个人验证阶段').input_value()=='研究中'
    page.get_by_label('关闭详情').click()
    queue=page.get_by_role('region',name='个性化研究任务队列')
    assert queue.locator('.queue-card').count()==(7 if latest else 6)
    task=queue.locator('.queue-card[data-candidate="construction"]')
    assert queue.locator('.queue-card').first.get_attribute('data-candidate')=='construction'
    assert task.get_by_label('工程款申请与供应商发票自动化 研究阶段').input_value()=='研究中'
    if latest:
        assert task.get_by_label('工程款申请与供应商发票自动化 验证门槛').input_value()==''
        task.get_by_label('工程款申请与供应商发票自动化 验证门槛').select_option('付费证明')
        assert task.get_by_text('付费证明 · UNKNOWN',exact=True).is_visible()
        task.get_by_text('任务关联证据',exact=False).click()
        assert task.get_by_role('link',name='U1 · 建筑商发票到工程 draw ↗').is_visible()
    else:
        assert task.get_by_text('历史快照无逐项核验',exact=False).is_visible()
    queue.get_by_label('仅关注方向').check()
    assert queue.locator('.queue-card').count()==1
    requests=[]
    page.on('request',lambda req:requests.append((req.method,req.url)))
    task.get_by_label('工程款申请与供应商发票自动化 研究阶段').select_option('已暂停')
    assert queue.locator('.queue-card').count()==0
    queue.get_by_label('研究队列范围').select_option('inactive')
    assert queue.locator('.queue-card').count()==1
    assert task.get_by_text('个人已暂停',exact=True).count()>=1
    task.get_by_label('工程款申请与供应商发票自动化 研究阶段').select_option('已否决')
    assert task.get_by_text('个人已否决',exact=True).count()>=1
    assert requests==[],requests
    page.reload();page.get_by_role('heading',name='关注与验证进度').wait_for()
    queue=page.get_by_role('region',name='个性化研究任务队列')
    queue.get_by_label('研究队列范围').select_option('inactive')
    task=queue.locator('.queue-card[data-candidate="construction"]')
    assert task.get_by_label('工程款申请与供应商发票自动化 研究阶段').input_value()=='已否决'
    task.get_by_label('工程款申请与供应商发票自动化 研究阶段').select_option('验证中')
    queue.get_by_label('研究队列范围').select_option('active')
    assert task.get_by_label('工程款申请与供应商发票自动化 研究阶段').input_value()=='验证中'
    if latest:
        assert task.get_by_label('工程款申请与供应商发票自动化 验证门槛').input_value()=='付费证明'
    page.set_viewport_size({'width':390,'height':844})
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    page.set_viewport_size({'width':1440,'height':900})
    if latest:
        page.get_by_role('button',name='机会雷达',exact=False).first.click()
        archive=page.locator('.opp').filter(has=page.get_by_role('heading',name='本地文档档案的漏检诊断与修复',exact=True))
        archive.get_by_role('button',name='深入分析 →').click()
        matrix=page.get_by_role('region',name='逐门槛证据矩阵')
        matrix.get_by_text('现有方案不足',exact=True).click()
        assert matrix.get_by_role('link',name='G15 · Paperless-ngx 多词搜索修复 ↗').is_visible()
        assert matrix.get_by_role('link',name='R13 · Paperless-ngx 多词搜索漏检 ↗').is_visible()
        assert matrix.get_by_role('link',name='G16 · Paperless-ngx v3.1.0 发布修复 ↗').is_visible()
        page.get_by_label('关闭详情').click()
    page.get_by_role('button',name='市场需求',exact=False).first.click()
    assert page.locator('.domainGrid .domain').count()==10
    if latest:
        assert page.get_by_role('heading',name='供需证据映射').is_visible()
        section=page.get_by_role('region',name='跨来源场景映射')
        card=section.locator('article').filter(has=page.get_by_role('heading',name='Stowria · home'))
        assert card.is_visible()
        card.get_by_text('供需证据链 · 10 条 · 6 个来源族').click()
        assert card.get_by_text('相邻产品付款自述 · 相邻产品 · apple ·',exact=False).is_visible()
        assert card.get_by_text('目标客户实付：未知',exact=False).is_visible()
    page.get_by_role('button',name='增长赢家',exact=False).first.click()
    assert page.get_by_role('heading',name='新产品商业观察').is_visible()
    if latest:
        assert page.locator('.productwatch').count()==3
        assert page.get_by_text('历史过期 · 非当前收入',exact=False).is_visible()
        assert page.get_by_text('30日可比增长：未知',exact=False).count()==3
        page.get_by_label('搜索当前视图').fill('Stowria')
        assert page.locator('.productwatch').count()==1
        page.get_by_text('下一次同口径 MRR 核验').click()
        assert page.locator('.payment-review').get_by_text('历史日期不可补造',exact=False).is_visible()
        assert page.locator('.payment-review li').count()==3
        page.get_by_text('日期与增长核验 · 2 个来源日期').click()
        history=page.locator('.commercial-history')
        assert history.get_by_role('link',name='2026-12-15 ↗').is_visible()
        assert history.get_by_role('link',name='2026-12-17 ↗').is_visible()
        assert history.get_by_text('缺精确日期观测').count()==6
        assert page.get_by_role('link',name='补充直接竞品反证 ↗').get_attribute('href')=='https://getremio.com/'
        page.get_by_text('供需证据链 · 10 条 · 6 个来源族').click()
        assert page.get_by_text('相邻产品付款自述 · 相邻产品 · apple ·',exact=False).is_visible()
        assert page.locator('.productwatch').get_by_text('暂缓',exact=True).is_visible()
        page.get_by_label('搜索当前视图').fill('Itemtopia')
        assert page.locator('.productwatch').count()==1
        page.get_by_label('搜索当前视图').fill('')
        page.set_viewport_size({'width':390,'height':844})
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        page.set_viewport_size({'width':1440,'height':900})
    else:
        assert page.get_by_text('此历史或备用快照没有人工产品观察',exact=False).is_visible()
    assert page.get_by_role('heading',name='GitHub 净 Star 增长').is_visible()
    assert page.get_by_role('heading',name='App Store / npm 历史变化').is_visible()
    page.get_by_role('button',name='新线索',exact=False).first.click()
    section=page.get_by_role('region',name='场景复核队列')
    assert section.is_visible()
    if latest:
        assert section.locator('.semantic-domains button').count()==10
        section.get_by_label('场景领域').select_option('learning')
        assert section.get_by_role('heading',name='课堂噪声管理 · HOLD').is_visible()
        section.get_by_label('场景证据角色').select_option('counter')
        assert section.get_by_role('link',name='Bouncy Balls：免费课堂噪声计 ↗').is_visible()
        section.get_by_label('场景领域').select_option('all')
        section.get_by_label('场景证据角色').select_option('all')
        section.get_by_label('场景路由').select_option('unclassified')
        assert section.locator('.semantic-row').count()>0
        assert section.get_by_role('link',name='Bouncy Balls：免费课堂噪声计 ↗').count()==0
        page.set_viewport_size({'width':390,'height':844})
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        page.set_viewport_size({'width':1440,'height':900})
    else:
        assert section.get_by_text('历史快照没有场景路由结果',exact=False).is_visible()
    assert page.get_by_role('heading',name='未映射市场信号').is_visible()
    assert page.get_by_role('heading',name='新产品发布 · Show HN').is_visible()
    page.get_by_role('button',name='数据与研究底库',exact=False).first.click()
    assert page.get_by_role('link',name='完整 V2.2 历史报告 ↗').is_visible()
    matrix=page.get_by_role('region',name='数据源健康矩阵')
    if latest:
        published=json.loads((ROOT/'live/latest.json').read_text())
        from analyze import build as analyze
        from source_health import build as health_build
        published['intelligence']=analyze(published)
        published['sourceHealth']=health_build(published)
        if 'sourcePolicy' in published:
            from collect import focus_sources
            focus_sources(published)
        expected=published['sourceHealth']
        assert matrix.locator('.source-health-row').count()==len(expected['rows'])
        matrix.get_by_label('源访问权限').select_option('permission-required')
        assert matrix.locator('.source-health-row').count()==expected['counts'].get('permission-required',0)
        if any(r['id']=='starterstory' for r in expected['rows']):
            starter=matrix.locator('.source-health-row').filter(has=page.get_by_role('link',name='Starter Story Data',exact=True))
            assert '未接通 · 未知' in starter.inner_text()
            assert starter.get_by_role('link',name='来源规则/文档 ↗').get_attribute('href')=='https://legal.hubspot.com/website-terms-of-use'
        if any(r['id']=='reddit' for r in expected['rows']):
            row=matrix.locator('.source-health-row').filter(has=page.get_by_role('link',name='Reddit',exact=True)).first
            assert '未接通 · 未知' in row.inner_text()
            assert row.get_by_role('link',name='来源规则/文档 ↗').get_attribute('href')=='https://redditinc.com/policies/developer-terms'
        matrix.get_by_label('源访问权限').select_option('all')
        matrix.get_by_label('源采集状态').select_option('ok')
        assert matrix.locator('.source-health-row').count()==sum(r['autoStatus']=='ok' for r in expected['rows'])
        page.set_viewport_size({'width':390,'height':844})
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        page.set_viewport_size({'width':1440,'height':900})
    else:
        assert matrix.get_by_text('此历史快照没有源健康矩阵',exact=False).is_visible()
    page.get_by_role('button',name='机会雷达',exact=False).first.click()
    page.set_viewport_size({'width':390,'height':844})
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    assert not errors,errors
    page.screenshot(path='/tmp/founderos-v23-mobile.png')
    page.set_viewport_size({'width':1440,'height':900})
    page.screenshot(path='/tmp/founderos-v23-desktop.png')
    print('PASS: candidate count / filter / detail / gates / watch / stage / reload / prompt / demand / winners / new leads / source / mobile / console')
    # Actual browser resilience: corrupt but HTTP-successful newest input,
    # fallback to pinned historical data, then complete refresh failure.
    broken=browser.new_page()
    failures=[]
    broken.on('pageerror',lambda e:failures.append(str(e)))
    broken.route('https://raw.githubusercontent.com/**',lambda r:r.fulfill(status=200,json={'asOf':'2026-12-17','intelligence':{'candidates':[]},'discovery':{'leads':[],'domainCoverage':[]}}))
    broken.route('**/live/latest.json',lambda r:r.fulfill(status=200,json={'schemaVersion':1,'asOf':'invalid'}))
    broken.goto(url)
    broken.get_by_role('heading',name='值得优先验证的方向').wait_for()
    assert broken.get_by_role('status').get_by_text('发布基线',exact=False).is_visible()
    assert broken.locator('.opp').count()==7
    broken.route('**/live/v23-baseline.json',lambda r:r.abort())
    broken.get_by_role('button',name='↻ 刷新数据').click()
    broken.get_by_text('暂时无法读取有效情报快照',exact=False).wait_for()
    assert broken.locator('.opp').count()==7, 'refresh failure must retain valid prior view'
    assert not failures,failures
    broken.close()
    print('PASS: corrupted latest, explicit historical fallback, full failed refresh retains good data')
    browser.close()
server.shutdown()
