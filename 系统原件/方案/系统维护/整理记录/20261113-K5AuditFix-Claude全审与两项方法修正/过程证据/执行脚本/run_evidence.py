from pathlib import Path
import subprocess,sys,json
import math2_evidence as ev
w=Path('/workspace/math2-k4b-release');base='7999a288dd2b9a64e06473e33d87a368bd0d31a9'
kind=sys.argv[1]
cmd=([sys.executable,'-B','/tmp/math2-K5Audit-tools/全量入口回归.py',str(w),'1','30'] if kind=='regression' else [sys.executable,'-B','/tmp/math2-K5Audit-tools/k4_invariants.py',str(w),'--base',base])
before=ev.manifest(w);r=subprocess.run(cmd,cwd=w,capture_output=True,text=True);x=json.loads(r.stdout);x['executionEvidence']=ev.envelope(w,base,cmd,before);assert r.returncode==0 and x['passed'],(x,r.stderr)
Path('/tmp/K5audit-'+kind+'.json').write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n');print(kind,x['passed'],x.get('problems',x.get('errors')))
