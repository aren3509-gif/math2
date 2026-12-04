from pathlib import Path
from collections import Counter
import json, sys
p=Path(__file__).resolve().parents[4]
def load(f): return json.loads((p/f).read_text(encoding='utf-8-sig'))
base=Path('系统原件/方案/覆盖与容量')
curr=Path('进度/方法体系工作/首讲试行')
out=curr/'真题覆盖审计'
events={r['id']:r for r in load(base/'逐日执行事件.json')['events']}
rlist=load(base/'题型母题逐日分配.json')['ranges']
rmap={r['rangeId']:r for r in rlist}
assert len(rlist)==len(rmap)==274 and len({r['parentId'] for r in rlist})==247
sched=load(curr/'17天应试日表.json')
days={d['日期']:d for d in sched['逐日'][1:]}
prior={i for d in days.values() for e in d['原事件'] for i in events[e].get('rangeIds',[])}
assert len(prior)==76 and len(rmap.keys()-prior)==198
times={k:sched['窗口'][d['窗口']] for k,d in days.items()}
assert len(days)==16 and sum(sum(t.values()) for t in times.values())==4620
papers={d['保留卷']:k for k,d in days.items() if '保留卷' in d}
def year(i): return int(i.split('-')[1])
sealed={i for i in rmap if year(i) in papers}
special={i for i,r in rmap.items() if r['protected'] and i not in sealed}
assert len(sealed)==70 and len(special)==6 and sealed<=prior and not special&prior
print('baseline: 247/274; direct=76; gap=198; 16 days=4620; sealed=70; restricted=6')
def verify():
    new=load(out/'日表.json')['days']
    assert [d['date'] for d in new]==list(days)
    covered=set(); actual=[]
    for d in new:
        dt=d['date']; slots=d['slots']
        assert {s['slot']:s['minutes'] for s in slots}==times[dt],dt
        assert len(slots)==len(times[dt])
        for s in slots:
            assert sum(t['minutes'] for t in s['tasks'])==s['minutes'],(dt,s)
            for t in s['tasks']:
                assert t['minutes']>0
                ids=t.get('rangeIds',[]); assert not(set(ids)-rmap.keys()),ids
                if t.get('paperYear'):
                    y=t['paperYear']; assert papers[y]==dt and t['minutes']==180
                    ids=[i for i in sealed if year(i)==y]
                else: assert not(set(ids)&sealed),(dt,ids)
                covered.update(ids)
                actual.append((dt,s['slot'],t,ids))
    a=load(out/'原问分析.json')['ranges']
    assert len(a)==274 and {r['rangeId'] for r in a}==rmap.keys()
    print('slot totals and identities passed. represented',len(covered))
    import csv
    with (p/out/'274原问覆盖矩阵.csv').open(encoding='utf-8-sig',newline='') as f: matrix=list(csv.DictReader(f))
    assert len(matrix)==274 and {r['原问ID'] for r in matrix}==rmap.keys()
    for r in matrix:
        i=r['原问ID']; assert r['父题ID']==rmap[i]['parentId']
        assert (r['调整前']=='缺口')==(i not in prior)
        assert (i in covered)==(r['本轮首个用途'] not in {'知识支持','未安排'})
        for dt,slot,t,ids in actual:
            if i in ids: assert dt[5:]+'/'+slot in r['日期/槽/顺序/计划分钟'],(i,dt,slot,r)
    print('matrix matches all source ids, gap, classifications and dated slots')
    for dt, sname, t, ids in actual:
        for i in ids:
            if i in special:
                assert t.get('role')=='独立作答'
            if i in sealed:
                assert t.get('paperYear')==year(i)
    for d in days.values():
        dt=d['日期']
        for eid in d['原事件']:
            if events[eid]['kind']!='retest': continue
            named=[(t,ids) for date,slot,t,ids in actual if date==dt and eid in t.get('eventIds',[])]
            assert any(set(ids)==set(events[eid]['rangeIds']) and t['minutes']>=events[eid]['minutes'] for t,ids in named),(dt,eid)
    print('all original fixed retest reservations retained')
    seen=set()
    for dt,slot,t,ids in actual:
        if t.get('paperYear'): continue
        for i in ids:
            e=events[rmap[i]['eventId']]
            if i not in seen:
                assert t['minutes']>=e['minutes'],(dt,i)
                assert e['role']!='teach' or t['role']=='完整首次教学',(dt,i)
            seen.add(i)
    print('first-use original event budget and mandatory teach roles preserved')

    for dt,slot,t,ids in actual:
        if special.intersection(ids):
            assert all(not c.get('prerequisiteEventIds') for c in t['sourceChecks'])

if __name__ == '__main__':
    verify()
