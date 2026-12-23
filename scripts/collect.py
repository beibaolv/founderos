#!/usr/bin/env python3
"""FounderOS read-only public metrics. No Reddit ingestion, no raw user IDs."""
import json, os, sys, time, urllib.request, urllib.parse, urllib.error
from analyze import build as analyze
from product_watch import build as product_watch
from source_health import build as source_health
from discover import build as discover, ROOT
from datetime import datetime, timezone, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

SOURCES = {
    "stackexchange": ("Stack Exchange API", "https://api.stackexchange.com/docs/advanced-search"),
    "appstore": ("Apple RSS", "https://rss.marketingtools.apple.com/"),
    "github": ("GitHub REST", "https://docs.github.com/en/rest/repos/repos"),
    "npm": ("npm Downloads API", "https://github.com/npm/registry/blob/main/docs/download-counts.md"),
    "hn": ("Hacker News API", "https://github.com/HackerNews/API"),
    "hnshow": ("Hacker News Show HN (same API family)", "https://github.com/HackerNews/API"),
    "huggingface": ("Hugging Face Hub API", "https://huggingface.co/docs/hub/en/api"),
    "wordpress": ("WordPress.org Plugins API", "https://developer.wordpress.org/reference/functions/plugins_api/"),
    "mcp": ("Official MCP Registry", "https://github.com/modelcontextprotocol/registry/blob/main/docs/reference/api/generic-registry-api.md"),
}
WATCH_REPOS = ["heygen-com/hyperframes", "NousResearch/hermes-agent", "block/goose", "docling-project/docling", "PaddlePaddle/PaddleOCR"]
PACKAGES = ["pdf-parse", "@types/pdf-parse", "playwright", "zod", "n8n"]
POLICY = {"reddit":"authorization required; no automated requests", "trends":"approved API or manual export only", "keywordplanner":"Google Ads credentials required", "amazonpoe":"seller login required", "appfigures":"plan/API authorization required", "openrouter":"no verified app-ranking API in this collector"}
NOW = None
TZ = ZoneInfo("America/New_York")

def get_json(url):
    headers = {"User-Agent": "FounderOS-Public-Metrics/2.3", "Accept": "application/json"}
    # Only send GITHUB_TOKEN to api.github.com, never elsewhere.
    if urllib.parse.urlparse(url).hostname == "api.github.com" and os.getenv("GITHUB_TOKEN"):
        headers["Authorization"] = "Bearer " + os.environ["GITHUB_TOKEN"]
        headers["X-GitHub-Api-Version"] = "2022-11-28"
    req = urllib.request.Request(url, headers=headers)
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=18) as r:
                if r.status != 200: raise ValueError("HTTP " + str(r.status))
                raw = r.read(3_000_001)
                if len(raw) > 3_000_000: raise ValueError("response over 3MB")
                return json.loads(raw)
        except urllib.error.HTTPError as ex:
            if ex.code not in (500,502,503,504) or attempt==2: raise
        except (TimeoutError, urllib.error.URLError):
            if attempt==2: raise
        time.sleep(2**attempt)

def require_number(v):
    if isinstance(v,bool) or not isinstance(v,int) or v<0: raise ValueError("expected nonnegative integer")
    return v

def require_text(v):
    if not isinstance(v,str) or not v.strip(): raise ValueError("empty text")
    return v.strip()

def obs(source, key, title, metric, value, unit, period, scope, url):
    require_number(value)
    if not url.startswith("https://"): raise ValueError("expected HTTPS source")
    return dict(source=source,key=require_text(str(key)),title=require_text(title),metric=metric,value=value,unit=unit,period=period,scope=scope,url=url,observedAt=NOW.isoformat())

def apple(fetch):
    out=[]
    for kind in ("top-free",):
        u=f"https://rss.marketingtools.apple.com/api/v2/us/apps/{kind}/20/apps.json"
        data=fetch(u)["feed"]["results"]
        if not isinstance(data,list) or len(data)!=20: raise ValueError("Apple chart must contain 20 entries")
        for i,x in enumerate(data,1):
            out.append(obs("appstore",x["id"],x["name"],"rank",i,"rank",NOW.astimezone(TZ).date().isoformat(),"US Apple apps "+kind,x["url"]))
    return out

def github(fetch):
    out=[]
    repos={}
    for repo in WATCH_REPOS:
        obj=fetch("https://api.github.com/repos/"+repo)
        repos[obj["full_name"]]=obj
    cutoff=(NOW.date()-timedelta(days=30)).isoformat()
    q=urllib.parse.urlencode({"q":f"created:>={cutoff} stars:>=50 archived:false","sort":"stars","order":"desc","per_page":10})
    u="https://api.github.com/search/repositories?"+q
    for item in fetch(u)["items"]:
        repos[item["full_name"]]=item
    for name,x in repos.items():
        out.append(obs("github",x["id"],name,"stars",x["stargazers_count"],"stars",NOW.date().isoformat(),"public repository cumulative",x["html_url"]))
    return out

def npm(fetch):
    out=[]
    for package in PACKAGES:
        u="https://api.npmjs.org/downloads/point/last-week/"+urllib.parse.quote(package,safe="@/")
        x=fetch(u)
        if x.get("package") != package: raise ValueError("npm package identity mismatch")
        start=datetime.strptime(x["start"],"%Y-%m-%d").date()
        end=datetime.strptime(x["end"],"%Y-%m-%d").date()
        if (end-start).days!=6: raise ValueError("not a 7-day window")
        out.append(obs("npm",package,package,"downloads",x["downloads"],"downloads",f"{start}/{end}","rolling last-week 7-day window",u))
    return out

def hn(fetch):
    out=[]
    for feed,limit,scope in [('topstories',10,'HN top 10 story score'),('askstories',20,'HN latest 20 Ask HN story score')]:
        ids=fetch(f"https://hacker-news.firebaseio.com/v0/{feed}.json")[:limit]
        if not isinstance(ids,list) or not ids: raise ValueError("HN no story IDs: "+feed)
        for i in ids:
            item=fetch(f"https://hacker-news.firebaseio.com/v0/item/{i}.json")
            if not item or item.get("type")!="story" or item.get("deleted") or item.get("dead"): continue
            out.append(obs("hn",i,item["title"],"score",item["score"],"points",NOW.date().isoformat(),scope,f"https://news.ycombinator.com/item?id={i}"))
    return out

def hnshow(fetch):
    # A separate feed/adapter so Show HN failure cannot erase Ask HN.
    # This is founder/self-promoted launch evidence, not demand or revenue.
    ids=fetch("https://hacker-news.firebaseio.com/v0/showstories.json")
    if not isinstance(ids,list) or not ids: raise ValueError("HN no Show HN IDs")
    out=[]
    for i in ids[:20]:
        item=fetch(f"https://hacker-news.firebaseio.com/v0/item/{i}.json")
        if not item or item.get("type")!="story" or item.get("deleted") or item.get("dead"): continue
        title=item["title"]
        if not title.lower().startswith("show hn:"): continue
        row=obs("hnshow",i,title,"score",item["score"],"points",NOW.date().isoformat(),"HN latest 20 Show HN story score",f"https://news.ycombinator.com/item?id={i}")
        if isinstance(item.get("time"),int) and not isinstance(item["time"],bool):
            published=datetime.fromtimestamp(item["time"],timezone.utc)
            if published<=NOW: row["publishedAt"]=published.isoformat()
        out.append(row)
    return out

def stackexchange(fetch):
    domains=json.loads((ROOT/'research/domains.json').read_text()); out=[]
    end=NOW.date();start=end-timedelta(days=30)
    for d in domains:
        params={'site':d['site'],'title':d['query'],'fromdate':int(datetime.combine(start,datetime.min.time(),tzinfo=timezone.utc).timestamp()),'todate':int(datetime.combine(end,datetime.min.time(),tzinfo=timezone.utc).timestamp())-1,'filter':'total','pagesize':0}
        u="https://api.stackexchange.com/2.3/search/advanced?"+urllib.parse.urlencode(params)
        data=fetch(u)
        out.append(obs('stackexchange',d['id'],d['name']+' · '+d['query'],'questions',data['total'],'questions',f'{start}/{end-timedelta(days=1)}',f"Stack Exchange {d['site']} title query; 30 complete UTC days",u))
    return out

def hf(fetch):
    u="https://huggingface.co/api/models?search=OCR&sort=downloads&direction=-1&limit=10"
    data=fetch(u)
    if not isinstance(data,list) or not data: raise ValueError("HF no results")
    return [obs("huggingface",x["id"],x["id"],"downloads",x["downloads"],"downloads",NOW.date().isoformat(),"Hub reported model downloads; search OCR", "https://huggingface.co/"+x["id"]) for x in data]

def mcp(fetch):
    u="https://registry.modelcontextprotocol.io/v0.1/servers?limit=20&search=invoice&version=latest"
    data=fetch(u)
    servers=data["servers"]
    if not isinstance(servers,list) or not servers: raise ValueError("no MCP records for invoice query")
    seen=set();out=[]
    for entry in servers:
        s=entry["server"]; name=require_text(s["name"])
        if name in seen: continue
        seen.add(name)
        out.append(obs("mcp",name,name,"listing",1,"listing",NOW.date().isoformat(),"MCP Registry search invoice; latest version; first page",u))
    return out

def wordpress(fetch):
    q=urllib.parse.urlencode({"action":"query_plugins","request[search]":"invoice","request[per_page]":15,"request[fields][active_installs]":"true"})
    data=fetch("https://api.wordpress.org/plugins/info/1.2/?"+q)
    plugins=data["plugins"]
    if not isinstance(plugins,list) or not plugins:raise ValueError("no WordPress plugins")
    return [obs("wordpress",x["slug"],x["name"],"activeInstalls",x["active_installs"],"active installs",NOW.date().isoformat(),"WordPress plugin search invoice; first page; platform rounded count","https://wordpress.org/plugins/"+x["slug"]+"/") for x in plugins]

ADAPTERS={"appstore":apple,"github":github,"npm":npm,"hn":hn,"hnshow":hnshow,"huggingface":hf,"mcp":mcp,"wordpress":wordpress,"stackexchange":stackexchange}

def key(o):return (o["source"],o["key"],o["metric"],o["unit"],o["scope"])

def compare(now,old):
    """No cross-source comparison; missing input is unknown, never zero."""
    previous={key(o):o for o in old.get("observations",[])}
    result=[]
    for o in now:
        p=previous.get(key(o)); change=None; kind="baseline"
        if p and o["period"]!=p["period"]:
            if o["metric"]=="rank":
                change=p["value"]-o["value"];kind="rank movement; positive=up"
            elif o["source"]=="github" and o["metric"]=="stars":
                change=o["value"]-p["value"];kind="net stars between snapshots"
            elif o["source"]=="npm":
                # No change calculation for overlapping rolling weeks.
                if o["period"].split("/")[0]>p["period"].split("/")[-1]:
                    change=o["value"]-p["value"];kind="nonoverlapping 7-day download delta"
        elif p: kind="same period; no delta"
        result.append(dict(o,delta=change,comparison=kind,previousPeriod=p["period"] if p else None))
    return result

# Keep historical evidence and fixtures intact. Only the active research
# set is polled or counted in the current dashboard's health denominator.
DAILY = ("appstore", "github", "hn")
REVIEW = ("trustmrr", "upwork", "vendor")

def focus_sources(data):
    from collections import Counter
    active = DAILY + REVIEW
    intel, health = data["intelligence"], data["sourceHealth"]
    catalog = intel["sourceCoverage"]
    if not set(active).issubset({row["id"] for row in catalog}):
        raise ValueError("missing active source")
    data["sourcePolicy"] = dict(daily=DAILY, manualReview=REVIEW,
        inactive=[row["id"] for row in catalog if row["id"] not in active],
        scope="Current research only. Prior evidence and launch channels remain separate.")
    intel["sourceCoverage"] = [row for row in catalog if row["id"] in active]
    intel["counts"]["registered"] = len(active)
    health["rows"] = rows = [row for row in health["rows"] if row["id"] in active]
    health["counts"] = dict(Counter(row["access"] for row in rows))
    health["statusCounts"] = dict(Counter(row["autoStatus"] for row in rows))
    data["discovery"]["launches"] = []

def collect(fetch=get_json, old=None, clock=None, sources=None):
    global NOW
    NOW=clock or datetime.now(timezone.utc)
    if NOW.tzinfo is None: raise ValueError("timezone-aware clock required")
    audits=[];observations=[]
    for k in (ADAPTERS if sources is None else sources):
        ad=ADAPTERS[k]
        try:
            records=ad(fetch)
            if not records or len({key(x) for x in records})!=len(records): raise ValueError("empty/duplicate observations")
            observations.extend(records)
            audits.append({"source":k,"name":SOURCES[k][0],"status":"ok","count":len(records),"docs":SOURCES[k][1],"method":"public documented endpoint","error":None})
        except Exception as ex:
            # Reason only; avoid logging request header/credentials/response.
            error=("HTTP "+str(ex.code)) if isinstance(ex,urllib.error.HTTPError) else type(ex).__name__+": "+str(ex)[:160] if isinstance(ex,(ValueError,KeyError)) else type(ex).__name__
            audits.append({"source":k,"name":SOURCES[k][0],"status":"failed","count":0,"docs":SOURCES[k][1],"method":"public documented endpoint","error":error})
    observations=compare(observations,old or {})
    # Source-specific ranked observations only; no cross-unit opportunity score.
    signals=[]
    rules=[
        ("appstore","rank","榜单名次：验证需求及竞争，不代表收入"),
        ("github","stars","项目关注：有净星标变化才可判断增长"),
        ("npm","downloads","开发者采用代理：下载不等于独立用户"),
        ("hn","score","社区关注：人工核查是否为真实用户需求"),
        ("hnshow","score","产品发布自述：非独立需求或收入证据"),
        ("huggingface","downloads","模型供给/使用线索：不代表产品付费"),
        ("mcp","listing","生态供给：需验证真实使用与竞争"),
        ("wordpress","activeInstalls","插件采用量代理：舍入统计，非付费或实际活跃客户"),
    ]
    for src,metric,note in rules:
        rs=[x for x in observations if x["source"]==src and x["metric"]==metric]
        # free and paid chart are separate
        for scope in sorted({x["scope"] for x in rs}):
            subset=[x for x in rs if x["scope"]==scope]
            if src=="github" and any(x["delta"] is not None for x in subset):
                subset=sorted(subset,key=lambda x:(x["delta"] is None,-(x["delta"] or 0),x["title"]))
            else:
                subset=sorted(subset,key=lambda x: (x["value"] if metric=="rank" else -x["value"],x["title"]))
            for row in subset[:3]:
                signals.append({"source":src,"key":row["key"],"title":row["title"],"metric":metric,"scope":scope,"value":row["value"],"unit":row["unit"],"period":row["period"],"delta":row["delta"],"url":row["url"],"assessment":note,"verdict":"RESEARCH"})
    return {"schemaVersion":1,"mode":"live-public-api","asOf":NOW.isoformat(),"audits":audits,"observations":observations,"signals":signals,"notAutomated":POLICY,"opportunityStatus":"Evidence only. No automatic GO or payment claims."}

def main():
    dest=Path(sys.argv[1] if len(sys.argv)>1 else "live")
    dest.mkdir(parents=True,exist_ok=True)
    last=dest/"latest.json"
    old=json.loads(last.read_text()) if last.exists() else {}
    data=collect(old=old, sources=DAILY)
    good=sum(a["status"]=="ok" for a in data["audits"])
    print(json.dumps(data["audits"],ensure_ascii=False,indent=2))
    if good==0:
        print("FAIL: zero successful adapters. Prior latest preserved.",file=sys.stderr)
        return 2
    history=[json.loads(p.read_text()) for p in sorted((dest/"history").glob("*.json")) if p.is_file()]
    data["intelligence"]=analyze(data,history)
    data["sourceHealth"]=source_health(data,history)
    data["discovery"]=discover(data,history)
    data["productWatch"]=product_watch(history,as_of=data["asOf"][:10])
    focus_sources(data)
    stamp=datetime.fromisoformat(data["asOf"]).strftime("%Y%m%dT%H%M%SZ")
    serialized=json.dumps(data,ensure_ascii=False,indent=2)+"\n"
    hist=dest/"history";hist.mkdir(exist_ok=True)
    (hist/(stamp+".json")).write_text(serialized,encoding="utf-8")
    tmp=last.with_suffix(".tmp");tmp.write_text(serialized,encoding="utf-8");tmp.replace(last)
    print(f"PASS: {good}/{len(DAILY)} API adapters; {len(data['observations'])} observations; {len(data['signals'])} research leads.")
    return 0

if __name__=="__main__":sys.exit(main())
