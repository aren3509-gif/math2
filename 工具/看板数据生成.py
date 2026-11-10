"""从数学二工作副本的真实记录生成学习进度看板数据（只读，不写系统文件）。"""
import json, sys, collections, datetime
from pathlib import Path
ROOT = Path(sys.argv[1]); OUT = Path(sys.argv[2]); OUT.mkdir(parents=True, exist_ok=True)
rd = lambda p: json.loads((ROOT/p).read_text(encoding='utf-8-sig'))
state = rd('学习记录/系统状态.json')
ledger = rd('方案/覆盖与容量/逐日执行事件.json')
qt = rd('资料/数据/原题与小问总表.json')
prog_path = ROOT/'学习记录/进度看板.json'   # 正式开课后由教师据真实记录维护
prog = json.loads(prog_path.read_text(encoding='utf-8')) if prog_path.exists() else {}
day_prog = {int(k): v for k, v in prog.get('days', {}).items()}
range_prog = prog.get('ranges', {})

titles = {}
import re
for line in (ROOT/'方案/每日教学安排.md').read_text(encoding='utf-8-sig').splitlines():
    m = re.match(r'^\| (\d+) \| (.+?) \| (\d+) \| (\d+) \|$', line)
    if m and int(m[1]) not in titles: titles[int(m[1])] = m[2]

start = state.get('formalTeachingStartDate')
days = []
for d in range(1, 31):
    evs = [e for e in ledger['events'] if e['day'] == d]
    p = day_prog.get(d, {})
    date = ''
    if start:
        date = (datetime.date.fromisoformat(start) + datetime.timedelta(days=d-1)).isoformat()
    days.append(dict(day=d, date=date, title=titles.get(d, ''),
        planned_minutes=sum(e['minutes'] for e in evs),
        planned_ranges=sum(len(e.get('rangeIds', [])) for e in evs if e['kind'] in ('question', 'paper')),
        status=p.get('status', '未开始'), actual_minutes=p.get('actualMinutes'),
        note=p.get('note', '')))

prot_parents = set(state['protection']['specificIndependentParents'])
reserved = set(state['protection']['reservedWholePapers'])
parents = {p['id']: p for p in qt['parents']}
first_day = {}
for e in sorted(ledger['events'], key=lambda e: (e['day'], e['order'])):
    if e['kind'] in ('question', 'paper'):
        for r in e.get('rangeIds', []):
            first_day.setdefault(r, e['day'])
kindname = {'choice': '选择', 'fill': '填空', 'blank': '填空', 'answer': '解答', 'solution': '解答'}
trial = {'M2-2017-Q01-WHOLE': '试课已接触（不抵扣）', 'M2-2023-Q22-P01': '试课已接触（不抵扣）'}
ranges = []
for r in qt['ranges']:
    par = parents[r['parentId']]
    prot = '预留整卷' if par['year'] in reserved else ('指定独立题' if r['parentId'] in prot_parents else '')
    rp = range_prog.get(r['id'], {})
    if isinstance(rp, str): rp = {'status': rp}
    ranges.append(dict(range_id=r['id'], year=par['year'], number=par['questionNumber'],
        kind=kindname.get(par['kind'], par['kind']), score=par.get('score'),
        planned_day=first_day.get(r['id']), protection=prot,
        status=rp.get('status', '未开始'), trial_contact=trial.get(r['id'], '')))

status = [dict(
    formal_started='是' if state['formalTeachingStarted'] else '否',
    formal_day=state['dailyRecords']['enteredNaturalDay'] or 0,
    start_date=start or '', end_date=state.get('formalTeachingEndDate') or '',
    target_score=state['learner']['scoreTarget'],
    planned_total_minutes=sum(e['minutes'] for e in ledger['events']),
    actual_minutes=state['learner']['actualStudyMinutes'],
    next_action=state['currentTask']['nextAction'],
    last_stop=state['currentTask']['status'],
    updated_at=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).strftime('%Y-%m-%d %H:%M'))]

ev = []
for c in state['sessionEvidence']:
    ev.append(dict(id=c['id'], phase='课前试课', task=c['task'], result=c['result'], counts_as_formal='否'))
evtext = (ROOT/'学习记录/学习事件记录.md').read_text(encoding='utf-8-sig')
for m in re.finditer(r'^## (E\d{3})｜(.+)$', evtext, re.M):
    ev.append(dict(id=m[1], phase='课前试课', task=m[2], result='见学习事件记录', counts_as_formal='否'))
for f in state.get('formalEvidence', []):
    ev.append(dict(id=f['id'], phase='正式第%s天' % f.get('day', ''), task=f['task'], result=f['result'], counts_as_formal='是'))
for e in prog.get('evidence', []):
    ev.append(e)

for name, rows in [('days', days), ('ranges', ranges), ('status', status), ('evidence', ev)]:
    (OUT/f'{name}.json').write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding='utf-8')
print({k: len(v) for k, v in [('days', days), ('ranges', ranges), ('evidence', ev)]}, status[0])
print(collections.Counter(r['protection'] for r in ranges), sum(1 for r in ranges if r['planned_day'] is None))
