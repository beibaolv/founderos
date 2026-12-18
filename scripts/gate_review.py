"""Auditable review matrix, independent of opportunity ranking or automatic collection.
All existing data are limited signals; typed, independently corroborated proof is optional.
"""
import json
from collections import Counter
from pathlib import Path
from datetime import date
from urllib.parse import urlsplit
from discover import WEIGHTS
from positive_evidence import evaluate, decision
from opportunity_score import evaluate as evaluate_scores, summarize

ROOT=Path(__file__).resolve().parents[1]
GATES=('长期痛点','付费证明','低饱和度','现有方案不足','AI 数量级改善','低平台替代风险')
SCOPES={'target-workflow','adjacent-workflow','market','alternative'}
ROLES={'support','counter','context'}
POLICY='独立门槛，方向性证据不是门槛通过。自述、预算、标价、相邻营收、采用和厂商功能不构成目标实付、低饱和度、数量级改善或低替代风险的直接验证。缺证维度不打分；计数不替代质量。'
def nonempty(x):return isinstance(x,str) and bool(x.strip())

def build(candidates,evidence,audits,root=ROOT,doc=None,as_of=None,proof_doc=None,score_doc=None):
    doc=json.loads((root/'research/gate-review.json').read_text()) if doc is None else doc
    if set(doc)!={'schemaVersion','reviewedAt','candidates'} or doc['schemaVersion']!=1:
        raise ValueError('invalid gate review schema')
    reviewed=date.fromisoformat(doc['reviewedAt'])
    if set(doc['candidates'])!={c['id'] for c in candidates}:raise ValueError('candidate review coverage mismatch')
    family={a['id']:a['family'] for a in audits}
    proofs=evaluate(candidates,evidence,audits,as_of or doc['reviewedAt'],root,proof_doc)
    scores=evaluate_scores(candidates,evidence,audits,as_of or doc["reviewedAt"],root,score_doc)
    result={}
    for c in candidates:
        rows=doc['candidates'][c['id']]
        if set(rows)!=set(GATES):raise ValueError('six independent gates required')
        assessments=[]
        for gate in GATES:
            r=rows[gate]
            if set(r)!={'links','missing','test','stop'} or not all(nonempty(r[k]) for k in ('missing','test','stop')) or not isinstance(r['links'],list):
                raise ValueError('missing falsifiable gate review')
            refs=[]; seen=set()
            for link in r['links']:
                if set(link)!={'evidenceId','role','scope'}:raise ValueError('invalid gate link')
                i,role,scope=link['evidenceId'],link['role'],link['scope']
                if i in seen or i not in c['ids'] or i not in evidence or role not in ROLES or scope not in SCOPES:
                    raise ValueError('duplicate, unrelated or invalid gate evidence')
                seen.add(i); e=evidence[i]
                parsed=urlsplit(e['url'])
                if parsed.scheme!='https' or not parsed.hostname or parsed.username or parsed.password or e['source'] not in family:
                    raise ValueError('invalid source')
                if date.fromisoformat(e['observed'])>reviewed:raise ValueError('future evidence review')
                # The repository has no independently verified target payment or measured result;
                # do not allow a role edit to convert a budget/adoption/vendor claim to proof.
                if role=='support' and (gate not in ('长期痛点','现有方案不足') or e['kind']!='pain' or scope not in ('target-workflow','adjacent-workflow')):
                    raise ValueError('unsupported positive gate evidence')
                if gate=='付费证明' and role!='context':raise ValueError('payment is context only in current evidence schema')
                refs.append({**link,'sourceFamily':family[e['source']]})
            roles={l['role'] for l in refs}
            state='MIXED' if {'support','counter'}<=roles else 'COUNTER' if 'counter' in roles else 'PARTIAL' if 'support' in roles else 'UNKNOWN'
            assessment=dict(gate=gate,state=state,result='UNKNOWN',links=refs,missing=r['missing'],test=r['test'],stop=r['stop'])
            proof_type=dict(zip(GATES,('pain','payment','saturation','gap','benchmark','platform')))[gate]
            typed=proofs.get((c['id'],proof_type),[])
            if typed:
                passed,reason=decision(typed,proof_type,'counter' in roles)
                assessment.update(proofs=typed,proofReason=reason)
                if passed:assessment.update(state='VERIFIED',result='PASS')
            assessments.append(assessment)
        score_rows=scores.get(c["id"],{})
        dimensions,total=summarize(score_rows)
        result[c['id']]=dict(reviewedAt=doc['reviewedAt'],policy=POLICY,gates=assessments,counts=dict(Counter(x['state'] for x in assessments)),passed=sum(x['result']=='PASS' for x in assessments),required=len(GATES),opportunityScore=total,scoreDimensions=dimensions,scoreWeights=WEIGHTS,scoreReason='未建立经验证的八维指标；不把门槛线索计数作为分数，不重新分配缺失权重。')
        if score_rows:
            result[c["id"]].update(scoreMeasurements=score_rows,scoreReason="仅使用90天内独立、同口径测量；冲突/争议/缺失为 UNKNOWN；多条有效值取保守下限，八维齐全才按原权重合成。评分独立于六门槛，不自动 GO。")
    return result
