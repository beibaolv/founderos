"""Negative tests for the read-only release audit; fixtures never published."""
import copy
import json
from pathlib import Path
import tempfile
import unittest
from verify_release import ROOT, read_snapshot, verify_input, verify_processing, assets, verify_deployment, PAGES, RAW

class ReleaseVerificationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data, cls.history = read_snapshot(ROOT)

    def test_actual_published_structure(self):
        verify_input(self.data)
        self.assertTrue(self.history)

    def test_negative_counts_and_identity(self):
        broken = copy.deepcopy(self.data)
        broken['audits'][0]['count'] += 1
        with self.assertRaisesRegex(ValueError, 'count mismatch'):
            verify_input(broken)
        broken = copy.deepcopy(self.data)
        obs = broken['observations'][0]
        broken['observations'].append(obs)
        next(a for a in broken['audits'] if a['source']==obs['source'])['count'] += 1
        with self.assertRaisesRegex(ValueError, 'duplicate observation'):
            verify_input(broken)

    def test_replay_detects_changed_result(self):
        # Use exact current source research even on a development branch where
        # latest is intentionally the prior release; never publish the fixture.
        from analyze import build as analyze
        from discover import build as discover
        from source_health import build as source_health
        from product_watch import build as product_watch
        data = copy.deepcopy(self.data)
        data['intelligence']=analyze(data,self.history)
        data['sourceHealth']=source_health(data,self.history)
        data['discovery']=discover(data,self.history)
        data['productWatch']=product_watch(self.history,as_of=data['asOf'][:10])
        if 'sourcePolicy' in data:
            from collect import focus_sources
            focus_sources(data)
            data = json.loads(json.dumps(data))
        verify_processing(data,self.history)
        data['intelligence']['counts']['go'] = 1
        with self.assertRaisesRegex(ValueError,'intelligence: published output differs'):
            verify_processing(data,self.history)

    def test_missing_history_and_deployment_mismatch(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory); (root/'live/history').mkdir(parents=True); (root/'assets').mkdir()
            (root/'live/latest.json').write_text(json.dumps(self.data))
            with self.assertRaisesRegex(ValueError,'missing current immutable history'):
                read_snapshot(root)
            index=b'<script src="./assets/x.js"></script><link rel="stylesheet" href="./assets/x.css">'
            paths={'index.html':index,'assets/x.js':b'js','assets/x.css':b'css','legacy.html':b'old','live/latest.json':b'latest'}
            for p,b in paths.items(): (root/p).write_bytes(b)
            responses={PAGES+('' if p=='index.html' else p):b for p,b in paths.items()}
            responses[RAW+'live/latest.json']=b'latest'
            self.assertEqual(len(verify_deployment(root,get=responses.__getitem__)),5)
            responses[PAGES+'assets/x.js']=b'wrong'
            with self.assertRaisesRegex(ValueError,'Pages differs'):
                verify_deployment(root,get=responses.__getitem__)
            self.assertRaises(ValueError,assets,b'<script src="./assets/x.js"></script>')

if __name__ == '__main__':
    unittest.main()
