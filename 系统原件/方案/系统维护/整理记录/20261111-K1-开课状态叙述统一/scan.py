import re,sys,os
from collections import Counter
P=re.compile(r"正式未开课|正式仍日0|正式开课仍等|开课等用户明确口令|等待用户明确口令|日0、|日期为空|日期空|起止日期为空|正式30自然日尚未启动|当前未开课|正式开课等待")
EXCL=('学习记录/','方案/会话交接/','方案/系统维护/整理记录/','方案/系统维护/三方问题闭环.json')
def targets():
    for dp,dn,fn in os.walk('.'):
        for f in fn:
            p=os.path.join(dp,f)[2:]
            if p.startswith(EXCL) or '修改前' in p or not p.endswith(('.md','.json','.txt')): continue
            try: t=open(p,encoding='utf-8-sig').read()
            except: continue
            if P.search(t): yield p,t
if __name__=='__main__':
    c=Counter(); w={}
    for p,t in targets():
        for s in re.split(r'(?<=[。！？])|\n|(?<=[,，]\s)"|"\s*[,}]',t):
            if P.search(s): s=s.strip(); c[s]+=1; w.setdefault(s,set()).add(p)
    for s,n in c.most_common(): print(n,'|',s[:220],'|',len(w[s]),sorted(w[s])[0])
