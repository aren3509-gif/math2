"""直接运行以检验课中要求的分类型指纹，不读写真实课堂会话。"""
import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
spec = importlib.util.spec_from_file_location('gate', ROOT / '发送闸门.py')
gate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gate)


def main():
    base = (b'{}', b'{}', b'{}')
    first = {'编号': 'RQ-0123456789abcdef', '适用': ['讲解', '净题'],
             '要求': '在需要的地方交代用途', '禁用': [], '必含': []}
    second = {'编号': 'RQ-abcdef0123456789', '适用': ['讲解'], '替换': first['编号'],
              '要求': '说明所对应的考试任务', '禁用': [], '必含': []}
    before, after = [first], [first, second]

    def version(records, typ):
        return gate.version_digest(*base, records, typ)

    assert version([], '开场') == version(after, '开场')
    assert version(before, '净题') == version(after, '净题')
    assert version(before, '讲解') != version(after, '讲解')
    old_global = version(before, None)
    assert gate.compatible_version(old_global, after, '净题', base)
    assert not gate.compatible_version(old_global, after, '讲解', base)
    assert not gate.compatible_version(old_global, after, '净题', (b'{}', b'{} ', b'{}'))
    assert not gate.compatible_version('0' * 16, after, '净题', base)
    # 旧要求原来全类适用，改登新编号时收窄范围，失去旧义务的类型也确有变化。
    legacy = {'原话': '合成旧测试条文', '禁用': [], '必含': []}
    moved = dict(second, 替换=None, 迁移自=gate.legacy_requirement_fingerprint(legacy),
                 原话长度=len(gate.norm(legacy['原话'])),
                 原话指纹=gate.sha256(gate.norm(legacy['原话']).encode()))
    assert version([legacy], '净题') != version([legacy, moved], '净题')
    print('无关、适用、部分替换、旧项迁移、旧版兼容、基础变更及伪造版本均达预期。')


if __name__ == '__main__':
    main()
