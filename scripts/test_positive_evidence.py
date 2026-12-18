"""Synthetic contract fixtures only, never included in research/live files."""
import copy
import unittest
from gate_review import build,GATES
from discover import WEIGHTS
from positive_evidence import evaluate,KINDS,BASIS

DAY='2026-12-17'
def fixture():
    candidate={'id':'example','buyer':'fixture buyer','wedge':'fixture workflow','ids':[]}
    audits=[{'id':s,'family':s} for s in ('github','hn','reddit','g2','capterra','indiehackers','vendor','trustmrr')]
    hosts={'github':'github.com','hn':'news.ycombinator.com','reddit':'reddit.com','g2':'g2.com','capterra':'capterra.com','indiehackers':'indiehackers.com'}
    evidence={}; records=[]
    def add(typ,idx,sources,details,value,unit):
        refs=[]
        for i,(source,kind) in enumerate(zip(sources,('buyer-payment-record','payment-verification') if typ=='payment' else ('independent-benchmark','benchmark-verification'))):
            eid=f'fixture-{idx}-{i}';refs.append(eid)
            evidence[eid]={'id':eid,'subject':f'Fixture {eid}','summary':'Synthetic test only','kind':kind,'source':source,'period':DAY,'observed':DAY,'value':value,'unit':unit,'url':f'https://{hosts[source]}/fixture-{idx}-{i}'}
        candidate['ids'].extend(refs)
        records.append(dict(id=f'proof-{idx}',candidateId='example',type=typ,scope='target-workflow',buyer=candidate['buyer'],workflow=candidate['wedge'],eventId=f'event-{idx}',eventDate=DAY,reviewedAt=DAY,basis='buyer-published-settled-payment' if typ=='payment' else 'independent-reproducible-benchmark',evidenceId=refs[0],corroborationId=refs[1],details=details))
    add('payment',1,('github','hn'),dict(amount=100,currency='USD',status='settled',purpose='target-software-or-paid-pilot'),100,'USD actual payment')
    add('payment',2,('reddit','g2'),dict(amount=50,currency='USD',status='settled',purpose='target-software-or-paid-pilot'),50,'USD actual payment')
    add('benchmark',3,('capterra','indiehackers'),dict(protocolId='fixture-protocol',datasetId='fixture-data',metric='minutes-per-task',baseline=30,ai=3,sampleCount=50,baselineQuality=98,aiQuality=99,endToEnd=True,sameTasks=True,sameWindows=True,baselineWindow={'start':'2026-12-15','end':DAY},aiWindow={'start':'2026-12-15','end':DAY},independent=True,includesHumanReview=True),10,'x end-to-end speedup')
    gates={'schemaVersion':1,'reviewedAt':DAY,'candidates':{'example':{g:dict(links=[],missing='fixture',test='fixture',stop='fixture') for g in GATES}}}
    return [candidate], evidence, audits, gates, {'schemaVersion':1,'records':records}

def market_fixture():
    cs,e,a,g,d=fixture()
    c=cs[0]
    common=dict(protocolId='fixture-market-protocol',datasetId='fixture-market-data',sampleCount=30,affectedCount=24,independent=True,predefinedCriteria=True,windowStart='2026-09-01',windowEnd=DAY)
    specs=[
        ('pain',dict(distinctOrganizations=True,weeklyRecurrence=True),24,'percent target buyers recurrently affected'),
        ('saturation',dict(alternativesAssessed=40,adequateAlternatives=3,discoveryChannels=3,boundedScope=True,includesFreeAndPaid=True,distinctOrganizations=True),6,'percent target buyers with adequate substitute'),
        ('gap',dict(alternativesTested=3,bestAvailable=True,sameTasks=True,endToEnd=True,includesFreeOrManual=True),15,'percent tasks unmet by best incumbent'),
        ('platform',dict(platformsTested=3,currentVersions=True,sameTasks=True,endToEnd=True,structuralBarrier=True,includesNativeAndIntegrations=True),24,'percent tasks unmet by all tested platforms'),
    ]
    for typ,extra,affected,unit in specs:
        refs=[f'fixture-{typ}-{i}' for i in range(2)]
        details={**common,**extra,'affectedCount':affected,'protocolId':f'fixture-{typ}-protocol','datasetId':f'fixture-{typ}-data'}
        for i,(eid,source,host,kind) in enumerate(zip(refs,('github','hn'),('github.com','news.ycombinator.com'),KINDS[typ])):
            e[eid]=dict(id=eid,subject=f'Fixture {eid}',summary='Synthetic only',kind=kind,source=source,period=DAY,observed=DAY,value=round(affected*100/30,2),unit=unit,url=f'https://{host}/{eid}')
        c['ids'].extend(refs)
        d['records'].append(dict(id=f'proof-{typ}',candidateId=c['id'],type=typ,scope='target-workflow',buyer=c['buyer'],workflow=c['wedge'],eventId=f'event-{typ}',eventDate=DAY,reviewedAt=DAY,basis=BASIS[typ],evidenceId=refs[0],corroborationId=refs[1],details=details))
    return cs,e,a,g,d

class MarketEvidenceTests(unittest.TestCase):
    def review(self,edit=None,as_of=DAY):
        c,e,a,g,d=market_fixture()
        if edit:edit(c,e,a,g,d)
        return build(c,e,a,doc=g,as_of=as_of,proof_doc=d)['example']
    def test_all_six_path_independent(self):
        self.assertEqual(self.review()['passed'],6)
        for typ,gate in zip(('pain','payment','saturation','gap','benchmark','platform'),GATES):
            with self.subTest(typ=typ):
                r=self.review(lambda c,e,a,g,d:d.update(records=[x for x in d['records'] if x['type']==typ]))
                self.assertEqual([x['gate'] for x in r['gates'] if x['result']=='PASS'],[gate])
                self.assertIsNone(r['opportunityScore'])
    def test_counter_and_stale(self):
        for i,affected in [(3,17),(4,7),(5,14),(6,23)]:
            def mod(c,e,a,g,d):
                r=d['records'][i];r['details']['affectedCount']=affected
                for k in ('evidenceId','corroborationId'):e[r[k]]['value']=round(affected*100/30,2)
            with self.subTest(i=i):self.assertEqual(self.review(mod)['passed'],5)
        self.assertEqual(self.review(as_of='2027-03-25')['passed'],5)
        self.assertEqual(self.review(as_of='2027-07-01')['passed'],0)
    def test_invalid_method_and_scope(self):
        for idx,field,value in [(3,'windowStart','2026-12-01'),(3,'distinctOrganizations',False),(4,'alternativesAssessed',29),(4,'discoveryChannels',2),(4,'distinctOrganizations',False),(5,'sameTasks',False),(5,'sampleCount',29),(6,'currentVersions',False),(6,'includesNativeAndIntegrations',False),(6,'affectedCount',31),(6,'structuralBarrier','yes')]:
            with self.subTest(field=field),self.assertRaises(ValueError):
                self.review(lambda c,e,a,g,d:d['records'][idx]['details'].update({field:value}))
        for key,value in [('kind','budget'),('unit','stars'),('value',1),('source','vendor')]:
            with self.subTest(key=key),self.assertRaises(ValueError):
                self.review(lambda c,e,a,g,d:e['fixture-gap-0'].update({key:value}))
    def test_inadequate_census_and_barrier(self):
        self.assertEqual(self.review(lambda c,e,a,g,d:d['records'][4]['details'].update(adequateAlternatives=4))['passed'],5)
        self.assertEqual(self.review(lambda c,e,a,g,d:d['records'][6]['details'].update(structuralBarrier=False))['passed'],5)
    def test_manual_counter_blocks(self):
        def mod(c,e,a,g,d):
            g['candidates']['example']['现有方案不足']['links'].append(dict(evidenceId='fixture-gap-0',scope='target-workflow',role='counter'))
        self.assertEqual(self.review(mod)['passed'],5)

class PositiveEvidenceTests(unittest.TestCase):
    def run_review(self,edit=None,as_of=DAY):
        cs,ev,audits,gates,doc=fixture()
        if edit:edit(cs,ev,audits,gates,doc)
        return build(cs,ev,audits,doc=gates,as_of=as_of,proof_doc=doc)['example']
    def test_exact_gates_only_never_scores(self):
        for typ,gate in [('payment','付费证明'),('benchmark','AI 数量级改善')]:
            r=self.run_review(lambda c,e,a,g,d:d.update(records=[x for x in d['records'] if x['type']==typ]))
            self.assertEqual([g['gate'] for g in r['gates'] if g['result']=='PASS'],[gate])
            self.assertEqual(r['passed'],1)
            self.assertEqual(r['scoreWeights'],WEIGHTS)
            self.assertTrue(all(v is None for v in r['scoreDimensions'].values()))
            self.assertIsNone(r['opportunityScore'])
        self.assertEqual(self.run_review()['passed'],2)
    def test_one_payment_is_not_enough(self):
        r=self.run_review(lambda c,e,a,g,d:d.update(records=d['records'][:1]))
        self.assertEqual(r['passed'],0)
    def test_stale_and_refund_conflict(self):
        self.assertEqual(self.run_review(as_of='2027-07-01')['passed'],0)
        r=self.run_review(lambda c,e,a,g,d:d['records'][1]['details'].update(status='refunded'))
        self.assertEqual(r['passed'],1)
        self.assertEqual(next(g for g in r['gates'] if g['gate']=='付费证明')['result'],'UNKNOWN')
    def test_quality_and_minimum_ratio(self):
        r=self.run_review(lambda c,e,a,g,d:d['records'][2]['details'].update(aiQuality=97))
        self.assertEqual(r['passed'],2-1)
        def slow(c,e,a,g,d):
            d['records'][2]['details']['ai']=6
            for i in ('fixture-3-0','fixture-3-1'):e[i]['value']=5
        self.assertEqual(next(g for g in self.run_review(slow)['gates'] if g['gate']=='AI 数量级改善')['result'],'UNKNOWN')
    def test_reject_invalid_typed_inputs(self):
        cases=[
            lambda c,e,a,g,d:d['records'][0].update(scope='adjacent-workflow'),
            lambda c,e,a,g,d:d['records'][0].update(buyer='other buyer'),
            lambda c,e,a,g,d:d['records'][0].update(workflow='other workflow'),
            lambda c,e,a,g,d:e['fixture-1-0'].update(kind='budget'),
            lambda c,e,a,g,d:e['fixture-1-0'].update(source='vendor'),
            lambda c,e,a,g,d:e['fixture-1-0'].update(source='trustmrr'),
            lambda c,e,a,g,d:e['fixture-1-0'].update(unit='USD MRR'),
            lambda c,e,a,g,d:e['fixture-1-0'].update(value=1000),
            lambda c,e,a,g,d:e['fixture-1-0'].update(url='https://example.org/fake'),
            lambda c,e,a,g,d:d['records'].append(copy.deepcopy(d['records'][0])),
            lambda c,e,a,g,d:d['records'][1].update(eventId=d['records'][0]['eventId']),
            lambda c,e,a,g,d:d['records'][0].update(corroborationId=d['records'][0]['evidenceId']),
            lambda c,e,a,g,d:d['records'][0].update(reviewedAt='2027-01-01'),
            lambda c,e,a,g,d:d['records'][0]['details'].update(amount=True),
            lambda c,e,a,g,d:d['records'][2]['details'].update(sameWindows=False),
            lambda c,e,a,g,d:d['records'][2]['details']['aiWindow'].update(start='2026-12-16'),
            lambda c,e,a,g,d:d['records'][2]['details'].update(sampleCount=5),
            lambda c,e,a,g,d:d['records'][2]['details'].update(includesHumanReview=False),
            lambda c,e,a,g,d:d['records'][2]['details'].update(ai=0),
            lambda c,e,a,g,d:a[1].update(family='github'),
        ]
        for i,edit in enumerate(cases):
            with self.subTest(i=i),self.assertRaises(ValueError):self.run_review(edit)
    def test_existing_benchmark_counter_blocks(self):
        def mod(c,e,a,g,d):
            e['counter-fixture']=dict(id='counter-fixture',source='vendor',kind='counter',observed=DAY,url='https://example.com/counter')
            c[0]['ids'].append('counter-fixture')
            g['candidates']['example']['AI 数量级改善']['links'].append(dict(evidenceId='counter-fixture',scope='target-workflow',role='counter'))
        self.assertEqual(self.run_review(mod)['passed'],1)

if __name__=='__main__':unittest.main()
