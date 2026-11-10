"""当前日程正文的日内容量与已撤分支检查；原文和历史报告不参与。"""
from pathlib import Path
import json, re

ROOT = Path(__file__).resolve().parents[2]

def check(root=ROOT, text_overrides=None):
    root=Path(root); overrides=text_overrides or {}; errors=[]; checked=0
    events=json.loads((root/'方案/覆盖与容量/逐日执行事件.json').read_text(encoding='utf-8-sig'))['events']
    totals={d:sum(e['minutes'] for e in events if e['day']==d) for d in range(1,31)}
    pools={d:sum(e['minutes'] for e in events if e['day']==d and e['kind']=='review_spare') for d in totals}
    def text(rel): return overrides.get(rel) if rel in overrides else (root/rel).read_text(encoding='utf-8-sig')
    daily='方案/每日教学安排.md'
    paths=[daily]+[f'资料/教学备课母本/逐日实施稿/第{d:02d}天.md' for d in totals]
    retired=[r'^(?:T4本日分配|EV5本日执行)：',r'原30分钟真实日窗外余量默认候选',
             r'提前完整保持只开放',r'默认五保持88后610',r'基线8932分钟',r'^8932=8302',
             r'^按S2 select→reserve_selection→retention_view',r'^T3本日单池优先候选']
    moved=next(e for e in events if e['id']=='D24-question-05')
    for rel in paths:
        day=None if rel==daily else int(re.search(r'第(\d+)天',rel)[1])
        for n,line in enumerate(text(rel).splitlines(),1):
            heading=re.match(r'^## 第(\d+)天',line)
            if heading: day=int(heading[1])
            for pattern in retired:
                checked+=1
                if re.search(pattern,line): errors.append(f'已撤默认分支仍在当前日程：{rel}:{n}')
            for m in re.finditer(r'(?:唯一必要补救池|唯一补救池|剩余唯一补救池)(\d+)',line):
                checked+=1
                if day not in pools or int(m[1])!=pools[day]:
                    errors.append(f'日内补救池叙述不符：{rel}:{n} 声称{m[1]}，底账{pools.get(day)}')
            for pattern in (r'(\d+)分钟唯一共享池',r'当前补救池上限(\d+)分钟'):
                for m in re.finditer(pattern,line):
                    checked+=1
                    if day not in pools or int(m[1])!=pools[day]:
                        errors.append(f'日内共享池叙述不符：{rel}:{n} 声称{m[1]}，底账{pools.get(day)}')
            if day==24 and moved['day']!=24 and re.search(r'(?:替换未开始|置换未开始)2016Q20',line):
                errors.append(f'当前D24置换了其他日的原问：{rel}:{n}')
    rel='资料/教学备课母本/逐日实施稿/入口.md'; rows=[]
    for m in re.finditer(r'^- \[第(\d{2})天：([^\]]+)\]\(第\d{2}天\.md\)（(\d+)分钟准备估计）$',text(rel),re.M):
        day=int(m[1]); rows.append(day);checked+=1
        if int(m[3])!=totals.get(day):errors.append(f'日稿目录分钟不符：D{day:02d} {m[3]}，底账{totals.get(day)}')
        title=text(f'资料/教学备课母本/逐日实施稿/第{day:02d}天.md').splitlines()[0]
        expected=f'# 第{day:02d}天 {m[2]}'
        if title!=expected:errors.append(f'日稿目录标题与当前正文不符：D{day:02d}')
    if rows!=list(range(1,31)):errors.append('日稿目录30日条目缺失、重复或乱序')
    for rel in ['方案/系统维护/系统问题与整改表.md','学习记录/教师问题与整改表.md','学习记录/三方卡点逐项闭环表.md']:
        current=text(rel).split('## RF7重点完整复练整改与防复发',1)[-1]
        for m in re.finditer(r'D30弹性由71变(\d+)',current):
            checked+=1
            if int(m[1])!=pools[30]:errors.append('RF7问题闭环保留旧D30余量：'+rel)
        for m in re.finditer(r'D30共享余池现为(\d+)分钟',current):
            checked+=1
            if int(m[1])!=pools[30]:errors.append('RF7问题闭环D30余量不符：'+rel)
    return dict(passed=not errors,errors=errors,checkedClaims=checked,
                scope='当前每日及日稿的已撤分支、日内余池、目录分钟与RF7闭环；不核数学或学习效果')

if __name__=='__main__':
    import sys
    sys.stdout.reconfigure(encoding='utf-8');r=check();print(json.dumps(r,ensure_ascii=False));raise SystemExit(0 if r['passed'] else 1)
