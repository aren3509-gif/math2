from pathlib import Path
import subprocess,json,sys,hashlib
w=Path('/workspace/math2-k4b-release');base='44c2bf8b68ad9c8db877e1ac10b59b93a9f405eb';mode=sys.argv[1]
def git(*args):return subprocess.check_output(['git',*args],cwd=w)
changed=set(filter(None,git('diff','--name-only','-z').decode().split('\0')))|set(filter(None,git('ls-files','--others','--exclude-standard','-z').decode().split('\0')))
assert '授课权.json' not in changed and not git('diff','--cached','--name-only')
files=sorted(changed);assert files and all((w/p).is_file() for p in files)
record={'files':files,'rawSHA256':{p:hashlib.sha256((w/p).read_bytes()).hexdigest() for p in files},'base':base}
p=Path('/tmp/K5-explicit-save-files.json')
if mode=='dry-run':p.write_text(json.dumps(record,ensure_ascii=False,indent=2)+'\n')
else:assert mode=='publish' and json.loads(p.read_text())==record,'预演后文件变动，须重新核对'
cmd=[sys.executable,'-B','协作同步.py','save','--base',base,'--actor','GPT','--message','K5：补齐极限与性质两章并完成方法体系准备终审，保存释放','--release']+(['--dry-run'] if mode=='dry-run' else [])+files
r=subprocess.run(cmd,cwd=w,capture_output=True,text=True)
out=Path('/tmp/K5-save-'+mode+'.json');out.write_text(r.stdout);Path('/tmp/K5-save-'+mode+'.stderr.txt').write_text(r.stderr)
if r.returncode:print('保存失败，回执',str(out),r.stderr);raise SystemExit(r.returncode)
x=json.loads(r.stdout);assert x.get('passed')
print(json.dumps({k:x[k] for k in ['passed','dryRun','pushed','commit','nextBase','released','release','checks'] if k in x}|{'explicitFileCount':len(files),'fullReceipt':str(out)},ensure_ascii=False))
