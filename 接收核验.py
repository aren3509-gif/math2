"""只读核验迁移原件、当前准备及全部现行取题入口；不写学习事实。"""
from pathlib import Path
import argparse
import hashlib
import json
import platform
import re
import sys
import traceback
from datetime import datetime, timezone
import phone_runtime as runtime

BASE, ROOT = runtime.BASE, runtime.ROOT


def read(rel):
    return json.loads((ROOT / rel).read_text(encoding='utf-8-sig'))


def assets(text, source):
    found = []
    for match in re.finditer(r'\]\(([^\n]+?)\)', text):
        value = match[1].strip('<> ')
        if value.startswith(('http:', 'https:', 'data:', '#')):
            continue
        value = runtime.target(value, ROOT)
        path = Path(value)
        if not path.is_absolute():
            path = (ROOT / source).parent / path
        path = path.resolve()
        if not path.is_relative_to(ROOT.resolve()) or not path.is_file():
            raise ValueError('课堂图片/资源缺失或越界：' + source + ' -> ' + value)
        found.append(path.relative_to(ROOT.resolve()).as_posix())
    return found


def verify(resume=False):
    errors, counts = [], {}
    manifest = json.loads((BASE / '原件清单.json').read_text(encoding='utf-8'))
    state = read('学习记录/系统状态.json')
    facts = json.loads((BASE / '学习史只读基线.json').read_text(encoding='utf-8'))
    for key in ('sessionEvidence', 'teachingInteractionEvents'):
        old = facts[key]
        if state[key][:len(old)] != old:
            errors.append('既有学习原答/帮助史被改动：' + key)
    if not (ROOT / '学习记录/学习事件记录.md').read_text(encoding='utf-8-sig').startswith(facts['learningEventText']):
        errors.append('既有学习事件原文未完整保留')
    if not resume:
        for rel, entry in manifest['files'].items():
            path = ROOT / rel
            if not path.is_file() or runtime.sha(path) != entry['sha256']:
                errors.append('迁移原件字节不符：' + rel)
        if state['formalTeachingStarted'] or state['dailyRecords']['formalDays'] != 0:
            errors.append('初次接收不得已启动正式课')
    counts['sourceFiles'] = len(manifest['files'])
    if errors:
        return dict(passed=False, errors=errors, counts=counts)
    with runtime.loader():
        ready = runtime.module(runtime.TOOLS['ready'], 'phone_ready').check(ROOT, ready=True)
        errors.extend(ready['errors'])
        counts['currentReady'] = ready['passed']
        counts['inputDigest'] = ready['inputDigest']
        t1 = runtime.module(runtime.TOOLS['t1'], 'phone_t1')
        index = read('资料/教学备课母本/N1训练与补救/训练执行索引.json')
        count, protected = 0, 0
        for group in index['types']:
            for entry in group['sequence']:
                card = t1.prepare(entry['eventId'], entry['rangeId'])
                if not card.get('teacherOnly'):
                    raise ValueError('教师卡边界缺失')
                if entry['protected']:
                    protected += 1
                    if card.get('studentPayload') is not None:
                        raise ValueError('受保护题在无真实提交时释放')
                for name in ('question', 'lesson', 'answerAfterSubmission'):
                    source = card[name]
                    if runtime.sha(ROOT / source['path']) != source['sha256']:
                        raise ValueError('取题来源字节不符')
                assets(card['question']['text'], card['question']['path'])
                payload = card.get('studentPayload')
                if payload:
                    assets(payload['text'], card['question']['path'])
                count += 1
        counts.update(originalRanges=count, protectedRangesWithheld=protected)
        t3 = runtime.module(runtime.TOOLS['t3'], 'phone_t3')
        mapping = read('资料/教学备课母本/分阶段课堂/T3概念分段映射.json')
        stages = 0
        for event in mapping['events']:
            for n in range(1, len(event['stages']) + 1):
                t3.prepare(event['eventId'], n, None, True)
                stages += 1
        counts['conceptStages'] = stages
        rf7 = runtime.module(runtime.TOOLS['rf7'], 'phone_rf7')
        fixed = [row for row in index['retests'] if row.get('RF7FullPractice')]
        for row in fixed:
            rf7.prepare(row['eventId'])
        counts['RF7FullRetests'] = len(fixed)
        s2 = runtime.module(runtime.TOOLS['s2'], 'phone_s2')
        for day in range(1, 31):
            s2.day_view(day, s2.read(s2.JOURNAL))
        for task in s2.DATA['tasks']:
            s2.student_text(task)
        counts['s2Days'] = 30
        counts['s2CleanTasks'] = len(s2.DATA['tasks'])
    return dict(passed=not errors, errors=errors, counts=counts,
                platform=platform.platform(), python=sys.version,
                batch=state['activeMaintenance']['batch'],
                formalStarted=state['formalTeachingStarted'],
                formalDay=state['dailyRecords']['enteredNaturalDay'] or 0,
                sourceBytesPreserved=not resume,
                teachingOrMasteryCertified=False,
                crossSessionPersistenceVerified=False,
                independentReviewPerformed=False,
                checkedAt=datetime.now(timezone.utc).isoformat())


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--resume', action='store_true', help='恢复最新学习后核验当前准备与原始历史；不要求可变学习文件等于日0')
    ap.add_argument('--out', help='可选接收回执输出位置，不写学习记录')
    args = ap.parse_args()
    try:
        result = verify(args.resume)
    except Exception as exc:
        result = dict(passed=False, errors=[str(exc)], traceback=traceback.format_exc())
    text = json.dumps(result, ensure_ascii=False, indent=2)
    if args.out:
        Path(args.out).write_text(text + '\n', encoding='utf-8')
    print(text)
    raise SystemExit(0 if result['passed'] else 1)
