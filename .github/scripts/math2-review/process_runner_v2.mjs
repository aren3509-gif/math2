import { CopilotClient } from '@github/copilot-sdk';
import fs from 'node:fs';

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
    console.log('FLOW_V2_REQUEST='+JSON.stringify({phase:job.phase,chars:job.prompt.length}));
    const response=await session.sendAndWait({prompt:job.prompt},240000);
    const text=response?.data?.content||'';
    fs.writeFileSync(dir+'/'+job.phase+'.json.raw',text);
    console.log('FLOW_V2_REPLY='+JSON.stringify({phase:job.phase,chars:text.length}));
    if(!text){throw new Error('Independent audit reply empty for '+job.phase)}
  }
  await session.disconnect();
} catch(e){
  console.error('FLOW_V2_SDK_ERROR='+String(e).slice(0,800));
  process.exitCode=2;
} finally {
  await client.stop();
}
