"""把逐项实质审查绑定到当前实物；不以哈希代替数学、教学或视觉判断。"""
from pathlib import Path
import hashlib,json
O=Path(__file__).resolve().parent
ROOT=O.parents[3]

def run(root=None):
    root=Path(root or ROOT);out=root/O.relative_to(ROOT)
    read=lambda name:json.loads((out/name).read_text(encoding='utf-8-sig'))
    q=read('全原问验据审计.json');c=read('全概念深审.json');v=read('全概念复核与图审.json')
    deps=read('全部原问前置回归结果.json');repair=read('必要修复回归.json')
    checks=[];files={};errors=[];superseded=[]
    def check(name,ok):
        checks.append(dict(name=name,passed=bool(ok)))
        if not ok:errors.append(name)
    def bind(path,digest):
        current=v['changedSourceHashes'].get(path)
        if current and current!=digest:
            superseded.append(dict(path=path,priorEvidenceSHA256=digest,currentReadbackSHA256=current,
                authority='全概念复核与图审.json对应实修内容及关联亲核'))
            digest=current
        if path in files and files[path]!=digest:errors.append('证据冲突:'+path)
        files[path]=digest
    check('247父题及274范围完整且每题有具体核算',len(q['parents'])==247 and len(q['ranges'])==274
        and q['coverageAuditComplete'] and q['currentAllQuestionMathEvidenceAvailable']
        and all(p['actualEvidence'].get('independentDerivation') for p in q['parents'])
        and not q['coverage']['missingOriginalRanges'] and not q['coverage']['unexpectedRanges'] and not q['coverage']['T1Errors'])
    check('190类型35复验五完整保持11自编均有逐项实核',len(q['training']['typeRows'])==190
        and len(q['training']['retestRows'])==35 and len(q['training']['completeRetentionRows'])==5
        and len(q['training']['selfAuthoredBankRows'])==11)
    check('54概念全部正文实际核读且四项/新增图项复核通过',len(c['events'])==54
        and all(e['textReadComplete'] for e in c['events']) and v['passed']
        and all(f.get('status')=='fixed_and_readback_passed' for f in v['findings']))
    for rel,source in c['sourceIndex'].items():bind(rel,v['changedSourceHashes'].get(rel,source['sha256']))
    for rel,digest in v['changedSourceHashes'].items():bind(rel,digest)
    check('44图逐张实际看像素且用途时机已审',len(v['figures'])==44 and all(f['pixelRead'] for f in v['figures']))
    for figure in v['figures']:bind(figure['path'],figure['sha256'])
    # currentSHA256来自逐题当前比对，既有具体推导/逐式核算另在同条actualEvidence保存。
    def visit(obj):
        if isinstance(obj,dict):
            if obj.get('path') and obj.get('currentSHA256'):bind(obj['path'],obj['currentSHA256'])
            for value in obj.values():visit(value)
        elif isinstance(obj,list):
            for value in obj:visit(value)
    visit(q)
    for result,name in [(deps,'全部原问前置分支'),(repair,'必要修复/帮助/前移等关联分支')]:
        check(name+'实测通过',result['passed'])
        for rel,digest in result['sourceSHA256'].items():bind(rel,digest)
    for rel,digest in files.items():
        p=(root/rel).resolve()
        if not p.is_relative_to(root.resolve()) or not p.is_file() or hashlib.sha256(p.read_bytes()).hexdigest()!=digest:
            errors.append('审查后当前实物变更或缺失:'+rel)
    check('所有审查与实际修后字节匹配',not errors)
    return dict(passed=not errors,checks=checks,errors=errors,boundFiles=files,supersededSourceEvidence=superseded,
        sourceEvidence=['全原问验据审计.json','全概念深审.json','全概念复核与图审.json','全部原问前置回归结果.json','必要修复回归.json'],
        scope='全量正文/原问/训练实质审查与定点实修证据；独审运行和完整恢复另核，不授学习效果或未知风险为零',notLearningFacts=True)

if __name__=='__main__':
    result=run();(O/'全范围内容验据结果.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:v for k,v in result.items() if k not in ('boundFiles','checks')},ensure_ascii=False))
    raise SystemExit(0 if result['passed'] else 1)
