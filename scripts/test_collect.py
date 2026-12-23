import unittest
from datetime import datetime,timezone,timedelta
from collect import collect,compare,ADAPTERS, WATCH_REPOS, PACKAGES
from urllib.parse import urlsplit,unquote
CLOCK=datetime(2026,12,16,15,tzinfo=timezone.utc)
def fixture(u):
    if "api.stackexchange.com" in u:return {"total":3}
    if "api.wordpress.org" in u:return {"plugins":[{"slug":"fixture","name":"Fixture","active_installs":100}]}
    if "apple.com" in u:
        return {"feed":{"results":[{"id":str(i),"name":f"Example {i}","url":f"https://apps.apple.com/us/app/id{i}"} for i in range(20)]}}
    if "/search/repositories" in u:
        return {"items":[{"id":999,"full_name":"example/new","stargazers_count":10,"html_url":"https://github.com/example/new"}]}
    if "api.github.com/repos/" in u:
        name=u.split("/repos/")[1];return {"id":WATCH_REPOS.index(name)+1,"full_name":name,"stargazers_count":100,"html_url":"https://github.com/"+name}
    if "npmjs.org" in u:
        name=unquote(u.split("last-week/")[1]);return {"package":name,"start":"2026-12-08","end":"2026-12-14","downloads":200}
    if "topstories" in u: return list(range(10))
    if "askstories" in u: return list(range(10,30))
    if "showstories" in u: return list(range(30,50))
    if "/item/" in u:
        i=int(u.split("/item/")[1].split(".")[0])
        return {"type":"story","title":"Show HN: Fixture launch" if i>=30 else "Ask HN: Looking for an alternative" if i>=10 else "Fixture story","score":5,"time":int(CLOCK.timestamp())}
    if "huggingface.co" in u: return [{"id":"sample/ocr","downloads":123}]
    if "modelcontextprotocol.io" in u: return {"servers":[{"server":{"name":"org.test/invoice","version":"1"}}]}
    raise AssertionError(u)
class CollectorTests(unittest.TestCase):
    def test_gate_audit_all_candidates_and_reference_roles(self):
        from analyze import build
        from discover import WEIGHTS
        a=build(collect(fixture,clock=CLOCK))
        self.assertEqual(len(a['candidates']),8)
        for c in a['candidates']:
            g=c['gateReview']
            self.assertEqual((g['passed'],g['required']),(0,6))
            self.assertEqual(g['scoreWeights'],WEIGHTS)
            self.assertIsNone(g['opportunityScore'])
            self.assertTrue(all(v is None for v in g['scoreDimensions'].values()))
            self.assertTrue(all(r['result']=='UNKNOWN' and r['test'] and r['stop'] and r['missing'] for r in g['gates']))
            pay=next(r for r in g['gates'] if r['gate']=='付费证明')
            self.assertTrue(all(l['role']=='context' for l in pay['links']))
        archive=next(c for c in a['candidates'] if c['id']=='archive')
        gap=next(r for r in archive['gateReview']['gates'] if r['gate']=='现有方案不足')
        self.assertEqual(gap['state'],'MIXED')
        self.assertTrue({'R13','G15'}<={l['evidenceId'] for l in gap['links']})
        self.assertEqual(a['counts']['go'],0)

    def test_gate_audit_input_rejects_false_support_and_unrelated_refs(self):
        import copy,json
        from gate_review import build,ROOT
        candidates=json.loads((ROOT/'research/candidates.json').read_text())
        research=json.loads((ROOT/'research/round.json').read_text())
        ev={e['id']:e for e in research['evidence']}
        base=json.loads((ROOT/'research/gate-review.json').read_text())
        def reject(edit):
            d=copy.deepcopy(base);edit(d['candidates']['construction'])
            with self.assertRaises(ValueError):build(candidates,ev,research['audits'],doc=d)
        reject(lambda c:c.pop('低平台替代风险'))
        reject(lambda c:c['付费证明']['links'][0].update(role='support'))
        reject(lambda c:c['低饱和度']['links'][0].update(evidenceId='F1'))
        reject(lambda c:c['长期痛点']['links'].append(c['长期痛点']['links'][0]))
        reject(lambda c:c['长期痛点'].update(stop=''))
        reject(lambda c:c['长期痛点']['links'][0].update(role='support'))
        reject(lambda c:c['AI 数量级改善'].update(result='PASS'))

    def test_source_health_registry_and_permissions(self):
        from source_health import build,SCOPES
        from analyze import build as analyze
        current=collect(fixture,clock=CLOCK)
        current['intelligence']=analyze(current)
        health=build(current)
        rows={r['id']:r for r in health['rows']}
        self.assertEqual(len(rows),49)
        self.assertEqual(set(SCOPES),set(ADAPTERS))
        self.assertEqual(health['counts'],{'existing-adapter':9,'manual-only':15,'permission-required':9,'unverified':16})
        self.assertEqual(rows['hn']['family'],rows['hnshow']['family'])
        self.assertEqual(rows['github']['family'],rows['starhistory']['family'])
        for src in ('reddit','producthunt','trustmrr','trends'):
            self.assertEqual(rows[src]['access'],'permission-required')
            for field in ('currentCount','lastAttemptAt','lastSuccessfulAt','lastFailureAt','consecutiveFailures'):
                self.assertIsNone(rows[src][field])
        self.assertEqual(sum(r['currentCount'] or 0 for r in rows.values()), len(current['observations']))

    def test_starterstory_link_only_registration(self):
        from source_health import build as health
        from analyze import build as analyze
        from datetime import datetime, timezone
        calls=[]
        def record(url):
            calls.append(url)
            return fixture(url)
        before=collect(record,clock=datetime(2026,12,22,23,59,tzinfo=timezone.utc))
        before['intelligence']=analyze(before)
        self.assertNotIn('starterstory',{r['id'] for r in health(before)['rows']})
        after=collect(record,clock=datetime(2026,12,23,0,0,tzinfo=timezone.utc))
        after['intelligence']=analyze(after)
        result=health(after,[before])
        row=next(r for r in result['rows'] if r['id']=='starterstory')
        self.assertEqual(len(result['rows']),50)
        self.assertEqual(result['counts']['permission-required'],10)
        self.assertEqual(row['access'],'permission-required')
        self.assertEqual(row['autoStatus'],'not-connected')
        self.assertEqual(row['evidenceCount'],0)
        self.assertEqual(row['policyUrl'],'https://legal.hubspot.com/website-terms-of-use')
        for f in ('currentCount','lastAttemptAt','lastSuccessfulAt','lastSuccessfulCount','lastFailureAt','consecutiveFailures'):
            self.assertIsNone(row[f])
        self.assertFalse(any('starterstory.com' in u for u in calls))
        self.assertNotIn('starterstory',ADAPTERS)
        self.assertEqual(after['intelligence']['counts']['evidence'],before['intelligence']['counts']['evidence'])
        self.assertEqual(after['intelligence']['counts']['go'],0)

    def test_source_health_partial_failure_and_recovery(self):
        import copy
        from source_health import build
        from analyze import build as analyze
        first=collect(fixture,clock=CLOCK)
        def bad(u):
            from urllib.error import HTTPError
            if 'apple.com' in u: raise HTTPError(u,403,'blocked',None,None)
            return fixture(u)
        second=collect(bad,clock=CLOCK+timedelta(days=1))
        second['intelligence']=analyze(second)
        row=next(r for r in build(second,[first,first])['rows'] if r['id']=='appstore')
        self.assertEqual(row['autoStatus'],'failed')
        self.assertIsNone(row['currentCount'])
        self.assertEqual(row['lastSuccessfulCount'],20)
        self.assertEqual(row['lastSuccessfulAt'],first['asOf'])
        self.assertEqual(row['lastAttemptAt'],second['asOf'])
        self.assertEqual(row['lastFailureAt'],second['asOf'])
        self.assertEqual(row['consecutiveFailures'],1)
        self.assertIn('do not bypass',row['remediation'])
        third=collect(fixture,clock=CLOCK+timedelta(days=2))
        third['intelligence']=analyze(third)
        row=next(r for r in build(third,[first,second,second])['rows'] if r['id']=='appstore')
        self.assertEqual(row['currentCount'],20)
        self.assertEqual(row['consecutiveFailures'],0)
        self.assertEqual(row['lastFailureAt'],second['asOf'])
        invalid=copy.deepcopy(third); invalid['audits'][0]['count']+=1
        with self.assertRaises(ValueError):build(invalid)
        invalid=copy.deepcopy(third);invalid['audits'].append(invalid['audits'][0])
        with self.assertRaises(ValueError):build(invalid)

    def test_product_watch_provenance(self):
        import json, copy
        from product_watch import validate, ROOT
        data=json.loads((ROOT/"research/product-watch.json").read_text())
        self.assertEqual(validate(data),3)
        invalid=copy.deepcopy(data); invalid["products"][0]["payment"]["growthPct"]=50
        with self.assertRaises(AssertionError):validate(invalid)
        invalid=copy.deepcopy(data); invalid["products"][0]["verdict"]="RESEARCH"
        with self.assertRaises(AssertionError):validate(invalid)

    def test_product_watch_history_does_not_invent_new_payment_dates(self):
        from product_watch import build
        import copy
        current=build()
        self.assertEqual(current['distinctPaymentDates'], {p['id']:1 for p in current['products']})
        replay=build([{'productWatch':current},{'productWatch':current}])
        self.assertEqual(replay['distinctPaymentDates'],current['distinctPaymentDates'])
        self.assertTrue(all(p['payment']['growthPct'] is None for p in replay['products']))
        self.assertTrue(all(p['launchDate'] is None and p['retention'] is None for p in replay['products']))
        # Only an actually different source date counts; no numerical comparison.
        prior=copy.deepcopy(current)
        prior['products'][1]['payment']['asOf']='2026-11-15'
        self.assertEqual(build([{'productWatch':prior}])['distinctPaymentDates']['stowria'],2)

    def test_commercial_history_exact_windows_and_missing(self):
        from commercial_history import build
        from product_watch import build as watch
        import copy
        data=watch()
        product=data['products'][1]
        # Synthetic fixtures only: current/previous separated by 30 days, disjoint windows.
        product['payment'].update(mrrUSD=8,revenue30dUSD=60,revenueWindow={'start':'2026-11-18','end':'2026-12-17','basis':'explicitly-reported'})
        prior=copy.deepcopy(data)
        prior['products'][1]['payment'].update(asOf='2026-11-17',mrrUSD=4,revenue30dUSD=40,revenueWindow={'start':'2026-10-19','end':'2026-11-17','basis':'explicitly-reported'})
        def rows(history,cutoff='2026-12-17'):
            return build(data,history,cutoff)['byProduct']['stowria']
        r=rows([{'productWatch':prior},{'productWatch':prior}])
        self.assertEqual(r['distinctDates'],2)
        c={(x['metric'],x['days']):x for x in r['comparisons']}
        self.assertEqual(c['mrrUSD',30]['growthPct'],100)
        self.assertEqual(c['revenue30dUSD',30]['growthPct'],50)
        self.assertIsNone(c['mrrUSD',7]['growthPct'])
        self.assertIsNone(r['arrUSD'])
        self.assertTrue(all(x['growthPct'] is None for x in rows([{'productWatch':prior}],'2026-12-25')['comparisons']))
        overlap=copy.deepcopy(prior)
        overlap['products'][1]['payment'].update(asOf='2026-12-10',revenueWindow={'start':'2026-11-11','end':'2026-12-10','basis':'explicitly-reported'})
        c={(x['metric'],x['days']):x for x in rows([{'productWatch':overlap}])['comparisons']}
        self.assertEqual(c['revenue30dUSD',7]['reason'],'overlapping-windows')
        self.assertIsNone(c['revenue30dUSD',7]['growthPct'])
        prior['products'][1]['payment'].update(mrrUSD=0,revenueWindow=None)
        c={(x['metric'],x['days']):x for x in rows([{'productWatch':prior}])['comparisons']}
        self.assertEqual(c['mrrUSD',30]['reason'],'zero-base')
        self.assertIsNone(c['mrrUSD',30]['growthPct'])
        self.assertEqual(c['revenue30dUSD',30]['reason'],'unknown-window')

    def test_commercial_history_conflict_identity_and_validation(self):
        from commercial_history import build
        from product_watch import build as watch
        import copy
        data=watch();different=copy.deepcopy(data);different['products'][1]['payment']['processor']='Stripe'
        different['products'][1]['payment']['asOf']='2026-11-17'
        conflict=copy.deepcopy(data);conflict['products'][1]['payment']['mrrUSD']=999
        h=build(data,[{'productWatch':different},{'productWatch':conflict}],'2026-12-17')['byProduct']['stowria']
        self.assertEqual(h['distinctDates'],1)
        self.assertEqual(h['conflictDates'],['2026-12-17'])
        self.assertIsNone(h['observations'][0]['mrrUSD'])
        self.assertTrue(all(x['growthPct'] is None for x in h['comparisons']))
        invalid=copy.deepcopy(data);invalid['products'][1]['payment']['asOf']='2026-12-18'
        with self.assertRaises(ValueError):build(invalid,[],'2026-12-17')
        invalid=copy.deepcopy(data);invalid['products'][1]['payment']['mrrUSD']=True
        with self.assertRaises(ValueError):build(invalid,[],'2026-12-17')
        invalid=copy.deepcopy(data);invalid['products'][1]['payment'].update(revenue30dUSD=10,revenueWindow={'start':'2026-12-01','end':'2026-12-17','basis':'explicitly-reported'})
        with self.assertRaises(ValueError):build(invalid,[],'2026-12-17')

    def test_cross_source_product_evidence(self):
        from product_watch import build
        d=build()['evidenceMap']['byProduct']
        s=d['stowria']
        self.assertEqual(s['reviewState'],'HOLD')
        self.assertEqual(s['demandFamilies'],['google-play','reddit'])
        self.assertEqual(len(s['rows']),10)
        self.assertEqual(len(s['sourceFamilies']),6)
        self.assertEqual(s['targetPayment'],'UNKNOWN')
        self.assertEqual(s['growth'],'UNKNOWN')
        self.assertEqual(s['ongoingFrequency'],'UNKNOWN')
        apple=[r for r in s['rows'] if r['sourceFamily']=='apple']
        self.assertEqual({r['role'] for r in apple},{'payment-self-report','counter'})
        self.assertEqual(len([r for r in s['rows'] if r['sourceFamily']=='google-play']),4)

    def test_cross_source_rejects_ambiguous_and_misclassified_links(self):
        import json,copy,tempfile
        from pathlib import Path
        from product_evidence import build, ROOT
        products=json.loads((ROOT/'research/product-watch.json').read_text())['products']
        doc=json.loads((ROOT/'research/product-evidence.json').read_text())
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);(root/'research').mkdir()
            (root/'research/domains.json').write_text((ROOT/'research/domains.json').read_text())
            def rejected(change):
                bad=copy.deepcopy(doc);change(bad)
                (root/'research/product-evidence.json').write_text(json.dumps(bad))
                with self.assertRaises(ValueError):build(products,root)
            rejected(lambda d:d['rows'][0].update(productId='unknown'))
            rejected(lambda d:d['rows'][0].update(domain='work'))
            rejected(lambda d:d['rows'][0].update(role='payment-platform'))
            rejected(lambda d:d['rows'][0].update(scope='observed-product'))
            rejected(lambda d:d['rows'][0].update(period='2027-01-01'))
            rejected(lambda d:d['rows'].append({**d['rows'][0],'id':'different-id'}))
            rejected(lambda d:d['rows'][0].update(url='javascript:alert(1)'))

    def test_all_adapters_and_source_identity(self):
        d=collect(fixture,clock=CLOCK)
        self.assertEqual(sum(a["status"]=="ok" for a in d["audits"]),9)
        self.assertEqual(len(d["observations"]),94)
        self.assertTrue(all(o["delta"] is None for o in d["observations"]))
        self.assertTrue(all(x["verdict"]=="RESEARCH" for x in d["signals"]))
    def test_partial_failure_no_fake_zero(self):
        def fail(u):
            if "npmjs.org" in u: raise ValueError("blocked")
            return fixture(u)
        d=collect(fail,clock=CLOCK)
        self.assertEqual(next(x for x in d["audits"] if x["source"]=="npm")["status"],"failed")
        self.assertFalse(any(x["source"]=="npm" for x in d["observations"]))
    def test_all_failure(self):
        def fail(u):raise TimeoutError()
        d=collect(fail,clock=CLOCK)
        self.assertEqual(d["observations"],[]);self.assertEqual(d["signals"],[])
    def test_github_delta_and_scope(self):
        prev=collect(fixture,clock=CLOCK)
        def changed(u):
            x=fixture(u)
            if "api.github.com/repos/" in u:x["stargazers_count"]+=7
            return x
        now=collect(changed,prev,clock=CLOCK+timedelta(days=1))
        self.assertTrue(all(x["delta"]==7 for x in now["observations"] if x["source"]=="github" and x["key"]!="999"))
        self.assertTrue(all(x["delta"] is None for x in now["observations"] if x["source"]=="npm"))
    def test_counter_example_bad_shape(self):
        def bad(u):
            if "api.wordpress.org" in u:return {"plugins":[{"slug":"fixture","name":"Fixture","active_installs":100}]}
            if "apple.com" in u:return {"feed":{"results":[]}}
            return fixture(u)
        d=collect(bad,clock=CLOCK)
        self.assertEqual(next(x for x in d["audits"] if x["source"]=="appstore")["status"],"failed")
    def test_rank_positive_up_and_missing_unknown(self):
        d=collect(fixture,clock=CLOCK)
        a=next(x for x in d["observations"] if x["source"]=="appstore")
        old=dict(a,value=10,period="2026-12-15")
        self.assertEqual(compare([a],{"observations":[old]})[0]["delta"],9)
        self.assertIsNone(compare([a],{})[0]["delta"])
    def test_never_requests_reddit(self):
        called=[]
        def record(u):called.append(u);return fixture(u)
        collect(record,clock=CLOCK);self.assertFalse(any("reddit" in u for u in called))
class AnalysisTests(unittest.TestCase):
    def test_evidence_coverage_and_gate(self):
        from analyze import build
        d=collect(fixture,clock=CLOCK);a=build(d)
        self.assertEqual(a["counts"]["registered"],49)
        self.assertEqual(a["counts"]["evidenceDisposition"],60)
        self.assertEqual(a["counts"]["review"]+a["counts"]["context"],len(d["observations"]))
        self.assertEqual(a["counts"]["go"],0)
        self.assertEqual(len(a["candidates"]),8)
        self.assertTrue(all(len(x["gates"])==6 for x in a["candidates"]))
        self.assertTrue(all(x["deltas"]["7"] is None for x in a["githubTrends"]))
    def test_commercial_context_and_unknown_gates(self):
        from analyze import build
        a=build(collect(fixture,clock=CLOCK))
        rows={x['evidenceId']:x for x in a['commercialEvidence']}
        self.assertEqual(set(rows),{'T4','T5','T6'})
        self.assertEqual(rows['T6']['revenue30dUSD'],360)
        self.assertEqual(rows['T6']['mrrUSD'],324)
        self.assertEqual(rows['T6']['revenue30dGrowthPct'],393)
        self.assertIsNone(rows['T4']['revenue30dGrowthPct'])
        self.assertTrue(all(x['arrUSD'] is None and x['scope']=='adjacent-product' for x in rows.values()))
        construction=next(c for c in a['candidates'] if c['id']=='construction')
        self.assertEqual(construction['verdict'],'VALIDATE')
        self.assertIn('未知',construction['gates']['低饱和度'])
        self.assertIn('未验证目标付款',construction['gates']['付费证明'])
        self.assertEqual(set(construction['commercialContextIds']),{'T5'})
    def test_commercial_rejects_budget_price_growth_and_mismatched_unit(self):
        from analyze import commercial_context
        import copy,json
        from pathlib import Path
        e=next(x for x in json.loads((Path(__file__).resolve().parents[1]/'research/round.json').read_text())['evidence'] if x['id']=='T4')
        for kind in ('budget','price','growth','adoption'):
            bad=dict(e,kind=kind)
            with self.assertRaises(ValueError):commercial_context([bad])
        for field,value in [('arrUSD',2460),('revenue30dGrowthPct',50),('scope','direct-payment'),('mrrUSD',True)]:
            bad=copy.deepcopy(e);bad['commercial'][field]=value
            with self.assertRaises(ValueError):commercial_context([bad])
        with self.assertRaises(ValueError):commercial_context([dict(e,value=999)])
    def test_exact_history_and_acceleration(self):
        from analyze import build
        d=collect(fixture,clock=CLOCK)
        old=collect(fixture,clock=CLOCK-timedelta(days=7))
        older=collect(fixture,clock=CLOCK-timedelta(days=14))
        for o in old["observations"]:
            if o["source"]=="github" and o["key"]=="1":o["value"]=80
        for o in older["observations"]:
            if o["source"]=="github" and o["key"]=="1":o["value"]=70
        a=build(d,[old,older]);x=next(x for x in a["githubTrends"] if x["title"]==WATCH_REPOS[0])
        self.assertEqual(x["deltas"]["7"],20);self.assertEqual(x["acceleration7"],10);self.assertIsNone(x["deltas"]["1"])
    def test_adoption_trends_exact_dates_and_nonoverlap(self):
        from analyze import adoption_trends
        d=collect(fixture,clock=CLOCK)
        app=next(o for o in d['observations'] if o['source']=='appstore')
        npm=next(o for o in d['observations'] if o['source']=='npm')
        past={'observations':[dict(app,period='2026-12-09',value=6),dict(npm,period='2026-12-01/2026-12-07',value=100),dict(npm,period='2026-12-07/2026-12-13',value=150)]}
        rows=adoption_trends(d,[past]);a=next(x for x in rows if x['title']==app['title']);n=next(x for x in rows if x['title']==npm['title'])
        self.assertEqual(a['deltas']['7'],5);self.assertEqual(n['deltas']['7'],100);self.assertIsNone(n['deltas']['1']);self.assertIsNone(a['deltas']['30'])
    def test_reject_duplicate_live(self):
        from analyze import build
        d=collect(fixture,clock=CLOCK);d["observations"].append(d["observations"][0])
        with self.assertRaises(ValueError):build(d)
class DiscoveryTests(unittest.TestCase):
    def test_semantic_all_ten_rules_and_ambiguity(self):
        from semantic_review import tag
        cases={'work':'debugging a GitHub repo','health':'fitness tracker','wealth':'personal finance','family':'school schedule','learning':'classroom noise meter','home':'moving boxes','shopping':'price comparison','self':'habit tracker','social':'group chat','fun':'video games'}
        for domain,title in cases.items():self.assertEqual([t['domain'] for t in tag(title)],[domain])
        self.assertEqual({t['domain'] for t in tag('home inventory and price comparison')},{'home','shopping'})
        self.assertEqual(tag('AI app tracking Python classes'),[])
        self.assertEqual(tag('health check API'),[])
    def test_semantic_roles_and_source_identity(self):
        from semantic_review import build
        d=collect(fixture,clock=CLOCK)
        ask=next(o for o in d['observations'] if o['source']=='hn' and 'Ask HN' in o['scope'])
        show=next(o for o in d['observations'] if o['source']=='hnshow')
        ask['title']='Ask HN: home inventory and price comparison'
        show['title']='Show HN: A browser-based noise meter for classrooms'
        # same HN ID in two feeds cannot inflate source count; keep original role from prefix
        dup=dict(ask,source='hnshow');d['observations'].append(dup)
        r=build(d,[d]);rows=r['rows'];a=next(x for x in rows if x['id']=='hn:'+str(ask['key']))
        self.assertEqual(a['routing'],'ambiguous');self.assertEqual(a['role'],'ask-title')
        self.assertEqual(a['sourceFamily'],'hackernews');self.assertTrue(a['current'])
        self.assertEqual(len(rows),len({x['id'] for x in rows}))
        classroom=[x for x in rows if x['topic']=='classroom-noise']
        self.assertEqual({x['role'] for x in classroom},{'supply-title','practice-context','counter'})
        self.assertEqual(r['topicDecisions']['classroom-noise']['decision'],'HOLD')
        self.assertEqual(len(r['domains']),10)
        self.assertEqual(r['counts']['total'],sum(r['counts'][k] for k in ('single','ambiguous','unclassified')))
        # failed/current-absent HN feed leaves historical title marked historical, not current.
        new=dict(d,observations=[x for x in d['observations'] if x['source'] not in ('hn','hnshow')])
        self.assertFalse(next(x for x in build(new,[d])['rows'] if x['id']==a['id'])['current'])
    def test_dynamic_leads_and_domain_counts(self):
        from discover import build
        d=collect(fixture,clock=CLOCK); a=build(d)
        self.assertEqual(len(a['domainCoverage']),10)
        self.assertTrue(all(x['count']==3 for x in a['domainCoverage']))
        self.assertEqual(len(a['leads']),20)
        self.assertTrue(all(x['verdict']=='RESEARCH' and x['opportunityScore'] is None for x in a['leads']))
        self.assertEqual(len(build(d,[d])['leads']),20)
        self.assertFalse(any(x['source']=='hn' for x in a['registry']['entities']))
    def test_launches_dedup_staleness_and_isolation(self):
        from discover import build
        d=collect(fixture,clock=CLOCK)
        a=build(d,[d]);self.assertEqual(len(a['launches']),20)
        self.assertTrue(all(x['inCurrentSample'] and x['publishedAt'] and x['opportunityScore'] is None for x in a['launches']))
        self.assertFalse(any(x['source']=='hnshow' for x in a['registry']['entities']))
        def fail(u):
            if "showstories" in u:raise ValueError("failed")
            return fixture(u)
        new=collect(fail,clock=CLOCK+timedelta(days=1))
        a=build(new,[d]);self.assertEqual(len(a['leads']),20);self.assertEqual(len(a['launches']),20)
        self.assertTrue(all(not x['inCurrentSample'] for x in a['launches']))
        self.assertEqual(next(x['status'] for x in new['audits'] if x['source']=='hnshow'),'failed')
        self.assertEqual(next(x['status'] for x in new['audits'] if x['source']=='hn'),'ok')
    def test_unknown_if_source_failed(self):
        from discover import build
        d=collect(fixture,clock=CLOCK);d['observations']=[o for o in d['observations'] if o['source']!='stackexchange']
        self.assertTrue(all(x['count'] is None for x in build(d)['domainCoverage']))
    def test_source_identity(self):
        from discover import build
        d=collect(fixture,clock=CLOCK); a=build(d,[d])
        ids=[x['id'] for x in a['registry']['entities']];self.assertEqual(len(ids),len(set(ids)))
        self.assertTrue(all(x['periods']==1 for x in a['registry']['entities']))
if __name__=="__main__":unittest.main()

