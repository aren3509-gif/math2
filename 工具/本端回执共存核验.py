"""用临时文件核验 GPT 持权时的回执选择、绑定与封存。所有审查夹具禁止正式发送。"""
import runpy
import shutil
from pathlib import Path

root = Path(__file__).resolve().parents[1]
gate = runpy.run_path(str(root / '发送闸门.py'))
case = root / '发送闸门/回归/好-净题复验.md'
raw = case.read_text(encoding='utf-8')
header, body = gate['parse_draft'](raw)
state = gate['case_state'](header)
draft = gate['make_fixture'](case, header, body, raw, state)
try:
    files = gate['review_files']
    save = gate['save_json']
    own, = files(draft, actor='GPT')
    receipt = gate['load_json'](own)
    assert receipt['仅回归'] is True
    receipt['逐项']['流程·R042'] = {
        '结论': '过', '引用': body.splitlines()[-1],
        '依据位置': str(case.relative_to(root)) + ':1', '说明': '临时回归夹具覆盖备课题面来源检查',
    }
    save(own, receipt)
    version = receipt['规则版本']
    bound = gate['review_bindings'](draft, version, 'GPT')
    foreign = draft.with_name(draft.name + '.审查-非本端测试.json')
    save(foreign, {'仅回归': True, '规则版本': version, '写稿端': '非本端试件', '审查端': '非本端试件'})
    assert files(draft, version, 'GPT') == [own]
    assert not gate['binding_problems'](draft, bound, version, 'GPT')
    assert gate['gate_one'](draft, state, simulate=True, actor='GPT', regression=True)[0].ok
    pair = gate['gate_one'](draft, state, package=True, simulate=True, actor='GPT', regression=True)[0]
    assert any(code == '闸S24' and '现有效 1 份' in message for code, message in pair.errors)
    peer = draft.with_name(draft.name + '.审查-第二测试.json')
    second = dict(receipt, 审查者='乙（独立子代理）', 审查会话='回归审查乙')
    save(peer, second)
    def review_pair():
        return gate['gate_one'](draft, state, package=True, simulate=True, actor='GPT', regression=True)[0]
    assert review_pair().ok
    save(peer, dict(second, 写稿会话='另一个写稿会话'))
    assert any('写稿会话不一致' in message for _, message in review_pair().errors)
    save(peer, dict(second, 写稿会话=receipt['审查会话']))
    assert any('作者参与' in message for _, message in review_pair().errors)
    save(peer, dict(second, 审查会话=receipt['审查会话']))
    assert not review_pair().ok
    for kid in ('K1', 'K2'):
        answers = {k: a for k, a in second['考核'].items() if k != kid}
        save(peer, dict(second, 考核=answers))
        assert any('考核 ' + kid in message for _, message in review_pair().errors)
    items = dict(second['逐项'])
    question = next(iter(items))
    del items[question]
    save(peer, dict(second, 逐项=items))
    assert any('漏审 ' + question in message for _, message in review_pair().errors)
    save(peer, {k: v for k, v in second.items() if k != '发现的问题'})
    assert any('缺少完整的问题清单' in message for _, message in review_pair().errors)
    save(peer, dict(second, 发现的问题=['仍有错误']))
    assert any('未解决的问题' in message for _, message in review_pair().errors)
    peer.unlink()
    assert not gate['gate_one'](draft, state, simulate=True, actor='GPT')[0].ok
    own.unlink()
    assert gate['binding_problems'](draft, bound, version, 'GPT')
    missing = gate['gate_one'](draft, state, simulate=True, actor='GPT', regression=True)[0]
    assert any(code == '闸S24' and '现有效 0 份' in message for code, message in missing.errors)

    directory = draft.parent
    shared = directory / '封存.json'
    own_seal = {'审查负责端': 'GPT', '仅回归': True}
    save(shared, own_seal)
    assert gate['actor_seal_path'](directory, 'GPT') == shared
    assert gate['active_seal'](directory, 'GPT') == own_seal
    save(shared, {'审查负责端': '非本端试件', '仅回归': True})
    previous = shared.read_bytes()
    assert gate['active_seal'](directory, 'GPT') == {}
    save(gate['actor_seal_path'](directory, 'GPT'), own_seal)
    assert shared.read_bytes() == previous
    assert gate['active_seal'](directory, 'GPT') == own_seal
    print('通过：GPT读取、绑定和校验只计本端回执；外部留存不被覆盖；旧封存可继续读。')
finally:
    shutil.rmtree(draft.parent)
