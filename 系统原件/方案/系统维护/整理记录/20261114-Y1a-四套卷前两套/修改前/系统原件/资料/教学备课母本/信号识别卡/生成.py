"""从当前公开原题与主干挂靠确定性生成收口信号识别卡；不产生学习事实。"""
import argparse
import collections
import hashlib
import itertools
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
CARD_DIR = Path('资料/教学备课母本/信号识别卡')


def system_root(root):
    root = Path(root).resolve()
    return root / '系统原件' if (root / '系统原件').is_dir() else root


def read(root, relative):
    return json.loads((root / relative).read_text(encoding='utf-8-sig'))


def sources(root):
    root = system_root(root)
    index = read(root, '资料/课堂题面/题面索引.json')
    parents = {p['parentId']: p for p in index['parents']}
    groups = read(root, '资料/教学备课母本/同型训练索引.json')['groups']
    mapping = read(root, '资料/教学备课母本/主干方法/题型挂靠.json')
    effective = read(root, '资料/教学备课母本/有效备课修订.json')['ranges']
    teacher = read(root, '资料/教学备课母本/逐题教师备课.json')['parents']
    ranges = {q['id']: q for p in teacher for q in p['ranges']}
    events = read(root, '方案/覆盖与容量/逐日执行事件.json')['events']
    closing = {}
    for e in events:
        if e['kind'] == 'closing':
            assert e['day'] not in closing, '同日收口事件不唯一'
            closing[e['day']] = e
    return dict(root=root, parents=parents, groups=groups, mapping=mapping,
                effective=effective, ranges=ranges, closing=closing)


def parent_id(range_id):
    return range_id.rsplit('-', 1)[0]


def selected_method(mapping, type_id, kind):
    # 主挂在前；保留挂靠格原文，不另编方法码或覆盖逐题例外。
    rows = mapping['题型'][type_id]
    preferred = '小题主法' if kind in ('choice', 'fill') else '大题主法'
    other = '大题主法' if preferred == '小题主法' else '小题主法'
    row = rows[0]
    method = row.get(preferred) or row.get(other)
    assert method and row['章'] in mapping['章节'], (type_id, '挂靠方法缺失')
    return row['章'], method


def chinese_count(n):
    return {1: '一', 2: '两', 3: '三'}.get(n, str(n))


def _plan(ctx):
    last_type_day = {}
    used_ranges = collections.Counter()
    days = []
    for day in range(3, 31):
        closing = ctx['closing'][day]
        requested = 2 if closing['minutes'] == 5 else 3
        candidates = []
        for group in ctx['groups']:
            type_id = group['typeId']
            public = [m for m in group['members'] if m['protected'] is False]
            if not public:
                continue
            first_day = min(m['plannedDay'] for m in public)
            if first_day > day - 2 or day - last_type_day.get(type_id, -99) < 3:
                continue
            available = []
            for member in public:
                pid = parent_id(member['rangeId'])
                parent = ctx['parents'].get(pid)
                if (member['plannedDay'] < day and parent and parent['protected'] is False
                        and parent['path'].startswith('资料/课堂题面/按当课释放/')
                        and not pid.startswith(('LL4-', 'LL6-'))):
                    available.append(member)
            if not available:
                continue
            member = min(available, key=lambda m: (used_ranges[m['rangeId']], m['plannedDay'], m['rangeId']))
            rid = member['rangeId']
            pid = parent_id(rid)
            parent = ctx['parents'][pid]
            chapter, method = selected_method(ctx['mapping'], type_id, parent['kind'])
            question = ctx['ranges'][rid]
            amendment = ctx['effective'].get(rid, {})
            first_action = amendment.get('firstAction') or question.get('firstAction')
            assert first_action, (rid, '当前具体第一步缺失')
            signal = group['name'] + '；本问所求：' + question['target']
            candidates.append(dict(typeId=type_id, parentId=pid, rangeId=rid,
                                   firstDay=first_day, plannedDay=member['plannedDay'],
                                   frequency=len(group['members']), chapter=chapter,
                                   method=method, signal=signal, firstAction=first_action,
                                   originalMarker=question['originalRange'].get('originalMarker'),
                                   firstActionSource=('资料/教学备课母本/有效备课修订.json#ranges/' + rid
                                                      if amendment.get('firstAction') else
                                                      '资料/教学备课母本/逐题教师备课.json#' + rid)))
        candidates.sort(key=lambda x: (-x['frequency'], last_type_day.get(x['typeId'], -99), x['typeId']))
        chosen = []
        for count in range(min(requested, len(candidates)), 0, -1):
            match = next((list(items) for items in itertools.combinations(candidates, count)
                          if count == 1 or len({x['chapter'] for x in items}) >= 2), None)
            if match is not None:
                chosen = match
                break
        count = len(chosen)
        if not count:
            reason = '当天没有符合公开、首教、同型间隔及可用组合条件的题，不出卡。'
        elif count < requested and count == len(candidates):
            reason = f'今天只有{chinese_count(count)}个已隔两天的题型，出 {count} 题。'
        elif count < requested:
            reason = f'符合首教、公开、同型间隔和跨章条件的候选组合不足，出 {count} 题。'
        else:
            reason = ('实际收口只有5分钟，按规则出2题。' if requested == 2 else
                      '符合条件的候选充足，按规定出3题，至少两个章节。')
        for item in chosen:
            last_type_day[item['typeId']] = day
            used_ranges[item['rangeId']] += 1
        days.append(dict(day=day, requested=requested, count=count, reason=reason,
                         closingEventId=closing['id'], closingMinutes=closing['minutes'],
                         eligibleTypeCount=len(candidates), items=chosen))
    return days


def plan(root=ROOT):
    """纯读取排布；返回实际题数、原因和可核查的逐题来源。"""
    return _plan(sources(root))


def _render(day_plan, ctx):
    if not day_plan['items']:
        return ''
    root = ctx['root']
    destination = root / CARD_DIR
    day = day_plan['day']
    lines = [f'# 第{day}天信号识别（收口前3分钟，学生先答再看答案）', '', day_plan['reason'], '',
             '教师取用：只发下列题面区；学生答完再发“教师答案”。课前核实所列原问范围已实际做过，计划日次不代替真实完成。', '']
    for number, item in enumerate(day_plan['items'], 1):
        parent = ctx['parents'][item['parentId']]
        assert parent['protected'] is False
        lines += [f'## 题{number}：{item["parentId"]}', '']
        if not item['rangeId'].endswith('-WHOLE'):
            marker = item['originalMarker'] or ('第' + str(int(item['rangeId'].rsplit('-P', 1)[1])) + '问')
            lines += ['本卡只识别原题' + marker + '；以下保留完整原题，其他小问不作本卡要求。', '']
        lines += [parent['stem'], '']
        for option in parent['options']:
            lines += [option['label'] + '. ' + option['text'], '']
        for number_figure, figure in enumerate(parent['figures'], 1):
            relative = figure['path'] if isinstance(figure, dict) else figure
            target = (root / relative).resolve()
            assert target.is_relative_to(root) and target.is_file(), (item['parentId'], '原题图缺失或越界')
            link = Path(os.path.relpath(target, destination)).as_posix()
            lines += [f'![原题图{number_figure}]({link})', '']
        paper_sources = [s for s in parent['source'] if s.get('kind') == 'paper']
        source = paper_sources[0] if paper_sources else parent['source'][0]
        lines += ['来源：' + item['parentId'] + '，' + source['relativePath'] + '，PDF物理第' +
                  str(source['physicalPage']) + '页。', '',
                  '问：看到什么信号？用哪个方法码？第一步写什么？只说不做。', '']
    lines += ['## 教师答案（学生答完才发）', '',
              '本卡是收口时的信号识别，不代替原问独立作答、保持或迁移证据；答错的题型记进当天日结，下次复习卡优先。', '']
    for number, item in enumerate(day_plan['items'], 1):
        lines += [f'### 题{number}', '', '信号：' + item['signal'], '',
                  '方法码：' + item['method'] + '（主干方法表：' + item['chapter'] + '）。', '',
                  '第一步：' + item['firstAction'], '',
                  '教师核源：' + item['rangeId'] + '；题型' + item['typeId'] + '；公开成员首教第' +
                  str(item['firstDay']) + '天；本原问计划第' + str(item['plannedDay']) + '天；' + item['firstActionSource'] + '。', '']
    return '\n'.join(lines)


def render(day_plan, root=ROOT):
    return _render(day_plan, sources(root))


def generate(root=ROOT):
    ctx = sources(root)
    days = _plan(ctx)
    directory = ctx['root'] / CARD_DIR
    directory.mkdir(parents=True, exist_ok=True)
    hashes = {}
    for day_plan in days:
        path = directory / f'第{day_plan["day"]:02d}天.md'
        content = _render(day_plan, ctx)
        if content:
            path.write_text(content, encoding='utf-8')
            hashes[path.name] = hashlib.sha256(path.read_bytes()).hexdigest()
        elif path.exists():
            # 只清理本生成器管理的该日文件，避免无候选日仍显示旧卡。
            path.unlink()
    return dict(passed=True, notLearningEvidence=True, days=days, generatedFiles=hashes)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=ROOT, help='系统原件目录或含系统原件的仓库根目录')
    args = parser.parse_args()
    print(json.dumps(generate(args.root), ensure_ascii=False, indent=2))
