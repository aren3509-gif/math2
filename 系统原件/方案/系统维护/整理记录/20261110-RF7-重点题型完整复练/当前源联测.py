"""Run the current fixed-task execution checks without writing learner evidence."""
from pathlib import Path
import contextlib
import hashlib
import importlib.util
import io
import json

ROOT=Path(__file__).resolve().parents[4]
OUT=Path(__file__).parent
def load(rel,name):
 spec=importlib.util.spec_from_file_location(name,ROOT/rel)
 mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod);return mod
def sha(rel):return hashlib.sha256((ROOT/rel).read_bytes()).hexdigest()
def execute():
 journal='资料/教学备课母本/N1训练与补救/S2实际占用账.json'
 before=sha(journal)
 tests=load(OUT.relative_to(ROOT)/'rf7-execution-tests.py','rf7_actual_final_cases')
 with contextlib.redirect_stdout(io.StringIO()):result=tests.run()
 assert result['passed'] and result['configuration']=='current RF7 actual files'
 helper=load('方案/课堂执行/RF7完整复练.py','rf7_actual_final_prepare')
 s2=load('资料/教学备课母本/N1训练与补救/S2训练执行.py','rf7_actual_final_s2')
 s2.load()
 index=helper.read(helper.INDEX)
 fixed=[r for r in index['retests'] if r.get('RF7FullPractice')]
 assert len(fixed)==12
 prepared=[]
 for row in fixed:
  p=helper.prepare(row['eventId'])
  assert p['cleanDelivery']['text'] and p['teacherAnswer']['text'] and p['authorizesSending'] is False
  try:helper.take(row['eventId'],row['day'])
  except ValueError as exc:assert '正式未开课' in str(exc)
  else:raise AssertionError('Formal-start gate failed')
  prepared.append({'eventId':row['eventId'],'prepared':True,'authorizesSending':False,'sourceDigest':p['rf7SourceDigest']})
 for task in s2.T4_TASKS.values():s2.retention_package(task)
 assert sha(journal)==before
 paths=['方案/覆盖与容量/逐日执行事件.json','方案/覆盖与容量/容量计算.json',
  helper.INDEX,'资料/教学备课母本/N1训练与补救/S2容量资源.json',
  '资料/教学备课母本/N1训练与补救/S2训练任务.json',
  '资料/教学备课母本/N1训练与补救/T4优先保持路线.json',
  '方案/课堂执行/RF7完整复练.py','资料/教学备课母本/N1训练与补救/S2训练执行.py',
  '方案/课堂执行/N1发送负载核验.py','方案/课堂执行/T1课堂任务.py']
 paths.extend(t['t4PriorityPackage'] for t in s2.T4_TASKS.values())
 proof={'passed':True,'preparedFixedTasks':prepared,'fixedTaskCount':12,'s2SourceLoadPassed':True,
  't4FivePackageSourceBindingsPassed':True,'formalNotStartedTakeRejected':True,
  'tests':{'passed':True,'cases':result['count'],'configuration':result['configuration']},
  'inputSHA256':{p:sha(p) for p in paths},'writesRealJournal':False,'journalSHA256':before,
  'notLearningFacts':True,'acceptanceMode':'direct_update_no_restore_user_requested'}
 (OUT/'执行入口最终源联测.json').write_text(json.dumps(proof,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
 print(json.dumps({'passed':True,'cases':result['count'],'fixedTasks':12,'writesRealJournal':False},ensure_ascii=False))
if __name__=='__main__':
 import sys
 sys.stdout.reconfigure(encoding='utf-8');execute()
