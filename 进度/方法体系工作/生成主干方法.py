"""把各章审查定稿装进系统：资料/教学备课母本/主干方法/<章>.md（教师用主干方法表）与 题型挂靠.json。
用法：python3 -I 生成主干方法.py /tmp/m2w   （已由改写员写过的章节文件不覆盖）"""
import json, glob, re, sys
from pathlib import Path
W = Path(sys.argv[1]); D = W / '系统原件/资料/教学备课母本/主干方法'; D.mkdir(parents=True, exist_ok=True)
SRC = Path('/tmp/方法审查')
HEAD = ('> 本表是本章讲课选方法的依据（2026-11-12 主干方法体系，按考到140/150选定：稳→懂→快→全过程→通用迁移，主法必带考场验算）。'
        '逐题备课等处旧写法与本表不一致时以本表为准。课序与分钟以《全局决定》为准：计划分钟不改，新主法的省时与多用只写进日稿说明。'
        '“需用户确认”的条目已由主控按总分最高定夺，见 /进度/方法体系工作/全局决定.md。\n\n')
index = {'说明': '题型→本章主干方法（小题主法、大题主法）。同一题型挂在两章时都列出，主挂在前。', '章节': {}, '题型': {}}
for jf in sorted(SRC.glob('*.json')):
    ch = jf.stem; d = json.loads(jf.read_text(encoding='utf-8'))
    md = SRC / (ch + '.md'); out = D / (ch + '.md')
    if not out.exists() and md.exists():
        t = md.read_text(encoding='utf-8').replace('（草稿）', '').replace('草稿', '定稿')
        t = re.sub(r'需用户确认', '已由主控定夺（见全局决定）', t)
        lines = t.split('\n', 1)
        out.write_text(lines[0] + '\n\n' + HEAD + (lines[1] if len(lines) > 1 else ''), encoding='utf-8')
    methods = {m.get('代号'): m.get('名称') for m in d.get('主干方法', [])}
    index['章节'][ch] = dict(文件=f'资料/教学备课母本/主干方法/{ch}.md', 主干方法=methods)
    for t in d.get('题型', []):
        def name(code):
            if not code: return None
            codes = re.findall(r'[A-Za-z一-龥]+-?\d+[A-Za-z]?(?:速)?', str(code)) or [str(code)]
            return '、'.join(f'{c}{("（" + methods[c] + "）") if c in methods else ""}' for c in codes) if codes else str(code)
        entry = dict(章=ch, 小题或大题=t.get('小题或大题'), 小题主法=name(t.get('小题主法')), 大题主法=name(t.get('大题主法')), 改否=t.get('改否'))
        index['题型'].setdefault(t['typeId'], []).append(entry)
(D / '题型挂靠.json').write_text(json.dumps(index, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
print('章节', len(index['章节']), '题型', len(index['题型']), '重复挂靠', sum(1 for v in index['题型'].values() if len(v) > 1))
