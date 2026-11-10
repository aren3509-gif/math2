"""教师侧读取已验分行式。取用不授予释放权限，也不自动发送消息。"""
from pathlib import Path
import hashlib,json
R=Path(__file__).resolve().parents[2]
M=R/'方案/课堂执行/N1窄屏公式呈现.json'
def _load():return json.loads(M.read_text(encoding='utf-8'))
def prepare(source_path, original_latex):
    """按精确来源与原式匹配，返回可用整式和身份；换行仅CRLF转LF。"""
    data=_load();path=Path(source_path)
    if not path.is_absolute():path=R/path
    rel=path.resolve().relative_to(R).as_posix()
    raw=path.read_bytes();text=raw.decode('utf-8-sig').replace('\r\n','\n').replace('\r','\n')
    latex=original_latex.replace('\r\n','\n').replace('\r','\n')
    fingerprint=hashlib.sha256(latex.encode()).hexdigest()
    candidates=[x for x in data['instances'] if x['sourcePath']==rel and x['originalFingerprint']==fingerprint]
    if not candidates:raise ValueError('没有当前源式的已验变体；不得按相似式替换。')
    if not all(hashlib.sha256(raw).hexdigest()==x['sourceSHA256'] for x in candidates):raise ValueError('源文件版本已变；当前变体停用，重新核受影响内容。')
    if latex not in text:raise ValueError('当前文件中未找到完整原式。')
    variant=next(x for x in data['uniqueVariants'] if x['id']==candidates[0]['variantId'])
    if variant['originalLatex']!=latex or hashlib.sha256(variant['originalLatex'].encode()).hexdigest()!=fingerprint:
        raise ValueError('映射变体与当前完整原式不一致。')
    if not variant.get('readyForSending') or not variant.get('tokenSequenceEqual'):
        raise ValueError('该排版尚未完成逐式内容核对。')
    return {'sourcePath':rel,'variantId':variant['id'],'latex':variant['latex'],'displayMode':True,'useCompleteLatex':True,'displayNote':variant.get('displayNote'),'teacherOnly':bool(variant['teacherOnly'] or any(x['teacherOnly'] for x in candidates)),'releaseAuthorized':False,'releaseRule':'仍须按原题身份、当前任务和实际提交判定；本函数只核取用与排版，不授课堂发送权限。'}

if __name__=='__main__':
    # 只配置CLI数学正文的UTF-8管道；导入不改变宿主输出流。
    import sys
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, 'reconfigure'):
            stream.reconfigure(encoding='utf-8', errors='backslashreplace')
    d=_load();errors=[];count=0
    for i in d['instances']:
        v=next(x for x in d['uniqueVariants'] if x['id']==i['variantId'])
        try:
            p=prepare(i['sourcePath'],v['originalLatex'])
            assert p['latex']==v['latex'] and p['variantId']==i['variantId'] and p['releaseAuthorized'] is False
            assert p['displayMode'] is True and p['useCompleteLatex'] is True
            count+=1
        except Exception as e:errors.append({'instance':i['instanceId'],'error':str(e)})
    # 用虚构错误输入证明不按相似式/未知文件命中，真实材料不改。
    first=d['instances'][0];v=next(x for x in d['uniqueVariants'] if x['id']==first['variantId'])
    invalidBlocked=False
    try:prepare(first['sourcePath'],v['originalLatex']+'+0')
    except ValueError:invalidBlocked=True
    result={'checkedInstances':count,'expectedInstances':len(d['instances']),'failures':errors,'unknownFormulaBlocked':invalidBlocked,'doesNotAuthorizeRelease':True,'displayMode':True,'lineEndingPolicy':'字节SHA严格；数学文本仅统一CRLF/CR到LF','passed':count==len(d['instances']) and count>0 and not errors and invalidBlocked}
    result_path=(R/d.get('currentBinding',{}).get('verificationResultPath','方案/系统维护/整理记录/20261107-N2-全247独立复核/公式实际取用核验.json')).resolve()
    result_path.relative_to(R)
    result_path.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(result,ensure_ascii=False))
