import { CopilotClient } from '@github/copilot-sdk';
import fs from 'node:fs';
import {spawnSync} from 'node:child_process';

const dir='/tmp/math2-flow-v2';
const prompts=JSON.parse(fs.readFileSync(dir+'/prompts.json','utf8'));
const client=new CopilotClient();
try {
  await client.start();
  const session=await client.createSession({
    model:'auto',
    onPermissionRequest: (request) => {
      if (request.kind === 'read' || (request.kind === 'mcp' && request.readOnly === true)) {
        return {kind:'approve-once'};
      }
      return {kind:'reject',feedback:'本次是独立只读教学维护审查，禁止修改文件、运行Shell命令或未经授权访问外部资源。'};
    },
  });
  const sessionId=session.sessionId||'unavailable';
  fs.writeFileSync(dir+'/session.txt',sessionId);
  console.log('FLOW_V2_SESSION='+sessionId);
  const readPrompt='请先使用你内置的 view 文件读取工具（非shell），从当前检出项目独立实读以下文件的开头内容并记录对维护差分的对应关系：协作入口.md、发送闸门/说明.md、系统原件/方案/教学规则.md、进度/讲课框架.md、进度/第3天规则迁移真实维护记录.md、tests/test_day3_versioned.py、交接状态.md。只读，不修改文件、不运行命令。请简短回答哪些文件实际读取成功，哪些失败；若有失败，仍可结合后面提供的带行号真实材料独立审核，但须在回执如实说明未实际读取。';
  const scan=await session.sendAndWait({prompt:readPrompt},160000);
  const scanText=scan?.data?.content||'';
  fs.writeFileSync(dir+'/read-actual-files.txt',scanText);
  console.log('FLOW_V2_REAL_READING='+JSON.stringify({chars:scanText.length,summary:scanText.slice(0,800)}));
  for(const job of prompts){
    let completed=false;
    let request=job.prompt;
    for(let round=1;round<=3;round++){
      console.log('FLOW_V2_REQUEST='+JSON.stringify({phase:job.phase,round,chars:request.length}));
      const response=await session.sendAndWait({prompt:request},240000);
      const reply=response?.data?.content||'';
      const target=dir+'/'+job.phase+'.json.raw';
      fs.writeFileSync(target,reply);
      console.log('FLOW_V2_REPLY='+JSON.stringify({phase:job.phase,round,chars:reply.length}));
      if(!reply){throw new Error('Independent audit reply empty for '+job.phase);}
      const audit=spawnSync('python3',['-B',dir+'/process_phase_gate.py',job.phase,target],{cwd:process.cwd(),encoding:'utf8',timeout:30000});
      let judgement;
      try{judgement=JSON.parse(audit.stdout.trim());}
      catch(e){throw new Error('Original gate validator produced invalid result for '+job.phase+': '+(audit.stderr||audit.stdout).slice(-500));}
      console.log('FLOW_V2_EACH_GATE='+JSON.stringify({phase:job.phase,round,pass:judgement.ok,issues:(judgement.issues||[]).slice(0,6)}));
      if(judgement.ok){completed=true;break;}
      if(round===3){break;}
      request='你上一轮在真实库内流程审查包 '+job.phase+' 的独立判断，经原发送闸门核验发现以下未达审查标准处：'+JSON.stringify(judgement.issues||[])+
        '\\n请在同一独立审查会话中重新实读相关原文，逐项核对每条证据，再重新完成这一批的全部编号；不要只回补丁。' +
        '真实发现问题不能为了通过而改成过；不明确就据实说明。资格考核必须在说明里实际引用本考核原文连续8字错处和正确的系统条文编号，不能拼凑。' +
        '流程依据位置严格为一个实际存在库内文件的相对路径:正整数行号，不写多个、不写不存在的路径。' +
        '如果需要，使用已允许的view读取对应仓库源文件，不许运行shell或写文件。请只回JSON。';
    }
    if(!completed){throw new Error('Original independent gate rejected '+job.phase+' after truthful re-review rounds');}
  }
  await session.disconnect();
} catch(e){
  console.error('FLOW_V2_SDK_ERROR='+String(e).slice(0,800));
  process.exitCode=2;
} finally {
  await client.stop();
}
