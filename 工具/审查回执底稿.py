"""从闸门生成的单稿审查包提取空白回执。用法：审查回执底稿.py 审查包文件 > 临时底稿.json。"""
import argparse
import hashlib
import json
import re
from pathlib import Path


def make_template(packet):
    starts = re.findall(r'^## 草稿 (.+)$', packet, re.M)
    if len(starts) != 1:
        raise ValueError('请提供一份草稿的完整审查包')
    draft = Path(__file__).resolve().parents[1] / starts[0]
    content = packet.split('## 草稿 ' + starts[0] + '\n', 1)[1]
    digest = hashlib.sha256(draft.read_text(encoding='utf-8').encode('utf-8')).hexdigest()
    if not content.startswith('草稿哈希：' + digest + '\n'):
        raise ValueError('草稿已变化，请重新取审查包')
    version = re.search(r'^审查版本：(\d+)；规则版本：(\w+)$', content, re.M)
    delivery = re.search(r'^图文指纹：([0-9a-f]{64})$', content, re.M)
    items, points = content.split('\n逐项（每项都要答）：\n', 1)[1].split('\n逐处（每处都要核）：\n', 1)
    points, exam = ('\n' + points).split('\n考核（考核池长度 ', 1)
    def fields(section, names, *, allow_empty=False):
        if allow_empty and not section.strip():
            return {}
        matches = list(re.finditer(r'^- ([^：\n]+)：', section, re.M))
        if not matches or len({m[1] for m in matches}) != len(matches):
            raise ValueError('缺少检查点或编号重复，请核对完整审查包')
        result = {}
        for i, match in enumerate(matches):
            end = matches[i + 1].start() if i + 1 < len(matches) else len(section)
            block = section[match.end():end]
            keys = list(names)
            if '\n    核对实际材料；回答另写“依据位置”' in block:
                keys += ['依据位置', '说明']
            if '\n    按手机宽度打开实图' in block:
                keys += ['图中起点', '图中动作', '图中结果']
            if '\n    只读到此句。判过写“原句”' in block:
                keys += ['原句', '读者复述']
            if '\n    另填“含义依据”' in block:
                keys.append('含义依据')
            result[match[1]] = dict.fromkeys(keys, '')
        return result
    if not version or not delivery:
        raise ValueError('审查版本或图文指纹缺失')
    exams = re.findall(r'^- (K\d+)：\n<<<\n.*?\n>>>', exam, re.M | re.S)
    if exams != ['K1', 'K2']:
        raise ValueError('两段考核不完整')
    return {'审查版本': int(version[1]), '规则版本': version[2], '草稿哈希': digest,
            '图文指纹': delivery[1], **dict.fromkeys(
                ('写稿人', '写稿端', '写稿会话', '审查者', '审查者稳定号', '审查端', '审查会话'), ''),
            '逐项': fields(items, ['结论', '引用']), '逐处': fields(points, ['结论', '依据'], allow_empty=True),
            '考核池长度': int(exam.split('，', 1)[0]), '考核': {key: {'结论': '', '说明': ''} for key in exams},
            '发现的问题': []}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('审查包', type=Path)
    args = parser.parse_args()
    try:
        template = make_template(args.审查包.read_text(encoding='utf-8'))
    except (OSError, ValueError, IndexError) as error:
        parser.exit(1, f'无法生成底稿：{error}\n')
    print(json.dumps(template, ensure_ascii=False, indent=2))
