"""冻结已实审当前实物和证据依赖；不自动接受、不回退历史版本。"""
from 主控维护工具 import R,O,read,write,sha
import importlib.util
proof=read((O/'全范围内容验据结果.json').relative_to(R).as_posix())
assert proof['passed'],'当前全量内容绑定未通过'
for path,digest in proof['boundFiles'].items():
    assert sha(path)==digest,'实审后字节已变化，不得重算哈希冒充审过:'+path
rel='方案/系统维护/当前版本清单.json';manifest=read(rel)
paths=set(manifest['preparationFiles'])|set(proof['boundFiles'])
paths.update(['方案/课堂执行/逐日配图与展示.json','资料/教学备课母本/逐日实施稿/第01天.md',
    '资料/教学备课母本/逐日实施稿/第04天.md','资料/教学备课母本/逐日实施稿/第12天.md',
    '资料/教学备课母本/概念与方法/奇偶性与对称积分接手.md',
    '资料/教学备课母本/N1训练与补救/训练执行索引.json','资料/教学备课母本/有效备课修订.json',
    '资料/数据/原题与小问总表.json','资料/课堂题面/题面索引.json'])
existingBinding=read('方案/系统维护/当前叙述绑定.json')
paths.update(p for p in existingBinding['sourceFiles'] if p.startswith('资料/') and p.endswith('.json')
    and p not in ('资料/教学备课母本/N1训练与补救/S2实际占用账.json','资料/教学备课母本/N1训练与补救/S2训练实证.json'))
manifest['preparationFiles']={p:sha(p) for p in sorted(paths)}
manifest['auditEvidenceBoundary']='全部正文/原问/训练/视觉实质核算见EV5逐项审查，哈希仅锁定对应字节，不能替数学或教学判断。'
write(rel,manifest)
rel='方案/系统维护/当前叙述绑定.json';binding=read(rel)
evidenceNames=['全概念深审.md','全概念深审.json','全概念复核与图审.md','全概念复核与图审.json',
    '全原问验据审计.md','全原问验据审计.json','全部原问前置回归.py','全部原问前置回归结果.json',
    '必要修复回归.py','必要修复回归.json','全范围内容验据.py','全范围内容验据结果.json',
    '定向核验.py','独立反例.py','astra-审查.md','astra-审查.json','执行链覆盖.json','恢复与验收.py','单包恢复读回.py',
    '单包反例测试.py','当前公式呈现实测.json','当前公式待验.json','当前实物封版.py','旧夹具契约适配.py',
    '改前原文补齐实证.json','本轮实际改动与全范围审计.md']
extra={(O/n).relative_to(R).as_posix() for n in evidenceNames}
binding['sourceFiles']=sorted(set(binding['sourceFiles'])|extra|{'方案/系统维护/当前版本清单.json'})
write(rel,binding)
spec=importlib.util.spec_from_file_location('ev5_freeze_narrative',R/'方案/系统维护/当前叙述核验.py')
n=importlib.util.module_from_spec(spec);spec.loader.exec_module(n);n.sync(R)
result=n.check(R)
assert result['passed'],result
print('当前实物及实审证据已冻结；仍未授准备接受。准备文件数',len(paths))
