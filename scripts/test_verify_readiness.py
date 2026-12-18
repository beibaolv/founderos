"""Adversarial published-output tests, no published synthetic fixtures."""
import copy
import tempfile
import unittest
from pathlib import Path
from verify_release import ROOT, read_snapshot,git_hash
from verify_readiness import verify_outcome,verify_trends,verify_protected

class ReadinessTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.data,cls.history=read_snapshot(ROOT)
    def test_actual_outcome_and_protected(self):
        r=verify_outcome(self.data);self.assertEqual(r['gateTotal'],r['candidates']*6)
        self.assertEqual(r['domains'],10)
        self.assertGreater(verify_protected(),0)
        self.assertEqual(set(verify_trends(self.data,self.history)),{'1','7','30','90'})
    def test_bad_source_zero(self):
        d=copy.deepcopy(self.data);next(r for r in d['sourceHealth']['rows'] if r['access']=='permission-required')['currentCount']=0
        with self.assertRaisesRegex(ValueError,'represented as zero'):verify_outcome(d)
    def test_fake_gate_and_score(self):
        d=copy.deepcopy(self.data);r=d['intelligence']['candidates'][0]['gateReview']
        r['gates'][0]['result']='PASS';r['passed']+=1
        with self.assertRaisesRegex(ValueError,'untraceable gate proof'):verify_outcome(d)
        d=copy.deepcopy(self.data);d['intelligence']['candidates'][0]['gateReview']['opportunityScore']=90
        with self.assertRaisesRegex(ValueError,'total score'):verify_outcome(d)
    def test_hidden_ambiguous_and_bad_reference(self):
        d=copy.deepcopy(self.data);next(s for s in d['discovery']['semanticReview']['rows'] if s['routing']=='ambiguous')['routing']='single'
        with self.assertRaisesRegex(ValueError,'ambiguity suppressed'):verify_outcome(d)
        d=copy.deepcopy(self.data);d['intelligence']['candidates'][0]['gateReview']['gates'][0]['links'][0]['evidenceId']='absent'
        with self.assertRaisesRegex(ValueError,'untraceable gate link'):verify_outcome(d)
    def test_fake_growth(self):
        d=copy.deepcopy(self.data);d['intelligence']['githubTrends'][0]['deltas']['90']=12345
        with self.assertRaisesRegex(ValueError,'unmatched trend endpoint'):verify_trends(d,self.history)
        d=copy.deepcopy(self.data);r=next(iter(d['productWatch']['commercialHistory']['byProduct'].values()))['comparisons'][0];r['growthPct']=100
        with self.assertRaisesRegex(ValueError,'unsupported commercial growth'):verify_outcome(d)
    def test_history_changed_or_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);p=root/'legacy.html';p.write_bytes(b'protected')
            m={'schemaVersion':1,'blobs':{'legacy.html':git_hash(b'protected')}}
            self.assertEqual(verify_protected(root,m),1)
            p.write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError,'protected blob changed'):verify_protected(root,m)
            p.unlink()
            with self.assertRaisesRegex(ValueError,'protected blob changed'):verify_protected(root,m)
if __name__=='__main__':unittest.main()
