"""仅适配两条旧测试的占位所求；历史源码与生产判定不改，不冒称旧脚本原样通过。"""
from pathlib import Path
import hashlib,types

def training_module(root,name='ev5_legacy_contract_training'):
    root=Path(root)
    path=root/'方案/系统维护/整理记录/20261109-T4-适配与可靠交付/训练实证测试.py'
    raw=path.read_bytes();original=raw.decode('utf-8-sig')
    old="requiredOutput='前问全部原要求'"
    new="requiredOutput=next(m['requiredOutputs'] for typ in s.read(s.OUT/'训练执行索引.json')['types'] for m in typ['sequence'] if m['rangeId'] in s.EVENTS[eid]['rangeIds'])"
    if original.count(old)!=1:raise ValueError('旧正例占位行已变化，不自动适配其他测试或生产逻辑')
    amended=original.replace(old,new)
    module=types.ModuleType(name);module.__file__=str(path)
    exec(compile(amended,str(path),'exec'),module.__dict__)
    original_run=module.run
    def run(*args,**kwargs):
        result=original_run(*args,**kwargs)
        if path.read_bytes()!=raw:raise ValueError('历史证据源被改写')
        result['fixtureContractAdaptation']=dict(
            oldFile=path.relative_to(root).as_posix(),originalSHA256=hashlib.sha256(raw).hexdigest(),
            memorySourceSHA256=hashlib.sha256(amended.encode()).hexdigest(),changedSourceLines=1,affectedPositiveCases=2,
            events=['D09-question-08','D18-question-01'],
            change='两条合法异解正例由泛称占位改成同事件索引实际完整原问所求；生产代码不做任何占位白名单或转换。',
            historicalFileUnchanged=True,productionJudgementUnchanged=True,notRawHistoricalScriptPass=True)
        return result
    module.run=run
    return module
