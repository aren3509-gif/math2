"""只同步当前说明中的预算视图，不生成教学内容，不改变事件或学习事实。"""
from pathlib import Path
import argparse, json, re

ROOT = Path(__file__).resolve().parents[2]

def facts(root=ROOT):
    ledger = json.loads((root/'方案/覆盖与容量/逐日执行事件.json').read_text(encoding='utf-8-sig'))
    capacity = json.loads((root/'方案/覆盖与容量/容量计算.json').read_text(encoding='utf-8-sig'))
    days = {d['day']: d for d in capacity['daily']}
    totals = {d: sum(e['minutes'] for e in ledger['events'] if e['day'] == d) for d in range(1,31)}
    assert len(ledger['events']) == len({e['id'] for e in ledger['events']})
    assert set(days) == set(totals)
    for d in days:
        assert totals[d] == days[d]['plannedWindowMinutes'] <= days[d]['maximumWindowMinutes'], d
    total = sum(totals.values()); maximum = sum(d['maximumWindowMinutes'] for d in days.values())
    spare_days=sorted({e['day'] for e in ledger['events'] if e['kind']=='review_spare'})
    spare = {d: sum(e['minutes'] for e in ledger['events'] if e['day']==d and e['kind']=='review_spare') for d in spare_days}
    assert sum(spare.values()) == capacity['unallocatedReviewReserveMinutes']
    assert total == capacity['totalThirtyDayWindowEstimate'] == capacity['capacitySummary']['plannedWindowMinutes']
    assert maximum == capacity['maximumThirtyDayMinutes']
    return dict(events=len(ledger['events']), total=total, maximum=maximum, extra=maximum-total,
                hours=total//60, minutes=total%60, spare=spare, days=days, totals=totals)

def summary(f):
    return (f"{f['events']}事件共{f['total']}分钟（{f['hours']}小时{f['minutes']}分），最大{f['maximum']}分钟。"
            "这是含讲解、动笔、反馈、补救和短休/提交的准备估计，不是学生实测。")

def reserve(f):
    s=f['spare']
    detail='、'.join(f'D{d}={s[d]}' for d in sorted(s))
    return (f"{sum(s.values())}分钟复盘待分配余量（{detail}）已计入表内；"
            f"另{f['extra']}分钟散在各日窗口外，不能重复分给多项任务。")

def replace_block(text, name, value):
    pattern=rf'<!-- CURRENT:{name} -->.*?<!-- /CURRENT:{name} -->'
    block=f'<!-- CURRENT:{name} -->\n{value}\n<!-- /CURRENT:{name} -->'
    assert len(re.findall(pattern,text,re.S))==1, name
    return re.sub(pattern,lambda _:block,text,flags=re.S)

def expected_views(root=ROOT):
    f=facts(root); result={}
    for rel in ('方案/每日教学安排.md','方案/30天带学规划.md'):
        text=(root/rel).read_text(encoding='utf-8-sig')
        text=replace_block(text,'budget',summary(f))
        text=replace_block(text,'reserve',reserve(f))
        header='| 天 | 教学任务 | 完整基础线分钟 | 窗口外余量 |\n|---|---|---:|---:|'
        rows=[f"| {d} | {f['days'][d]['title']} | {f['totals'][d]} | {f['days'][d]['maximumWindowMinutes']-f['totals'][d]} |" for d in range(1,31)]
        text=replace_block(text,'daily',header+'\n'+'\n'.join(rows))
        result[rel]=text
    return f,result

def check(root=ROOT):
    f,expected=expected_views(root)
    mismatches=[p for p,t in expected.items() if (root/p).read_text(encoding='utf-8-sig')!=t]
    # 这两句曾在主表已更新后残留；不仅核结构与文件哈希，也直接拦截过期正文。
    for rel in expected:
        text=(root/rel).read_text(encoding='utf-8-sig')
        if re.search(r'90分钟复盘余量|另89分钟散在各日窗口外',text):mismatches.append(rel+':旧数字')
    return {'passed':not mismatches,'mismatches':mismatches,'totalMinutes':f['total'],
            'maximumMinutes':f['maximum'],'reviewSpareMinutes':sum(f['spare'].values()),'extraMinutes':f['extra']}

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--sync',action='store_true');args=ap.parse_args()
    if args.sync:
        _,views=expected_views()
        for rel,text in views.items():
            p=ROOT/rel
            if p.read_text(encoding='utf-8-sig')!=text:p.write_text(text,encoding='utf-8')
    result=check();print(json.dumps(result,ensure_ascii=False));raise SystemExit(0 if result['passed'] else 1)
