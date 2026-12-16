import unittest
from datetime import datetime,timezone,timedelta
from collect import collect,compare,ADAPTERS, WATCH_REPOS, PACKAGES
from urllib.parse import urlsplit,unquote
CLOCK=datetime(2026,12,16,15,tzinfo=timezone.utc)
def fixture(u):
    if "apple.com" in u:
        return {"feed":{"results":[{"id":str(i),"name":f"Example {i}","url":f"https://apps.apple.com/us/app/id{i}"} for i in range(20)]}}
    if "/search/repositories" in u:
        return {"items":[{"id":999,"full_name":"example/new","stargazers_count":10,"html_url":"https://github.com/example/new"}]}
    if "api.github.com/repos/" in u:
        name=u.split("/repos/")[1];return {"id":WATCH_REPOS.index(name)+1,"full_name":name,"stargazers_count":100,"html_url":"https://github.com/"+name}
    if "npmjs.org" in u:
        name=unquote(u.split("last-week/")[1]);return {"package":name,"start":"2026-12-08","end":"2026-12-14","downloads":200}
    if "topstories" in u: return list(range(10))
    if "/item/" in u: return {"type":"story","title":"Fixture story","score":5}
    if "huggingface.co" in u: return [{"id":"sample/ocr","downloads":123}]
    if "modelcontextprotocol.io" in u: return {"servers":[{"server":{"name":"org.test/invoice","version":"1"}}]}
    raise AssertionError(u)
class CollectorTests(unittest.TestCase):
    def test_all_adapters_and_source_identity(self):
        d=collect(fixture,clock=CLOCK)
        self.assertEqual(sum(a["status"]=="ok" for a in d["audits"]),6)
        self.assertEqual(len(d["observations"]),43)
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
if __name__=="__main__":unittest.main()
