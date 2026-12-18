"""Synthetic measurement fixtures only; never published."""
import copy
import unittest
from gate_review import build
from opportunity_score import SPECS,calculate
from discover import WEIGHTS
from test_positive_evidence import fixture,DAY

def score_fixture():
    c,e,a,g,p=fixture()
    specs=[
      (24,30,'2026-09-19',dict(distinctOrganizations=True,weeklyRecurrence=True)),
      (33,30,'2026-11-18',dict(previousStart='2026-10-19',previousEnd='2026-11-17',sameMarketBoundary=True,distinctOrganizations=True,settledOnly=True)),
      (3,30,'2026-11-18',dict(distinctOrganizations=True,settledOnly=True,allQualifiedIncluded=True)),
      (15,30,DAY,dict(bestAvailable=True,sameTasks=True,endToEnd=True,alternativesTested=3)),
      (27,30,DAY,dict(sameTasks=True,endToEnd=True,includesHumanReview=True)),
      (7,10,'2026-11-18',dict(fte=2,predeclaredScope=True,includesAllLabor=True)),
      (5,100,'2026-11-18',dict(distinctOrganizations=True,settledOnly=True,allQualifiedIncluded=True,includesAcquisitionCost=True)),
      (400,1000,'2026-11-18',dict(currency='USD',netSettledRevenue=True,fullyLoaded=True,includesHumanReview=True,sampleCount=30)),
    ]
    records=[]
    for (dim,(key,unit,method,*_)),(n,de,start,extra) in zip(SPECS.items(),specs):
        details=dict(numerator=n,denominator=de,independent=True,predefinedCriteria=True,method=method,protocolId='fixture-'+key+'-protocol',datasetId='fixture-'+key+'-data',**extra)
        from datetime import date
        raw,_,_=calculate(dim,details,date.fromisoformat(start),date.fromisoformat(DAY))
        refs=[]
        for i,(source,host,kind) in enumerate(zip(('github','hn'),('github.com','news.ycombinator.com'),('score-study-'+key,'score-verification-'+key))):
            eid=f'score-{key}-{i}';refs.append(eid)
            e[eid]=dict(id=eid,subject='Synthetic score fixture',summary='Test only',kind=kind,source=source,period=DAY,observed=DAY,value=float(raw),unit=unit,url=f'https://{host}/{eid}')
        c[0]['ids'].extend(refs)
        records.append(dict(id='record-'+key,candidateId='example',dimension=dim,scope='target-workflow',buyer=c[0]['buyer'],workflow=c[0]['wedge'],eventId='score-event-'+key,windowStart=start,windowEnd=DAY,reviewedAt=DAY,status='verified',evidenceId=refs[0],corroborationId=refs[1],details=details))
    return c,e,a,g,p,dict(schemaVersion=1,records=records)

class ScoreTests(unittest.TestCase):
    def review(self,edit=None,as_of=DAY):
        c,e,a,g,p,s=score_fixture()
        if edit:edit(c,e,a,g,p,s)
        return build(c,e,a,doc=g,as_of=as_of,proof_doc=p,score_doc=s)['example']
    def test_full_exact_weights_and_separate_gates(self):
        r=self.review()
        expected=dict(zip(WEIGHTS,[80,33.33,50,50,90,70,50,60]))
        self.assertEqual(r['scoreDimensions'],expected)
        self.assertEqual(r['opportunityScore'],60.0)
        self.assertEqual(r['passed'],2)
        self.assertEqual(r['scoreWeights'],WEIGHTS)
    def test_missing_no_reallocation(self):
        r=self.review(lambda c,e,a,g,p,s:s['records'].pop())
        self.assertIsNone(r['opportunityScore']);self.assertIsNone(r['scoreDimensions']['低运营成本'])
        self.assertEqual(r['scoreDimensions']['真实需求'],80)
    def test_each_dimension_isolated(self):
        for i,k in enumerate(WEIGHTS):
            r=self.review(lambda c,e,a,g,p,s:s.update(records=[s['records'][i]]))
            self.assertEqual([d for d,v in r['scoreDimensions'].items() if v is not None],[k])
            self.assertIsNone(r['opportunityScore'])
    def test_disputed_stale_and_adverse(self):
        r=self.review(lambda c,e,a,g,p,s:s['records'][0].update(status='disputed'))
        self.assertIsNone(r['scoreDimensions']['真实需求']);self.assertIsNone(r['opportunityScore'])
        r=self.review(as_of='2027-04-01');self.assertTrue(all(v is None for v in r['scoreDimensions'].values()))
        def adverse(c,e,a,g,p,s):
            s['records'][1]['details']['numerator']=15
            for k in ('score-growth-0','score-growth-1'):e[k]['value']=-50
        r=self.review(adverse);self.assertEqual(r['scoreDimensions']['市场增长'],0);self.assertLess(r['opportunityScore'],60)
    def test_invalid_input(self):
        edits=[
          lambda c,e,a,g,p,s:s['records'][0].update(scope='adjacent-workflow'),
          lambda c,e,a,g,p,s:s['records'][1]['details'].update(previousEnd='2026-11-16'),
          lambda c,e,a,g,p,s:s['records'][2]['details'].update(settledOnly=False),
          lambda c,e,a,g,p,s:s['records'][3]['details'].update(alternativesTested=2),
          lambda c,e,a,g,p,s:s['records'][4]['details'].update(includesHumanReview=False),
          lambda c,e,a,g,p,s:s['records'][5]['details'].update(fte=4),
          lambda c,e,a,g,p,s:s['records'][6]['details'].update(denominator=99),
          lambda c,e,a,g,p,s:s['records'][7]['details'].update(fullyLoaded=False),
          lambda c,e,a,g,p,s:e['score-demand-0'].update(kind='budget'),
          lambda c,e,a,g,p,s:e['score-growth-1'].update(unit='stars'),
          lambda c,e,a,g,p,s:e['score-demand-0'].update(value=81),
          lambda c,e,a,g,p,s:s['records'].append(copy.deepcopy(s['records'][0])),
          lambda c,e,a,g,p,s:s['records'][0].update(reviewedAt='2027-01-01'),
          lambda c,e,a,g,p,s:e['score-demand-0'].update(source='vendor'),
          lambda c,e,a,g,p,s:a[1].update(family='github'),
        ]
        for i,edit in enumerate(edits):
            with self.subTest(i=i),self.assertRaises(ValueError):self.review(edit)
    def test_conflicting_measurements(self):
        def mod(c,e,a,g,p,s):
            r=copy.deepcopy(s['records'][0]);r.update(id='second-demand',eventId='second-event',evidenceId='second-primary',corroborationId='second-corroboration');r['details']['numerator']=15
            for new,old in [('second-primary','score-demand-0'),('second-corroboration','score-demand-1')]:
                row=copy.deepcopy(e[old]);row.update(id=new,value=50,url=row['url']+'-second');e[new]=row;c[0]['ids'].append(new)
            s['records'].append(r)
        self.assertIsNone(self.review(mod)['scoreDimensions']['真实需求'])

if __name__=='__main__':unittest.main()
