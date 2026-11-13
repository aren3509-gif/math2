from pathlib import Path
import subprocess,sys,json
import math2_evidence as ev
w=Path('/workspace/math2-k4b-release');base='17ebba484091289540e525d4b6b9edb61391f707'
kind=sys.argv[1]
cmd=([sys.executable,'-B','/workspace/math2/进度/方法体系工作/全量入口回归.py',str(w),'2','30'] if kind=='regression' else [sys.executable,'-B','/tmp/math2-K5-tools/k4_invariants.py',str(w),'--base',base])
before=ev.manifest(w);r=subprocess.run(cmd,cwd=w,capture_output=True,text=True);x=json.loads(r.stdout);x['executionEvidence']=ev.envelope(w,base,cmd,before);assert r.returncode==0 and x['passed'],(x,r.stderr)
Path('/tmp/K5-'+kind+'.json').write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n');print(kind,x['passed'],x.get('problems',x.get('errors')))
